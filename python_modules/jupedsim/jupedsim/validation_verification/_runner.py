# SPDX-License-Identifier: LGPL-3.0-or-later
"""Execute the V+V notebooks and compare their outcomes (internal).

``run`` executes notebooks, ``merge`` combines runs and ``compare``
compares the outcomes of a run with the expected outcomes. The results
carry only what the run produced; the expected outcomes are an internal
regression check and never part of ``results.json``.

Every notebook is copied to a scratch directory and executed there with
nbclient in a fresh ``python3`` kernel, errors allowed, with
``JUPEDSIM_VV_RESULTS`` naming the file its records go to. The run writes
``results.json``, ``manifest.json`` and the executed notebooks (absolute
paths stripped) into the output directory.

Notebook status (as in jupedsim-web-community ``scripts/run_notebooks.py``):
``ok`` (no error output), ``acceptance_failed`` (every error is an
``AssertionError``), ``error`` (any other exception, kernel death, timeout,
or an absolute path left in the executed notebook or in a record).

The path check after stripping knows only home and temp prefixes
(``/home/<user>``, ``/Users/<user>``, ``/tmp``, ``/var/folders``, ...).
Absolute paths elsewhere that lie under none of the stripped roots (e.g.
``/opt/...``, ``/mnt/...``) pass unchanged: the check is a safety net, not
a guarantee.

Exit codes of ``run`` and ``merge``: 2 for a runner failure, 0 otherwise;
an Error row is an outcome like any other. ``compare`` reports mismatches
and returns 0; 2 only when the results cannot be read.
"""

import asyncio
import concurrent.futures
import datetime
import html
import importlib.util
import json
import multiprocessing
import os
import re
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

from jupedsim.validation_verification._outcome import Outcome, load_coverage
from jupedsim.validation_verification._records import (
    RESULTS_ENV,
    derive_outcome,
)

RESULTS_FILE = "results.json"
MANIFEST_FILE = "manifest.json"
_ERROR_LIMIT = 500
_START_ATTEMPTS = 3

# A path starts at a non-path character (or the start of the text).
_START = r"(?<![\w.\-])"
_HOME = re.compile(_START + r"/(?:Users|home)/[^/\s\"'<>]+/")
_TEMP = re.compile(_START + r"(?:/private)?/(?:tmp|var/folders)/")
_ANSI = re.compile(r"(\x1b\[[0-9;?]*[A-Za-z])")
_LEAK = re.compile(
    _START + r"/(?:Users|home|private/tmp|private/var|tmp|var/folders)/"
)


class RunnerError(Exception):
    """Invalid input of a run or merge (exit code 2)."""


class PathLeakError(Exception):
    """An absolute path remains after stripping."""


class _Scrubber:
    """Replace absolute paths by relative ones.

    ``roots`` (checkouts, build and scratch directories, the interpreter
    prefix, ...) become relative: ``<root>/x`` → ``x`` and ``<root>`` →
    ``.``. Then ``home`` and any ``/home/<user>/`` or ``/Users/<user>/``
    become ``~/`` and temp prefixes become ``tmp/``.
    """

    def __init__(self, roots, home):
        unique = {str(r).rstrip("/") for r in roots if r}
        self._roots = [
            (
                re.compile(_START + re.escape(root) + "/"),
                re.compile(_START + re.escape(root) + r"(?![\w.\-/])"),
            )
            for root in sorted(unique, key=len, reverse=True)
            if root
        ]
        home = str(home).rstrip("/") if home else ""
        self._home = (
            re.compile(_START + re.escape(home) + "/") if home else None
        )

    def text(self, text: str) -> str:
        # Tracebacks colour paths with ANSI escapes: a path starts right
        # after an escape sequence, so every segment is scrubbed alone.
        parts = _ANSI.split(text)
        return "".join(
            part if index % 2 else self._segment(part)
            for index, part in enumerate(parts)
        )

    def _segment(self, text: str) -> str:
        for with_slash, bare in self._roots:
            text = with_slash.sub("", text)
            text = bare.sub(".", text)
        if self._home is not None:
            text = self._home.sub("~/", text)
        text = _HOME.sub("~/", text)
        return _TEMP.sub("tmp/", text)

    def json(self, value, strict: bool = False):
        """Scrub every string of a JSON-like value (not ``image/*`` data).

        With ``strict`` a remaining home or temp path raises
        ``PathLeakError``.
        """
        if isinstance(value, str):
            text = self.text(value)
            if strict:
                for part in _ANSI.split(text)[::2]:
                    leak = _LEAK.search(part)
                    if leak:
                        start = max(leak.start() - 40, 0)
                        raise PathLeakError(
                            f"...{part[start : leak.end() + 40]!r}"
                        )
            return text
        if isinstance(value, list):
            return [self.json(v, strict) for v in value]
        if isinstance(value, dict):
            return {
                k: v if str(k).startswith("image/") else self.json(v, strict)
                for k, v in value.items()
            }
        return value


