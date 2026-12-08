# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for the V+V notebook runner and its command line."""

import json
import os
import subprocess
import sys

import jupedsim
import pytest

nbformat = pytest.importorskip("nbformat")
pytest.importorskip("nbclient")
pytest.importorskip("ipykernel")

from jupedsim.validation_verification import (  # noqa: E402
    __main__ as cli,
)
from jupedsim.validation_verification import _runner  # noqa: E402

_IMPORT = "from jupedsim import validation_verification as vv\nimport os"

# Fixture notebook cells per row (expected outcome of all four: Pass).
FIXTURES = {
    "imo-1": [
        _IMPORT,
        "print('cwd', os.getcwd())\n"
        "open('scratch.txt', 'w').write('x')\n"
        "print('file', os.path.abspath('scratch.txt'))",
        "vv.check('imo-1', passed=True, quantity='t', measured=1.0,"
        " lower=0.5, upper=1.5, unit='s', seed=1)",
        "print('outcome:', vv.outcome('imo-1').value)",
    ],
    "imo-2": [
        _IMPORT,
        "vv.check('imo-2', passed=False, quantity='t', measured=2.0,"
        " lower=0.5, upper=1.5)",
        "print('after the failed check')",
    ],
    "imo-3": [
        _IMPORT,
        "vv.pending('imo-3', 'needs a calibration')",
    ],
    "imo-4": [
        _IMPORT,
        "vv.check('imo-4', passed=True, quantity='t', measured=1.0)",
        "raise RuntimeError('boom in ' + os.getcwd())",
    ],
}


def _write_notebook(directory, std, slug, cells):
    nb = nbformat.v4.new_notebook()
    nb.cells = [nbformat.v4.new_code_cell(source) for source in cells]
    nb.metadata["kernelspec"] = {
        "name": "python3",
        "display_name": "Python 3",
        "language": "python",
    }
    path = directory / std / f"{slug}.ipynb"
    path.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, path)
    return path


@pytest.fixture(scope="module")
def notebook_dir(tmp_path_factory):
    directory = tmp_path_factory.mktemp("vv") / "notebooks"
    for slug, cells in FIXTURES.items():
        _write_notebook(directory, "imo", slug, cells)
    return directory


@pytest.fixture(scope="module")
def full_run(notebook_dir, tmp_path_factory):
    """One run of all four fixture notebooks."""
    out = tmp_path_factory.mktemp("vv-out") / "all"
    capture = _Capture()
    with capture:
        code = _runner.run(
            notebooks=list(FIXTURES),
            out=out,
            jobs=4,
            timeout=300,
            source_sha="abc123",
            version="2.0.0",
            notebook_dir=notebook_dir,
        )
    return code, out, capture.stdout


class _Capture:
    """Capture sys.stdout (capsys is function scoped)."""

    def __enter__(self):
        import io

        self._old = sys.stdout
        sys.stdout = self._buffer = io.StringIO()
        return self

    def __exit__(self, *exc):
        sys.stdout = self._old
        self.stdout = self._buffer.getvalue()


def _load(out, name):
    return json.loads((out / name).read_text(encoding="utf-8"))


def test_run_outcomes(full_run):
    _, out, _ = full_run
    rows = _load(out, "results.json")["rows"]
    assert list(rows) == ["imo-1", "imo-2", "imo-3", "imo-4"]
    assert {slug: row["outcome"] for slug, row in rows.items()} == {
        "imo-1": "Pass",
        "imo-2": "Fail",
        "imo-3": "Pending",
        "imo-4": "Error",
    }
    assert all("expected" not in row for row in rows.values())
    assert rows["imo-1"]["records"] == [
        {
            "row": "imo-1",
            "kind": "check",
            "passed": True,
            "quantity": "t",
            "measured": 1.0,
            "lower": 0.5,
            "upper": 1.5,
            "unit": "s",
            "seed": 1,
        }
    ]
    assert rows["imo-2"]["records"][0]["passed"] is False
    assert rows["imo-3"]["records"] == [
        {"row": "imo-3", "kind": "pending", "reason": "needs a calibration"}
    ]
    # Records made before the crash are kept.
    assert rows["imo-4"]["records"][0]["passed"] is True
    assert rows["imo-1"]["error"] is None
    assert "AssertionError" in rows["imo-2"]["error"]
    assert "RuntimeError: boom" in rows["imo-4"]["error"]