def _anchor(path: Path) -> Path | None:
    """Return the enclosing checkout or build directory of path, if any."""
    for candidate in (path, *path.parents):
        if (candidate / ".git").exists() or (
            candidate / "CMakeCache.txt"
        ).is_file():
            return candidate
    return None


def _default_roots(extra: list[Path]) -> list[str]:
    import jupedsim

    paths = [
        Path.cwd(),
        Path(jupedsim.__file__).resolve().parent.parent,
        *(Path(p) for p in sys.path if p and os.path.isabs(p)),
        Path(sys.prefix),
        Path(sys.exec_prefix),
        Path(sys.base_prefix),
        *extra,
    ]
    workspace = os.environ.get("GITHUB_WORKSPACE")
    if workspace:
        paths.append(Path(workspace))
    home = Path.home()
    roots = set()
    for path in paths:
        for variant in (path, path.resolve()):
            roots.add(variant)
            anchor = _anchor(variant)
            if anchor is not None:
                roots.add(anchor)
    # Never strip home itself, or a directory as short as /usr or /tmp.
    return sorted(
        str(r) for r in roots if len(r.parts) >= 3 and r not in (home,)
    )


def _missing_dependency(name: str) -> ImportError:
    return ImportError(
        f"{name} is required for the V+V notebook runner; install "
        'the optional dependencies with: pip install "jupedsim[vv]"'
    )


def _require_deps():
    try:
        import nbclient
        import nbformat
    except ModuleNotFoundError as exc:
        raise _missing_dependency(exc.name) from exc
    # The notebooks run in an ipykernel; without it every kernel start
    # fails.
    if importlib.util.find_spec("ipykernel") is None:
        raise _missing_dependency("ipykernel")
    return nbformat, nbclient.NotebookClient


def _select_rows(
    standards: list[str] | None, notebooks: list[str] | None
) -> list[dict]:
    """Return the selected coverage rows (with ``standard``) in order."""
    rows = [
        {**test, "standard": standard["id"]}
        for standard in load_coverage()["standards"]
        for test in standard["tests"]
    ]
    known_standards = {row["standard"] for row in rows}
    known_slugs = {row["slug"] for row in rows}
    unknown = [s for s in standards or [] if s not in known_standards]
    if unknown:
        raise RunnerError(
            f"unknown standard(s): {', '.join(unknown)} "
            f"(known: {', '.join(sorted(known_standards))})"
        )
    unknown = [s for s in notebooks or [] if s not in known_slugs]
    if unknown:
        raise RunnerError(f"unknown row slug(s): {', '.join(unknown)}")
    if not standards and not notebooks:
        return rows
    return [
        row
        for row in rows
        if row["standard"] in (standards or [])
        or row["slug"] in (notebooks or [])
    ]


def _notebook_file(notebook_dir: Path, row: dict) -> Path:
    return notebook_dir / Path(row["notebook"]).relative_to("notebooks")


def _errors(nb) -> list[tuple[int, dict]]:
    return [
        (idx, out)
        for idx, cell in enumerate(nb.cells)
        for out in cell.get("outputs", [])
        if out.get("output_type") == "error"
    ]


def _describe(idx: int, out: dict) -> str:
    return " ".join(f"cell {idx}: {out['ename']}: {out['evalue']}".split())


def _classify(nb) -> tuple[str, str | None]:
    errors = _errors(nb)
    if not errors:
        return "ok", None
    if all(out["ename"] == "AssertionError" for _, out in errors):
        return "acceptance_failed", _describe(*errors[0])
    return "error", _describe(
        *next(e for e in errors if e[1]["ename"] != "AssertionError")
    )