def test_run_provenance(full_run):
    _, out, _ = full_run
    provenance = _load(out, "results.json")["provenance"]
    assert provenance["jupedsim_version"] == jupedsim.__version__
    assert provenance["source_sha"] == "abc123"
    assert provenance["version"] == "2.0.0"
    assert provenance["timestamp"]


def test_run_manifest_statuses(full_run):
    _, out, _ = full_run
    notebooks = _load(out, "manifest.json")["notebooks"]
    assert {slug: entry["status"] for slug, entry in notebooks.items()} == {
        "imo-1": "ok",
        "imo-2": "acceptance_failed",
        "imo-3": "ok",
        "imo-4": "error",
    }
    rows = _load(out, "results.json")["rows"]
    for slug, entry in notebooks.items():
        assert entry["path"] == f"notebooks/imo/{slug}.ipynb"
        assert entry["standard"] == "imo"
        assert entry["duration_s"] >= 0
        assert entry["error"] == rows[slug]["error"]
        assert rows[slug]["notebook_status"] == entry["status"]


def test_executed_copies_are_stripped(full_run, notebook_dir):
    _, out, _ = full_run
    tmp_root = str(notebook_dir.parent)
    jupedsim_dir = str(_runner.Path(jupedsim.__file__).parent)
    # imo-2's traceback names _records.py inside the jupedsim package.
    imo2 = (out / "notebooks" / "imo" / "imo-2.ipynb").read_text()
    assert "validation_verification/_records.py" in imo2
    for slug in FIXTURES:
        executed = out / "notebooks" / "imo" / f"{slug}.ipynb"
        text = executed.read_text(encoding="utf-8")
        assert tmp_root not in text
        assert "/tmp/" not in text
        assert str(out) not in text
        assert jupedsim_dir not in text
        assert sys.prefix not in text
        nb = nbformat.reads(text, as_version=4)
        if slug != "imo-3":
            assert any(cell.get("outputs") for cell in nb.cells)
    for name in ("results.json", "manifest.json"):
        text = (out / name).read_text(encoding="utf-8")
        assert tmp_root not in text
        assert "/tmp/" not in text
    executed = nbformat.read(
        out / "notebooks" / "imo" / "imo-1.ipynb", as_version=4
    )
    printed = executed.cells[1].outputs[0]["text"]
    assert "cwd ." in printed
    assert "file scratch.txt" in printed
    # Nothing is written next to the source notebooks.
    assert sorted(p.name for p in (notebook_dir / "imo").iterdir()) == [
        f"{slug}.ipynb" for slug in sorted(FIXTURES)
    ]


def test_run_reports_errors_and_counts_without_comparing(full_run):
    code, _, stdout = full_run
    # An Error row is an outcome like any other: the run succeeds.
    assert code == 0
    lines = stdout.splitlines()
    assert not [line for line in lines if line.startswith("MISMATCH")]
    assert [line for line in lines if line.startswith("ERROR")] == [
        "ERROR imo-4: cell 2: RuntimeError: boom in ."
    ]
    assert lines[-1] == (
        "rows 4: Pass 1, Fail 1, Scripted 0, Pending 1, Not supported 0, "
        "Error 1"
    )


@pytest.fixture(scope="module")
def split_runs(notebook_dir, tmp_path_factory):
    """Two runs: imo-1/imo-2 and imo-3/imo-4."""
    base = tmp_path_factory.mktemp("vv-split")
    capture = _Capture()
    with capture:
        codes = [
            _runner.run(
                notebooks=slugs,
                out=base / name,
                jobs=2,
                timeout=300,
                source_sha="abc123",
                version="2.0.0",
                notebook_dir=notebook_dir,
            )
            for name, slugs in (
                ("a", ["imo-1", "imo-2"]),
                ("b", ["imo-3", "imo-4"]),
            )
        ]
    return codes, base, capture.stdout


def test_error_row_does_not_fail_a_run(split_runs):
    codes, _, stdout = split_runs
    # Run b has an Error row: reported, not failed.
    assert codes == [0, 0]
    assert "MISMATCH" not in stdout
    assert "ERROR imo-4: cell 2: RuntimeError: boom in ." in stdout


def _comparable(out):
    results = _load(out, "results.json")
    manifest = _load(out, "manifest.json")
    for entry in manifest["notebooks"].values():
        del entry["duration_s"]
    del results["provenance"]["timestamp"]
    return results, manifest["notebooks"]


def test_merge_equals_combined_run(split_runs, full_run, tmp_path, capsys):
    _, base, _ = split_runs
    _, combined, _ = full_run
    out = tmp_path / "merged"
    code = _runner.merge([base / "b", base / "a"], out)
    assert code == 0
    assert _comparable(out) == _comparable(combined)
    for slug in FIXTURES:
        assert (out / "notebooks" / "imo" / f"{slug}.ipynb").is_file()
    stdout = capsys.readouterr().out
    assert stdout.splitlines()[-1].endswith("Error 1")
    assert "MISMATCH" not in stdout
    assert _runner.merge([base / "a"], tmp_path / "only-a") == 0


def test_merge_removes_stale_notebooks(split_runs, tmp_path, capsys):
    _, base, _ = split_runs
    out = tmp_path / "merged"
    stale = out / "notebooks" / "imo" / "imo-9.ipynb"
    stale.parent.mkdir(parents=True)
    stale.write_text("{}")
    assert _runner.merge([base / "a"], out) == 0
    assert sorted(p.name for p in (out / "notebooks" / "imo").iterdir()) == [
        "imo-1.ipynb",
        "imo-2.ipynb",
    ]


def _with_provenance(source, target, **provenance):
    import shutil

    shutil.copytree(source, target)
    for name in ("results.json", "manifest.json"):
        data = _load(target, name)
        data["provenance"].update(provenance)
        (target / name).write_text(json.dumps(data), encoding="utf-8")
    return target


def test_merge_sets_source_sha_and_version(split_runs, tmp_path, capsys):
    _, base, _ = split_runs
    a = _with_provenance(base / "a", tmp_path / "a", source_sha=None)
    b = _with_provenance(
        base / "b", tmp_path / "b", source_sha=None, version=None
    )
    out = tmp_path / "merged"
    code = _runner.merge([a, b], out, source_sha="def456", version="2.0.0")
    assert code == 0
    for name in ("results.json", "manifest.json"):
        provenance = _load(out, name)["provenance"]
        assert provenance["source_sha"] == "def456"
        assert provenance["version"] == "2.0.0"


def test_merge_rejects_contradicting_source_sha(split_runs, tmp_path, capsys):
    _, base, _ = split_runs
    code = _runner.merge(
        [base / "a", base / "b"], tmp_path / "m", source_sha="zzz"
    )
    assert code == 2
    err = capsys.readouterr().err
    assert "source_sha" in err and "zzz" in err and "abc123" in err


def test_merge_rejects_differing_provenance(split_runs, tmp_path, capsys):
    _, base, _ = split_runs
    a = _with_provenance(base / "a", tmp_path / "a", source_sha=None)
    code = _runner.merge([a, base / "b"], tmp_path / "m")
    assert code == 2
    err = capsys.readouterr().err
    assert "runs differ in source_sha" in err
    assert "Traceback" not in err


def test_merge_rejects_duplicate_rows(split_runs, tmp_path, capsys):
    _, base, _ = split_runs
    assert _runner.merge([base / "a", base / "a"], tmp_path / "m") == 2
    assert "imo-1" in capsys.readouterr().err


def test_merge_rejects_missing_results(tmp_path, capsys):
    assert _runner.merge([tmp_path / "nothing"], tmp_path / "m") == 2
    assert "results.json" in capsys.readouterr().err


def test_unknown_slug_is_runner_failure(notebook_dir, tmp_path, capsys):
    code = _runner.run(
        notebooks=["no-such-row"], out=tmp_path, notebook_dir=notebook_dir
    )
    assert code == 2
    assert "no-such-row" in capsys.readouterr().err