async def _execute_with_deadline(
    client, seconds: float, **kwargs
) -> tuple[bool, str | None]:
    """Run the client; return (timed out, failure text or None)."""
    task = asyncio.ensure_future(client.async_execute(**kwargs))
    done, _ = await asyncio.wait({task}, timeout=seconds)
    if not done:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        return True, None
    exc = task.exception()
    if exc is None:
        return False, None
    return False, f"{type(exc).__name__}: {exc}"


def _started(nb) -> bool:
    """Whether the kernel executed at least one cell of nb."""
    return any(
        cell.get("execution_count") is not None
        or cell.get("outputs")
        or cell.get("metadata", {}).get("execution")
        for cell in nb.cells
    )


def _execute_notebook(
    nbformat, client_class, notebook: Path, timeout: int, env: dict
) -> tuple:
    """Execute notebook in its directory; return (executed nb, failure).

    A kernel that fails before executing any cell (e.g. "Kernel died
    before replying to kernel_info": jupyter_client picks free TCP ports
    racily when kernels start in parallel) is started again, up to
    ``_START_ATTEMPTS`` times within the same deadline.
    """
    deadline = time.monotonic() + timeout
    for attempt in range(1, _START_ATTEMPTS + 1):
        client = client_class(
            nbformat.read(notebook, as_version=4),
            timeout=None,
            allow_errors=True,
            kernel_name="python3",
            resources={"metadata": {"path": str(notebook.parent)}},
        )
        timed_out, failure = asyncio.run(
            _execute_with_deadline(
                client, max(deadline - time.monotonic(), 0.0), env=env
            )
        )
        if timed_out:
            return client.nb, f"timeout after {timeout} s"
        if failure is None or _started(client.nb) or attempt == _START_ATTEMPTS:
            return client.nb, failure
        print(
            f"{notebook.stem}: kernel start failed ({failure}); "
            f"attempt {attempt + 1} of {_START_ATTEMPTS}",
            file=sys.stderr,
            flush=True,
        )
    raise AssertionError("unreachable")


def _read_records(path: Path, slug: str) -> list[dict]:
    if not path.is_file():
        return []
    records = []
    for number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), 1
    ):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            print(
                f"{slug}: unreadable record line {number} ignored",
                file=sys.stderr,
            )
            continue
        if not isinstance(record, dict):
            print(
                f"{slug}: record line {number} is not an object, ignored",
                file=sys.stderr,
            )
            continue
        if record.get("row") != slug:
            print(
                f"{slug}: record for row {record.get('row')!r} ignored "
                "(a notebook records only its own row)",
                file=sys.stderr,
            )
            continue
        records.append(record)
    return records


def _execute(job: dict) -> dict:
    """Execute one notebook; return its manifest entry plus records."""
    nbformat, notebook_client = _require_deps()
    slug, source, target = job["slug"], Path(job["source"]), Path(job["target"])
    out = Path(job["out"])
    entry = {
        "path": None,
        "standard": job["standard"],
        "status": "error",
        "duration_s": None,
        "error": None,
        "records": [],
    }
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="jupedsim-vv-") as tmp:
        scratch = Path(tmp)
        work = scratch / "work"
        work.mkdir()
        records_path = scratch / "records.jsonl"
        scrubber = _Scrubber(
            [*job["roots"], scratch, scratch.resolve(), work, work.resolve()],
            home=Path.home(),
        )
        try:
            shutil.copyfile(source, work / source.name)
            env = dict(os.environ)
            env[RESULTS_ENV] = str(records_path)
            executed, failure = _execute_notebook(
                nbformat,
                notebook_client,
                work / source.name,
                job["timeout"],
                env,
            )
            entry["duration_s"] = round(time.monotonic() - start, 1)
            status, error = _classify(executed)
            if failure:
                status, error = "error", failure
            entry["status"], entry["error"] = status, error
            entry["records"] = _read_records(records_path, slug)
            try:
                executed = scrubber.json(dict(executed), strict=True)
            except PathLeakError as leak:
                print(f"{slug}: absolute path remains: {leak}", file=sys.stderr)
                entry["status"] = "error"
                entry["error"] = (
                    "absolute path remains in the executed notebook"
                )
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                nbformat.write(nbformat.from_dict(executed), target)
                entry["path"] = target.relative_to(out).as_posix()
        except Exception as exc:  # noqa: BLE001 - any failure is status error
            entry["status"] = "error"
            entry["error"] = f"{type(exc).__name__}: {exc}"
            entry["records"] = _read_records(records_path, slug)
        if entry["duration_s"] is None:
            entry["duration_s"] = round(time.monotonic() - start, 1)
        if entry["error"]:
            entry["error"] = scrubber.text(entry["error"])[:_ERROR_LIMIT]
            if _LEAK.search(entry["error"]):
                entry["error"] = "error text with an absolute path"
        try:
            entry["records"] = scrubber.json(entry["records"], strict=True)
        except PathLeakError as leak:
            print(f"{slug}: absolute path remains: {leak}", file=sys.stderr)
            entry["records"] = _without_leaks(scrubber.json(entry["records"]))
            entry["status"] = "error"
            entry["error"] = "absolute path remains in a record"
    return entry