def test_unknown_standard_is_runner_failure(notebook_dir, tmp_path, capsys):
    code = _runner.run(
        standards=["xyz"], out=tmp_path, notebook_dir=notebook_dir
    )
    assert code == 2
    assert "xyz" in capsys.readouterr().err


def test_missing_notebook_is_runner_failure(notebook_dir, tmp_path, capsys):
    code = _runner.run(
        notebooks=["imo-5"], out=tmp_path, notebook_dir=notebook_dir
    )
    assert code == 2
    assert "imo-5" in capsys.readouterr().err


def test_timeout_is_error(tmp_path):
    notebook_dir = tmp_path / "notebooks"
    _write_notebook(
        notebook_dir,
        "imo",
        "imo-5",
        [
            _IMPORT,
            "vv.check('imo-5', passed=True, quantity='t', measured=1)",
            "import time\ntime.sleep(600)",
        ],
    )
    out = tmp_path / "out"
    code = _runner.run(
        notebooks=["imo-5"],
        out=out,
        timeout=8,
        notebook_dir=notebook_dir,
    )
    assert code == 0
    row = _load(out, "results.json")["rows"]["imo-5"]
    assert row["outcome"] == "Error"
    assert row["notebook_status"] == "error"
    assert "timeout" in row["error"]


class _FakeClient:
    """Stands in for nbclient.NotebookClient; scripted per instance."""

    behaviours = []
    instances = 0

    def __init__(self, nb, **kwargs):
        self.nb = nb
        self.behaviour = _FakeClient.behaviours[_FakeClient.instances]
        _FakeClient.instances += 1

    async def async_execute(self, **kwargs):
        if self.behaviour == "die":
            raise RuntimeError("Kernel died before replying to kernel_info")
        self.nb.cells[0]["execution_count"] = 1
        if self.behaviour == "crash":
            raise RuntimeError("Kernel died")


@pytest.mark.parametrize(
    ("behaviours", "instances", "failure"),
    [
        (["die", "ok"], 2, None),
        (["die", "die", "ok"], 3, None),
        (["die", "die", "die"], 3, "RuntimeError: Kernel died before"),
        # A kernel that dies after executing a cell is not restarted.
        (["crash", "ok"], 1, "RuntimeError: Kernel died"),
    ],
)
def test_kernel_start_is_retried(
    notebook_dir, monkeypatch, behaviours, instances, failure
):
    monkeypatch.setattr(_FakeClient, "behaviours", behaviours)
    monkeypatch.setattr(_FakeClient, "instances", 0)
    nb, error = _runner._execute_notebook(
        nbformat, _FakeClient, notebook_dir / "imo" / "imo-1.ipynb", 60, {}
    )
    assert _FakeClient.instances == instances
    if failure is None:
        assert error is None
    else:
        assert error.startswith(failure)


def test_selection_by_standard(notebook_dir, monkeypatch):
    selected = _runner._select_rows(["imo"], ["rimea-1"])
    assert [row["slug"] for row in selected][:2] == ["imo-1", "imo-2"]
    assert [row["slug"] for row in selected][-1] == "rimea-1"
    assert len(selected) == 13
    assert len(_runner._select_rows(None, None)) == 70


def test_scrub_strips_roots_home_and_tmp(tmp_path):
    scrubber = _runner._Scrubber(
        [
            "/data/x/worktrees/repo",
            "/data/x/worktrees/repo-build",
            "/data/x/worktrees/repo-build/stage",
        ],
        home="/data/home/me",
    )
    text = (
        "/data/x/worktrees/repo-build/stage/jupedsim/a.py "
        "/data/x/worktrees/repo-build/vv-run/x "
        "/data/x/worktrees/repo/python_modules "
        "'/data/x/worktrees/repo' "
        "/data/home/me/.cache/f /home/u/f /tmp/pytest-1/f"
    )
    assert scrubber.text(text) == (
        "jupedsim/a.py vv-run/x python_modules '.' ~/.cache/f ~/f tmp/pytest-1/f"
    )
    nb = {"cells": [{"outputs": [{"data": {"image/png": "/tmp/xxx"}}]}]}
    assert scrubber.json(nb) == nb


def test_scrub_strips_paths_after_ansi_escapes():
    scrubber = _runner._Scrubber(["/data/x/build/stage"], home=None)
    text = (
        "\x1b[36mFile \x1b[39m\x1b[32m/data/x/build/stage/jupedsim/a.py:3"
        "\x1b[39m \x1b[32m/tmp/abc/f\x1b[39m"
    )
    assert scrubber.text(text) == (
        "\x1b[36mFile \x1b[39m\x1b[32mjupedsim/a.py:3\x1b[39m "
        "\x1b[32mtmp/abc/f\x1b[39m"
    )


def test_scrub_detects_leaks():
    scrubber = _runner._Scrubber([], home=None)
    with pytest.raises(_runner.PathLeakError):
        scrubber.json({"text": "see /home/"}, strict=True)
    with pytest.raises(_runner.PathLeakError):
        scrubber.json({"text": "\x1b[32m/home/\x1b[39m"}, strict=True)


def test_cli_passes_options(monkeypatch, tmp_path):
    calls = {}
    monkeypatch.setattr(_runner, "run", lambda **kw: calls.update(kw) or 0)
    code = cli.main(
        [
            "--standard",
            "imo",
            "--standard",
            "nist",
            "--notebook",
            "rimea-1",
            "--jobs",
            "3",
            "--timeout",
            "60",
            "--out",
            str(tmp_path),
            "--source-sha",
            "abc",
            "--version",
            "2.0.0",
        ]
    )
    assert code == 0
    assert calls == {
        "standards": ["imo", "nist"],
        "notebooks": ["rimea-1"],
        "out": tmp_path,
        "jobs": 3,
        "timeout": 60,
        "source_sha": "abc",
        "version": "2.0.0",
    }


def test_cli_defaults(monkeypatch, tmp_path):
    calls = {}
    monkeypatch.setattr(_runner, "run", lambda **kw: calls.update(kw) or 2)
    assert cli.main(["--out", str(tmp_path)]) == 2
    assert calls["jobs"] == 2
    assert calls["timeout"] == 3600
    assert calls["standards"] is None
    assert calls["notebooks"] is None


def test_cli_merge(monkeypatch, tmp_path):
    calls = {}
    monkeypatch.setattr(
        _runner,
        "merge",
        lambda dirs, out, **kwargs: (
            calls.update(dirs=dirs, out=out, **kwargs) or 0
        ),
    )
    code = cli.main(
        [
            "--merge",
            "a",
            "b",
            "--out",
            str(tmp_path),
            "--source-sha",
            "abc",
            "--version",
            "2.0.0",
        ]
    )
    assert code == 0
    assert calls == {
        "dirs": [type(tmp_path)("a"), type(tmp_path)("b")],
        "out": tmp_path,
        "source_sha": "abc",
        "version": "2.0.0",
    }
    calls.clear()
    assert cli.main(["--merge", "a", "--out", str(tmp_path)]) == 0
    assert calls["source_sha"] is None and calls["version"] is None


def test_cli_merge_with_selection_is_usage_error(tmp_path):
    with pytest.raises(SystemExit) as info:
        cli.main(["--merge", "a", "--standard", "imo", "--out", str(tmp_path)])
    assert info.value.code == 2


def test_cli_requires_out():
    with pytest.raises(SystemExit) as info:
        cli.main([])
    assert info.value.code == 2


def test_module_help():
    result = subprocess.run(
        [sys.executable, "-m", "jupedsim.validation_verification", "--help"],
        capture_output=True,
        text=True,
        env=os.environ,
    )
    assert result.returncode == 0
    assert result.stdout.startswith(
        "usage: python -m jupedsim.validation_verification"
    )