def _without_leaks(value):
    """Replace every string of value that holds a home or temp path."""
    if isinstance(value, str):
        return "<absolute path removed>" if _LEAK.search(value) else value
    if isinstance(value, list):
        return [_without_leaks(v) for v in value]
    if isinstance(value, dict):
        return {k: _without_leaks(v) for k, v in value.items()}
    return value


def _failed_entry(job: dict, exc: BaseException) -> dict:
    """Manifest entry of a notebook whose worker failed."""
    return {
        "path": None,
        "standard": job["standard"],
        "status": "error",
        "duration_s": None,
        "error": f"runner: {type(exc).__name__}: {exc}"[:_ERROR_LIMIT],
        "records": [],
    }


def _jupedsim_version() -> str:
    import jupedsim

    return jupedsim.__version__


def _expected_outcomes() -> dict[str, Outcome]:
    """The expected outcomes, looked up through the public API at call time."""
    from jupedsim import validation_verification

    return validation_verification.expected_outcomes()


def _row_result(row: dict, records: list[dict], status: str, error) -> dict:
    if not records and error is None:
        error = f"no record for row {row['slug']}"
    return {
        "outcome": derive_outcome(records, status).value,
        "records": records,
        "notebook_status": status,
        "error": error,
    }


def _write_json(path: Path, value) -> None:
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def _prune_notebooks(out: Path, keep: set[Path]) -> None:
    """Remove executed notebooks in out that are not part of the run."""
    directory = out / "notebooks"
    if not directory.is_dir():
        return
    for path in sorted(directory.rglob("*"), reverse=True):
        if path.is_dir():
            if not any(path.iterdir()):
                path.rmdir()
        elif path not in keep:
            path.unlink()


def _counts_line(rows: dict[str, dict]) -> str:
    counts = {
        outcome: sum(row["outcome"] == outcome.value for row in rows.values())
        for outcome in Outcome
    }
    return (
        f"rows {len(rows)}: Pass {counts[Outcome.PASS]}, "
        f"Fail {counts[Outcome.FAIL]}, Scripted {counts[Outcome.SCRIPTED]}, "
        f"Pending {counts[Outcome.PENDING]}, "
        f"Not supported {counts[Outcome.NOT_SUPPORTED]}, "
        f"Error {counts[Outcome.ERROR]}"
    )


def _report(rows: dict[str, dict]) -> int:
    """Print the Error rows and the outcome counts; return 0."""
    for slug, row in rows.items():
        if row["outcome"] == Outcome.ERROR.value:
            print(f"ERROR {slug}: {row['error']}")
    print(_counts_line(rows), flush=True)
    return 0