# Edge cases: a path left in the output or in a record, no record at all,
# a record line that is not an object.
EDGE_FIXTURES = {
    "imo-5": [
        _IMPORT,
        "print('/home/someone')",
        "vv.check('imo-5', passed=True, quantity='t', measured=1)",
    ],
    "imo-6": [
        _IMPORT,
        "vv.check('imo-6', passed=True, quantity='t', measured=1,"
        " note='at ' + os.path.join('/home', 'someone'))",
    ],
    "imo-7": [_IMPORT, "print('records nothing')"],
    "imo-8": [
        _IMPORT,
        "open(os.environ['JUPEDSIM_VV_RESULTS'], 'a').write('[1]\\n')",
        "vv.check('imo-8', passed=True, quantity='t', measured=1)",
    ],
}


@pytest.fixture(scope="module")
def edge_run(tmp_path_factory):
    base = tmp_path_factory.mktemp("vv-edge")
    notebook_dir = base / "notebooks"
    for slug, cells in EDGE_FIXTURES.items():
        _write_notebook(notebook_dir, "imo", slug, cells)
    out = base / "out"
    stale = out / "notebooks" / "imo" / "imo-1.ipynb"
    stale.parent.mkdir(parents=True)
    stale.write_text("{}")
    capture = _Capture()
    with capture:
        code = _runner.run(
            notebooks=list(EDGE_FIXTURES),
            out=out,
            jobs=4,
            timeout=300,
            notebook_dir=notebook_dir,
        )
    return code, out, capture.stdout


def test_path_left_in_output_is_error(edge_run):
    code, out, stdout = edge_run
    assert code == 0
    row = _load(out, "results.json")["rows"]["imo-5"]
    assert row["outcome"] == "Error"
    assert row["error"] == "absolute path remains in the executed notebook"
    assert not (out / "notebooks" / "imo" / "imo-5.ipynb").exists()
    entry = _load(out, "manifest.json")["notebooks"]["imo-5"]
    assert entry["path"] is None
    assert entry["status"] == "error"
    assert "ERROR imo-5: absolute path remains" in stdout


def test_path_left_in_record_is_error(edge_run):
    _, out, _ = edge_run
    text = (out / "results.json").read_text(encoding="utf-8")
    assert "/home/someone" not in text
    row = _load(out, "results.json")["rows"]["imo-6"]
    assert row["outcome"] == "Error"
    assert row["error"] == "absolute path remains in a record"
    assert row["records"][0]["passed"] is True


def test_no_record_has_error_text(edge_run):
    _, out, _ = edge_run
    row = _load(out, "results.json")["rows"]["imo-7"]
    assert row["outcome"] == "Error"
    assert row["notebook_status"] == "ok"
    assert row["error"] == "no record for row imo-7"


def test_record_line_not_an_object_is_ignored(edge_run):
    _, out, _ = edge_run
    row = _load(out, "results.json")["rows"]["imo-8"]
    assert row["outcome"] == "Pass"
    assert len(row["records"]) == 1


def test_run_removes_stale_notebooks(edge_run):
    _, out, _ = edge_run
    assert sorted(p.name for p in (out / "notebooks" / "imo").iterdir()) == [
        "imo-6.ipynb",
        "imo-7.ipynb",
        "imo-8.ipynb",
    ]


def test_missing_ipykernel_is_reported(monkeypatch, tmp_path):
    import importlib.util

    find_spec = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name, *a: None if name == "ipykernel" else find_spec(name, *a),
    )
    with pytest.raises(ImportError, match="ipykernel.*jupedsim\\[vv\\]"):
        _runner.run(notebooks=["imo-1"], out=tmp_path)


# The comparison with the expected outcomes (every fixture row: Pass).


def test_compare_reports_every_row(full_run, monkeypatch, capsys):
    _, out, _ = full_run
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert _runner.compare(out) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[:3] == [
        "MISMATCH imo-2: expected Pass, actual Fail",
        "MISMATCH imo-3: expected Pass, actual Pending",
        "MISMATCH imo-4: expected Pass, actual Error",
    ]
    table = [line.split() for line in lines[3:8]]
    assert table == [
        ["Standard", "Row", "Expected", "Actual", "Comparison"],
        ["imo", "imo-2", "Pass", "Fail", "MISMATCH"],
        ["imo", "imo-3", "Pass", "Pending", "MISMATCH"],
        ["imo", "imo-4", "Pass", "Error", "MISMATCH"],
        ["imo", "imo-1", "Pass", "Pass", "match"],
    ]
    assert lines[8] == "ERROR imo-4: cell 2: RuntimeError: boom in ."
    assert lines[9].startswith("expected rows not in the results (66): imo-5")
    assert lines[-1] == "compared 4 rows: 1 match, 3 mismatches"
    assert not any(line.startswith("::") for line in lines)


def test_compare_in_github_actions(full_run, tmp_path, monkeypatch, capsys):
    _, out, _ = full_run
    summary = tmp_path / "summary.md"
    summary.write_text("before\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert _runner.compare(out) == 0
    stdout = capsys.readouterr().out
    # One annotation for all mismatches (GitHub shows at most 10 per step).
    assert [line for line in stdout.splitlines() if line.startswith("::")] == [
        "::warning title=V+V outcome mismatches::3 of 4 rows differ from the "
        "expected outcome (details in the job summary):"
        "%0Aimo-2: expected Pass, actual Fail"
        "%0Aimo-3: expected Pass, actual Pending"
        "%0Aimo-4: expected Pass, actual Error"
    ]
    text = summary.read_text(encoding="utf-8")
    assert text.startswith("before\n## V+V outcomes compared")
    assert "jupedsim " + jupedsim.__version__ + ", source abc123." in text
    assert "**3 of 4 rows differ from the expected outcome.**" in text
    assert "| imo | imo-2 | Pass | Fail | **mismatch** |" in text
    assert "| imo | imo-1 | Pass | Pass | match |" in text
    assert text.index("imo-4 | Pass | Error") < text.index("imo-1 | Pass")
    assert "### Error rows" in text
    assert "<pre>cell 2: RuntimeError: boom in .</pre>" in text
    assert "### Expected rows not in the results" in text


def test_compare_all_match(full_run, tmp_path, monkeypatch, capsys):
    from jupedsim import validation_verification as vv

    _, out, _ = full_run
    expected = vv.expected_outcomes()
    actual = {
        "imo-2": vv.Outcome.FAIL,
        "imo-3": vv.Outcome.PENDING,
        "imo-4": vv.Outcome.ERROR,
    }
    # Looked up through the public API at call time.
    monkeypatch.setattr(vv, "expected_outcomes", lambda: expected | actual)
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert _runner.compare(out) == 0
    stdout = capsys.readouterr().out
    assert "MISMATCH" not in stdout and "::warning" not in stdout
    assert stdout.splitlines()[-1] == "compared 4 rows: 4 match, 0 mismatches"
    assert "**All 4 rows match the expected outcomes.**" in (
        summary.read_text(encoding="utf-8")
    )


def test_compare_escapes_annotations_and_markdown(
    tmp_path, monkeypatch, capsys
):
    rows = {
        "imo-1": {"outcome": "Error", "error": "a|b\n<x> 100%"},
    }
    (tmp_path / "results.json").write_text(
        json.dumps({"provenance": {}, "rows": rows}), encoding="utf-8"
    )
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert _runner.compare(tmp_path) == 0
    text = summary.read_text(encoding="utf-8")
    assert "<pre>a|b\n&lt;x&gt; 100%</pre>" in text
    assert "source —." in text


def test_compare_unreadable_results(tmp_path, capsys):
    assert _runner.compare(tmp_path) == 2
    assert "results.json" in capsys.readouterr().err
    (tmp_path / "results.json").write_text('{"rows": []}', encoding="utf-8")
    assert _runner.compare(tmp_path) == 2


def test_cli_compare(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(
        _runner, "compare", lambda directory: calls.append(directory) or 0
    )
    assert cli.main(["--compare", str(tmp_path)]) == 0
    assert calls == [tmp_path]


@pytest.mark.parametrize(
    "extra",
    [["--out", "x"], ["--merge", "a"], ["--standard", "imo"]],
)
def test_cli_compare_with_other_modes_is_usage_error(extra):
    with pytest.raises(SystemExit) as info:
        cli.main(["--compare", "x", *extra])
    assert info.value.code == 2