def run(
    *,
    standards: list[str] | None = None,
    notebooks: list[str] | None = None,
    out: Path,
    jobs: int = 2,
    timeout: int = 3600,
    source_sha: str | None = None,
    version: str | None = None,
    notebook_dir: Path | None = None,
) -> int:
    """Execute V+V notebooks and write their results.

    Without ``standards`` and ``notebooks`` every row is run; otherwise the
    rows of the given standards plus the given row slugs.

    Args:
        standards: Standard ids (``imo``, ``rimea``, ``nist``, ``iso``).
        notebooks: Row slugs.
        out: Output directory (created; files of the run are replaced).
        jobs: Notebooks executed in parallel.
        timeout: Seconds per notebook.
        source_sha: Commit recorded in the provenance.
        version: Version label recorded in the provenance.
        notebook_dir: Directory holding ``<std>/<slug>.ipynb``; defaults
            to the package's ``notebooks/``.

    Returns:
        0, also with Error rows, or 2 (runner failure).

    Raises:
        ImportError: the ``jupedsim[vv]`` dependencies are missing.
    """
    _require_deps()
    try:
        if notebook_dir is None:
            notebook_dir = Path(__file__).resolve().parent / "notebooks"
        notebook_dir = Path(notebook_dir).resolve()
        out = Path(out).resolve()
        selected = _select_rows(standards, notebooks)
        missing = [
            row["slug"]
            for row in selected
            if not _notebook_file(notebook_dir, row).is_file()
        ]
        if missing:
            raise RunnerError(
                f"notebook missing in {notebook_dir} for: {', '.join(missing)}"
            )
        out.mkdir(parents=True, exist_ok=True)
        roots = _default_roots([notebook_dir, out])
        job_list = []
        for row in selected:
            target = out / row["notebook"]
            target.unlink(missing_ok=True)
            job_list.append(
                {
                    "slug": row["slug"],
                    "standard": row["standard"],
                    "source": str(_notebook_file(notebook_dir, row)),
                    "target": str(target),
                    "out": str(out),
                    "timeout": timeout,
                    "roots": roots,
                }
            )
        provenance = {
            "jupedsim_version": _jupedsim_version(),
            "source_sha": source_sha,
            "version": version,
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        }
        entries = {}
        workers = max(1, min(jobs, len(job_list)))
        context = multiprocessing.get_context("spawn")
        with concurrent.futures.ProcessPoolExecutor(
            workers, mp_context=context
        ) as pool:
            futures = {pool.submit(_execute, job): job for job in job_list}
            for count, future in enumerate(
                concurrent.futures.as_completed(futures), 1
            ):
                job = futures[future]
                slug = job["slug"]
                try:
                    entry = future.result()
                except Exception as exc:  # noqa: BLE001 - e.g. a dead worker
                    entry = _failed_entry(job, exc)
                entries[slug] = entry
                print(
                    f"[{count}/{len(job_list)}] {slug}: {entry['status']} "
                    f"in {entry['duration_s']} s {entry['error'] or ''}",
                    file=sys.stderr,
                    flush=True,
                )
        rows = {}
        manifest = {}
        for row in selected:
            entry = entries[row["slug"]]
            records = entry.pop("records")
            rows[row["slug"]] = _row_result(
                row, records, entry["status"], entry["error"]
            )
            manifest[row["slug"]] = entry
        _prune_notebooks(out, {out / row["notebook"] for row in selected})
        _write_json(
            out / RESULTS_FILE, {"provenance": provenance, "rows": rows}
        )
        _write_json(
            out / MANIFEST_FILE,
            {
                "provenance": {**provenance, "timeout_s": timeout},
                "notebooks": manifest,
            },
        )
    except RunnerError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception:  # noqa: BLE001 - a broken runner is exit code 2
        traceback.print_exc()
        return 2
    return _report(rows)


def _load_run(directory: Path) -> tuple[dict, dict]:
    try:
        results = json.loads(
            (directory / RESULTS_FILE).read_text(encoding="utf-8")
        )
        manifest = json.loads(
            (directory / MANIFEST_FILE).read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError) as exc:
        raise RunnerError(f"cannot read run {directory}: {exc}") from exc
    return results, manifest


def merge(
    dirs: list[Path],
    out: Path,
    *,
    source_sha: str | None = None,
    version: str | None = None,
) -> int:
    """Combine earlier runs into one.

    Rows are re-derived from their records and notebook status. Executed
    notebooks in ``out`` that belong to none of the merged rows are
    removed.

    Args:
        dirs: Output directories of earlier runs (disjoint rows, same
            jupedsim version, source sha and version label).
        out: Output directory of the combined run.
        source_sha: Commit recorded in the merged provenance; the runs
            must carry the same one or none.
        version: Version label recorded in the merged provenance; the
            runs must carry the same one or none.

    Returns:
        0, also with Error rows, or 2 (runner failure).
    """
    try:
        out = Path(out).resolve()
        order = {
            test["slug"]: index
            for index, test in enumerate(_select_rows(None, None))
        }
        by_slug = {row["slug"]: row for row in _select_rows(None, None)}
        rows, manifest, provenances, manifest_provenances = {}, {}, [], []
        runs = [(Path(d).resolve(), *_load_run(Path(d))) for d in dirs]
        for directory, results, run_manifest in runs:
            provenances.append(results["provenance"])
            manifest_provenances.append(run_manifest.get("provenance", {}))
            for slug, row in results["rows"].items():
                if slug not in by_slug:
                    raise RunnerError(f"{directory}: unknown row {slug!r}")
                if slug in rows:
                    raise RunnerError(f"row {slug} is in more than one run")
                rows[slug] = _row_result(
                    by_slug[slug],
                    row["records"],
                    row["notebook_status"],
                    row["error"],
                )
                manifest[slug] = run_manifest["notebooks"][slug]
        given = {"source_sha": source_sha, "version": version}
        for key in ("jupedsim_version", "source_sha", "version"):
            values = {p.get(key) for p in provenances}
            if given.get(key) is not None:
                values.discard(None)
                if values - {given[key]}:
                    raise RunnerError(
                        f"--{key.replace('_', '-')} {given[key]!r} "
                        f"contradicts the runs' {key}: "
                        f"{', '.join(sorted(map(repr, values)))}"
                    )
            elif len(values) > 1:
                raise RunnerError(
                    f"runs differ in {key}: "
                    f"{', '.join(sorted(map(repr, values)))}"
                )
        provenance = {
            **provenances[0],
            **{k: v for k, v in given.items() if v is not None},
            "timestamp": min(p["timestamp"] for p in provenances),
        }
        out.mkdir(parents=True, exist_ok=True)
        for directory, _, _ in runs:
            if directory != out and (directory / "notebooks").is_dir():
                shutil.copytree(
                    directory / "notebooks",
                    out / "notebooks",
                    dirs_exist_ok=True,
                )
        _prune_notebooks(
            out, {out / by_slug[slug]["notebook"] for slug in rows}
        )
        ordered = sorted(rows, key=order.__getitem__)
        rows = {slug: rows[slug] for slug in ordered}
        manifest = {slug: manifest[slug] for slug in ordered}
        _write_json(
            out / RESULTS_FILE, {"provenance": provenance, "rows": rows}
        )
        _write_json(
            out / MANIFEST_FILE,
            {
                "provenance": {**manifest_provenances[0], **provenance},
                "notebooks": manifest,
            },
        )
    except RunnerError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception:  # noqa: BLE001 - a broken runner is exit code 2
        traceback.print_exc()
        return 2
    return _report(rows)


_NO_VALUE = "—"
_COMPARISON_COLUMNS = ("Standard", "Row", "Expected", "Actual", "Comparison")


def _annotation(text: str) -> str:
    """Escape text for a GitHub Actions workflow command."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _cell(text) -> str:
    """Text for a Markdown table cell."""
    return str(text).replace("|", "\\|").replace("\n", " ")


def _comparison_entries(rows: dict, expected: dict) -> list[dict]:
    """One entry per row of the run: mismatches first, then coverage order."""
    coverage = _select_rows(None, None)
    order = {row["slug"]: index for index, row in enumerate(coverage)}
    standard = {row["slug"]: row["standard"] for row in coverage}
    entries = [
        {
            "slug": slug,
            "standard": standard.get(slug, _NO_VALUE),
            "expected": expected.get(slug, _NO_VALUE),
            "actual": str(row.get("outcome")),
            "error": row.get("error"),
            "order": order.get(slug, len(order)),
        }
        for slug, row in rows.items()
    ]
    for entry in entries:
        entry["mismatch"] = entry["expected"] != entry["actual"]
    return sorted(entries, key=lambda e: (not e["mismatch"], e["order"]))


def _comparison_text(entries: list[dict]) -> list[str]:
    """The comparison table as fixed-width text lines."""
    table = [_COMPARISON_COLUMNS] + [
        (
            e["standard"],
            e["slug"],
            e["expected"],
            e["actual"],
            "MISMATCH" if e["mismatch"] else "match",
        )
        for e in entries
    ]
    widths = [max(len(line[i]) for line in table) for i in range(4)]
    return [
        "  ".join(c.ljust(w) for c, w in zip(line, widths)) + "  " + line[4]
        for line in table
    ]


def _comparison_markdown(
    provenance: dict, entries: list[dict], missing: list[str]
) -> str:
    """The comparison report for the GitHub step summary."""
    mismatches = sum(e["mismatch"] for e in entries)
    if mismatches:
        verdict = (
            f"**{mismatches} of {len(entries)} rows differ from the expected "
            "outcome.**"
        )
    else:
        verdict = f"**All {len(entries)} rows match the expected outcomes.**"
    lines = [
        "## V+V outcomes compared with the expected outcomes",
        "",
        f"jupedsim {_cell(provenance.get('jupedsim_version', _NO_VALUE))}, "
        f"source {_cell(provenance.get('source_sha') or _NO_VALUE)}. "
        "The comparison only reports; it never fails the job.",
        "",
        verdict,
        "",
        "| " + " | ".join(_COMPARISON_COLUMNS) + " |",
        "|---" * len(_COMPARISON_COLUMNS) + "|",
    ]
    for e in entries:
        lines.append(
            f"| {_cell(e['standard'])} | {_cell(e['slug'])} "
            f"| {_cell(e['expected'])} | {_cell(e['actual'])} "
            f"| {'**mismatch**' if e['mismatch'] else 'match'} |"
        )
    errors = [e for e in entries if e["actual"] == Outcome.ERROR.value]
    if errors:
        lines += ["", "### Error rows"]
        for e in sorted(errors, key=lambda e: e["order"]):
            lines += [
                "",
                f"**{_cell(e['slug'])}**",
                "",
                f"<pre>{html.escape(str(e['error']))}</pre>",
            ]
    if missing:
        lines += [
            "",
            "### Expected rows not in the results",
            "",
            ", ".join(missing),
        ]
    return "\n".join(lines) + "\n"


def compare(results_dir: Path) -> int:
    """Compare the outcomes of a run with the expected outcomes.

    The comparison is an internal regression check: it reports and never
    fails. It prints one ``MISMATCH`` line per row whose outcome differs
    from the expected one, a table of every row of the run (mismatches
    first, then coverage order), the error of every Error row, the expected
    rows the run does not hold and a summary line. In GitHub Actions
    (``GITHUB_ACTIONS=true``) one warning annotation lists every mismatch
    and the report is appended in Markdown to ``GITHUB_STEP_SUMMARY``.

    Args:
        results_dir: Output directory of a run or merge (``results.json``).

    Returns:
        0, also with mismatches, or 2 when ``results.json`` cannot be read.
    """
    path = Path(results_dir) / RESULTS_FILE
    try:
        results = json.loads(path.read_text(encoding="utf-8"))
        rows = results["rows"]
        if not isinstance(rows, dict):
            raise TypeError("'rows' is not an object")
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
        print(f"error: cannot read {path}: {exc}", file=sys.stderr)
        return 2
    expected = {slug: o.value for slug, o in _expected_outcomes().items()}
    entries = _comparison_entries(rows, expected)
    missing = [slug for slug in expected if slug not in rows]
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    messages = [
        f"{e['slug']}: expected {e['expected']}, actual {e['actual']}"
        for e in entries
        if e["mismatch"]
    ]
    for message in messages:
        print(f"MISMATCH {message}")
    # One annotation for all mismatches: GitHub shows at most 10 warning
    # annotations per step.
    if in_actions and messages:
        print(
            "::warning title=V+V outcome mismatches::"
            + _annotation(
                f"{len(messages)} of {len(entries)} rows differ from the "
                "expected outcome (details in the job summary):\n"
                + "\n".join(messages)
            )
        )
    for line in _comparison_text(entries):
        print(line)
    for e in sorted(entries, key=lambda e: e["order"]):
        if e["actual"] == Outcome.ERROR.value:
            print(f"ERROR {e['slug']}: {e['error']}")
    if missing:
        print(
            f"expected rows not in the results ({len(missing)}): "
            + ", ".join(missing)
        )
    mismatches = sum(e["mismatch"] for e in entries)
    print(
        f"compared {len(entries)} rows: {len(entries) - mismatches} match, "
        f"{mismatches} {'mismatch' if mismatches == 1 else 'mismatches'}",
        flush=True,
    )
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if in_actions and summary:
        markdown = _comparison_markdown(
            results.get("provenance") or {}, entries, missing
        )
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(markdown)
    return 0
