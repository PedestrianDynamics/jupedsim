# SPDX-License-Identifier: LGPL-3.0-or-later
"""Sphinx extension ``vv_report``: outcomes and records of a V+V run.

The V+V report shows the results of a run of
``python -m jupedsim.validation_verification`` (the runner). The config
value ``vv_results_dir`` names the runner's output directory (``conf.py``
takes it from the environment variable ``JUPEDSIM_VV_RESULTS_DIR``);
empty means a fast build without results, in which every row shows
"Not run".

The config value ``vv_results_digest`` is set at ``config-inited`` to a
digest of ``results.json`` and the executed notebooks; it is an "env"
value, so a rebuild with persistent doctrees re-reads every page when the
run output changed, even under the same directory.

At ``builder-inited`` the executed notebooks
``<results dir>/notebooks/<std>/<slug>.ipynb`` are copied to
``_notebooks/<std>/<slug>.ipynb`` in the source tree (git-ignored; removed
in fast builds), and the PNG outputs of their cells tagged ``vv-scenario``
or ``vv-result`` are written to ``<outdir>/_vv_figures/<std>/<slug>/``.
Every row's notebook is written to ``<outdir>/_vv_downloads/<std>/<slug>.ipynb``
for download: the executed one where the build has it, else the notebook
as shipped in ``jupedsim.validation_verification`` (not executed).

Directives (each leaves a placeholder that is filled in on
``doctree-resolved``):

- ``vv-row <slug>``: outcome, expected outcome, a mismatch marker when
  they differ, one entry per record, the result figures, the link to
  the executed notebook (it also puts the notebook into a hidden toctree)
  and the notebook download.
- ``vv-figures <slug>`` (option ``:tag:``, default ``vv-scenario``): the
  figures of the notebook cells with that tag (or a note that the
  executed notebook has none, or that the build has no notebook).
- ``vv-standard-table <std>`` (option ``:rows:``, slugs separated by
  spaces or commas; default all rows of the standard): one table row per
  V+V row, in coverage order.
- ``vv-summary``: one card per standard with the outcome counts.
- ``vv-legend``: what each outcome means.
- ``vv-provenance``: where the results come from.

Row data (slug, standard, id, name) come from the ``coverage.json`` of the
``jupedsim.validation_verification`` package, the expected outcomes from
its ``expected_outcomes()``.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import posixpath
import re
import shutil
from collections.abc import Callable, Iterable, Mapping
from datetime import UTC, datetime
from importlib import resources
from pathlib import Path

from docutils import nodes
from docutils.parsers.rst import Directive, directives
from sphinx import addnodes
from sphinx.errors import ExtensionError
from sphinx.util import logging

logger = logging.getLogger(__name__)

OUTCOMES = ("Pass", "Fail", "Scripted", "Pending", "Not supported", "Error")
NOT_RUN = "Not run"
DISPLAY_STATES = (*OUTCOMES, NOT_RUN)
LEGEND = {
    "Pass": "every check of the row passed",
    "Fail": "at least one check of the row did not pass",
    "Scripted": (
        "every check passed, and at least one checks behaviour scripted "
        "with the JuPedSim API (no built-in model for it)"
    ),
    "Pending": "the standard defines the test; it is not covered yet",
    "Not supported": "JuPedSim does not provide the required functionality",
    "Error": "the notebook did not run to the end or recorded nothing",
    NOT_RUN: "no V+V run result is available in this build",
}
NOT_REACHED = "— (not reached)"
FIGURE_TAGS = ("vv-scenario", "vv-result")
NOTEBOOKS_DIR = "_notebooks"
FIGURES_DIR = "_vv_figures"
DOWNLOADS_DIR = "_vv_downloads"
MIN_SIG_DIGITS = 4
MAX_FLAT_LIST = 4
MAX_SEEDS_SHOWN = 8


# ------------------------------------------------------------------ data


def load_results(results_dir: str | os.PathLike | None) -> dict | None:
    """Read ``results.json`` from a runner output directory.

    Args:
        results_dir: The runner's ``--out`` directory; empty or ``None``
            means no results (fast build).

    Returns:
        The parsed ``results.json``, or ``None`` without a directory.

    Raises:
        FileNotFoundError: If the directory has no ``results.json``.
    """
    if not results_dir:
        return None
    path = Path(results_dir) / "results.json"
    if not path.is_file():
        raise FileNotFoundError(f"no results.json in {results_dir}")
    return json.loads(path.read_text(encoding="utf-8"))


def check_results(results: Mapping | None) -> None:
    """Check that every row of a ``results.json`` has a known outcome.

    Args:
        results: Parsed ``results.json`` or ``None``.

    Raises:
        ValueError: Naming the rows whose outcome is not in ``OUTCOMES``.
    """
    if results is None:
        return
    unknown = [
        f"{slug}: {row.get('outcome')!r}"
        for slug, row in results.get("rows", {}).items()
        if row.get("outcome") not in OUTCOMES
    ]
    if unknown:
        raise ValueError(
            "unknown outcome in results.json (" + ", ".join(unknown) + ")"
        )


def load_coverage() -> dict:
    """Return the ``coverage.json`` of ``jupedsim.validation_verification``.

    Returns:
        The parsed coverage (standards with their rows, in order).
    """
    files = resources.files("jupedsim.validation_verification")
    return json.loads((files / "coverage.json").read_text(encoding="utf-8"))


def load_expected() -> dict[str, str]:
    """Return the expected outcome of every row as display strings.

    Returns:
        Slug to expected outcome value (e.g. ``"Pass"``), coverage order.
    """
    from jupedsim import validation_verification as vv

    return {slug: o.value for slug, o in vv.expected_outcomes().items()}


def row_info(coverage: Mapping, slug: str) -> dict:
    """Return a row's coverage entry with its standard id added.

    Args:
        coverage: Parsed ``coverage.json``.
        slug: The row slug.

    Returns:
        The coverage row plus ``"standard"``.

    Raises:
        KeyError: If no row has the slug.
    """
    for std in coverage["standards"]:
        for row in std["tests"]:
            if row["slug"] == slug:
                return {**row, "standard": std["id"]}
    raise KeyError(slug)


def _standard(coverage, std_id):
    for std in coverage["standards"]:
        if std["id"] == std_id:
            return std
    raise KeyError(std_id)


def _result_row(results, slug):
    if results is None:
        return None
    return results.get("rows", {}).get(slug)


def row_outcome(results: Mapping | None, slug: str) -> str:
    """Return the row's outcome, or "Not run" when there is no result.

    Args:
        results: Parsed ``results.json`` or ``None``.
        slug: The row slug.

    Returns:
        One of ``DISPLAY_STATES``.
    """
    row = _result_row(results, slug)
    return row["outcome"] if row else NOT_RUN


def row_expected(
    results: Mapping | None, slug: str, expected: Mapping[str, str]
) -> str:
    """Return the row's expected outcome (from the results when present).

    Args:
        results: Parsed ``results.json`` or ``None``.
        slug: The row slug.
        expected: Slug to expected outcome, used without a result row.

    Returns:
        The expected outcome.
    """
    row = _result_row(results, slug)
    if row and row.get("expected"):
        return row["expected"]
    return expected[slug]


def _mismatch(results, slug, expected):
    """``(expected, actual)`` when the row ran and they differ, else None."""
    if _result_row(results, slug) is None:
        return None
    actual = row_outcome(results, slug)
    want = row_expected(results, slug, expected)
    return (want, actual) if want != actual else None


def _blocking(results, slug):
    row = _result_row(results, slug) or {}
    return any(
        "blocking" in str(r.get("note") or "").lower()
        for r in row.get("records", [])
    )


def summary_counts(
    coverage: Mapping, results: Mapping | None, expected: Mapping[str, str]
) -> dict[str, dict]:
    """Count the display states of each standard's rows.

    Args:
        coverage: Parsed ``coverage.json``.
        results: Parsed ``results.json`` or ``None``.
        expected: Slug to expected outcome.

    Returns:
        Per standard id: ``counts`` (state to count, in ``DISPLAY_STATES``
        order), ``total``, ``mismatches`` (``None`` without results) and
        ``blocking`` (rows whose records document blocking).
    """
    out = {}
    for std in coverage["standards"]:
        counts = dict.fromkeys(DISPLAY_STATES, 0)
        mismatches = 0
        blocking = 0
        for row in std["tests"]:
            slug = row["slug"]
            counts[row_outcome(results, slug)] += 1
            mismatches += _mismatch(results, slug, expected) is not None
            blocking += _blocking(results, slug)
        out[std["id"]] = {
            "counts": counts,
            "total": len(std["tests"]),
            "mismatches": None if results is None else mismatches,
            "blocking": blocking,
        }
    return out


# ------------------------------------------------------------------ format


def _esc(text) -> str:
    return html.escape(str(text))


def _state_class(state: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", state.lower()).strip("-")


def badge(state: str, extra: str = "") -> str:
    """Return the HTML of a status badge.

    Args:
        state: A display state (e.g. ``"Not supported"``).
        extra: Extra HTML appended inside the badge (e.g. a count).

    Returns:
        A ``span.vv-badge``.
    """
    return (
        f'<span class="vv-badge vv-badge-{_state_class(state)}">'
        f"{_esc(state)}{extra}</span>"
    )


def _sig(value: float, digits: int) -> str:
    text = f"{value:.{digits}g}"
    if "e" in text and 1 <= abs(value) < 1e16:
        # No exponent for ordinary magnitudes: 123456.7 -> 123457.
        text = f"{value:.0f}"
    return text


def format_number(value, bounds: Iterable[float] = ()) -> str:
    """Format a number with at least 4 significant digits.

    More digits are added until the printed value compares to every bound
    (<, ==, >) as the exact value does, so rounding never changes how a
    reader judges pass or fail. Values from 1 upwards are printed without
    an exponent.

    Args:
        value: The number (ints and other values are printed as is).
        bounds: Numeric bounds the value is compared with.

    Returns:
        The formatted value.
    """
    if not isinstance(value, float):
        return str(value)
    bounds = tuple(bounds)
    for digits in range(MIN_SIG_DIGITS, 18):
        text = _sig(value, digits)
        shown = float(text)
        if all(
            (shown > b) - (shown < b) == (value > b) - (value < b)
            for b in bounds
        ):
            return text
    return repr(value)


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fmt_item(v, bounds=()) -> str:
    if v is None:
        return NOT_REACHED
    if isinstance(v, list):
        return ", ".join(_fmt_item(x, bounds) for x in v)
    return format_number(v, bounds)


def _is_float(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def _is_scalar(v) -> bool:
    return not isinstance(v, (dict, list))


def _is_nested(v) -> bool:
    if isinstance(v, list):
        return len(v) > MAX_FLAT_LIST or not all(_is_scalar(x) for x in v)
    if isinstance(v, dict):
        return any(
            isinstance(x, dict) or (isinstance(x, list) and _is_nested(x))
            for x in v.values()
        )
    return False


def _series(v, label):
    """Map group -> {series: values}; the last key names the series."""
    groups: dict = {}

    def visit(x, path):
        if isinstance(x, dict):
            for k, sub in x.items():
                visit(sub, [*path, str(k)])
            return
        values = x if isinstance(x, list) else [x]
        values = [e if _is_scalar(e) else str(e) for e in values]
        name = path[-1] if path else label
        groups.setdefault(" / ".join(path[:-1]), {})[name] = values

    visit(v, [])
    return groups


def _units(unit, count):
    parts = [u.strip() for u in (unit or "").split(",")]
    if len(parts) != count or not all(parts):
        return [""] * count
    return ["" if u == "1" else u for u in parts]


def _titled(name, unit):
    return f"{name} [{unit}]" if unit else name


def _value_table(measured, quantity, unit):
    """Header and rows of a nested measured value (long format)."""
    groups = _series(measured, quantity or "value")
    lead = ["group"] if any(groups) else []
    names = {tuple(g) for g in groups.values()}
    lengths = {len(x) for g in groups.values() for x in g.values()}
    if len(names) == 1 and len(lengths) == 1:
        cols = list(next(iter(names)))
        header = (
            lead
            + ["point"]
            + [_titled(n, u) for n, u in zip(cols, _units(unit, len(cols)))]
        )
        rows = []
        for group, series in groups.items():
            first = [group] if lead else []
            for i in range(len(series[cols[0]])):
                rows.append(first + [i + 1] + [series[n][i] for n in cols])
        return header, rows
    all_names = {n for g in groups.values() for n in g}
    value = _titled("value", _units(unit, 1)[0] if len(all_names) == 1 else "")
    header = lead + ["series", "index", value]
    rows = []
    for group, series in groups.items():
        first = [group] if lead else []
        for name, values in series.items():
            rows += [first + [name, i + 1, x] for i, x in enumerate(values)]
    return header, rows


def _with_unit(text, unit):
    """Append the unit; "1" marks a dimensionless quantity."""
    return f"{text} {_esc(unit)}" if unit and unit != "1" else text


def _measured_numbers(measured):
    """The numbers of a flat measured value (scalar, list or dict)."""
    if _is_nested(measured):
        return []
    values = measured.values() if isinstance(measured, dict) else [measured]
    out = []
    for v in values:
        out += [x for x in (v if isinstance(v, list) else [v]) if _is_number(x)]
    return [float(x) for x in out]


def _shown_bounds(record):
    """Printed lower and upper bound (``None`` when absent).

    A bound gets enough digits to compare with every measured number as
    the exact bound does; the measured numbers are then printed against
    the printed bounds, so the printed values never contradict the badge.
    """
    numbers = _measured_numbers(record.get("measured"))
    return tuple(
        None
        if record.get(k) is None
        else (
            format_number(record[k], numbers)
            if _is_number(record[k])
            else _fmt_item(record[k])
        )
        for k in ("lower", "upper")
    )


def _accepted(record):
    lower, upper = _shown_bounds(record)
    unit = record.get("unit")
    if lower is not None and upper is not None:
        text = f"{_esc(lower)} – {_esc(upper)}"
    elif lower is not None:
        text = f"≥ {_esc(lower)}"
    elif upper is not None:
        text = f"≤ {_esc(upper)}"
    else:
        return ""
    return f'<span class="vv-range">accepted {_with_unit(text, unit)}</span>'


def _measured_html(record):
    measured = record.get("measured")
    quantity = record.get("quantity") or ""
    unit = record.get("unit") or ""
    bounds = tuple(
        float(b)
        for b in _shown_bounds(record)
        if b is not None and _is_float(b)
    )
    if _is_nested(measured):
        header, rows = _value_table(measured, quantity, unit)
        head = "".join(f"<th>{_esc(h)}</th>" for h in header)
        body = "".join(
            "<tr>"
            + "".join(f"<td>{_esc(_fmt_item(x))}</td>" for x in row)
            + "</tr>"
            for row in rows
        )
        return (
            f'<details class="vv-values"><summary>Show values '
            f"({len(rows)} rows)</summary>"
            '<div class="vv-values-wrap"><table class="vv-values-table">'
            f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody>"
            "</table></div></details>"
        )
    if isinstance(measured, dict):
        unit_note = f" [{_esc(unit)}]" if unit and unit != "1" else ""
        items = "".join(
            f"<li>{_esc(k)}: {_esc(_fmt_item(v, bounds))}</li>"
            for k, v in measured.items()
        )
        return f'<ul class="vv-items">{items}</ul>{unit_note}'
    if measured is None:
        return "not reported"
    return _with_unit(_esc(_fmt_item(measured, bounds)), unit)


def _seed_text(label, seed):
    if not isinstance(seed, list):
        return f"{label} {_esc(seed)}"
    if (
        len(seed) > MAX_FLAT_LIST
        and all(isinstance(s, int) and not isinstance(s, bool) for s in seed)
        and seed == list(range(seed[0], seed[0] + len(seed)))
    ):
        return f"{label}s {seed[0]}–{seed[-1]}"
    if len(seed) > MAX_SEEDS_SHOWN:
        head = ", ".join(_esc(s) for s in seed[:3])
        return f"{label}s {head}, …, {_esc(seed[-1])} ({len(seed)} {label}s)"
    return f"{label}s {', '.join(_esc(s) for s in seed)}"


def _files(value):
    files = value if isinstance(value, list) else [value]
    return ", ".join(f"<code>{_esc(f)}</code>" for f in files)


def _record_html(record) -> str:
    kind = record.get("kind")
    if kind in ("pending", "not_supported"):
        state = "Pending" if kind == "pending" else "Not supported"
        return (
            '<li class="vv-record">'
            f"{badge(state)} {_esc(record.get('reason', ''))}"
            "</li>"
        )
    state = "Pass" if record.get("passed") else "Fail"
    parts = [
        '<p class="vv-record-head">'
        f"{badge(state)} <strong>{_esc(record.get('quantity', ''))}</strong>"
        "</p>",
        f'<p class="vv-measured">{_measured_html(record)}',
    ]
    accepted = _accepted(record)
    if accepted:
        parts[-1] += f"<br>{accepted}"
    parts[-1] += "</p>"
    details = []
    if record.get("n") is not None:
        details.append(f"n = {_esc(record['n'])}")
    if record.get("seed") is not None:
        details.append(_seed_text("seed", record["seed"]))
    if record.get("premovement_seed") is not None:
        details.append(
            _seed_text("premovement seed", record["premovement_seed"])
        )
    if record.get("model"):
        details.append(f"model <code>{_esc(record['model'])}</code>")
    if details:
        parts.append('<p class="vv-run">' + " &middot; ".join(details) + "</p>")
    extra = []
    if record.get("scenario_file"):
        extra.append(f"Scenario: {_files(record['scenario_file'])}")
    if record.get("rule"):
        extra.append(f"Rule: {_esc(record['rule'])}")
    if record.get("scripted"):
        extra.append(f"Scripted: {_esc(record['scripted'])}")
    if record.get("note"):
        extra.append(f"Note: {_esc(record['note'])}")
    if extra:
        parts.append(
            '<ul class="vv-record-notes">'
            + "".join(f"<li>{e}</li>" for e in extra)
            + "</ul>"
        )
    return '<li class="vv-record">' + "".join(parts) + "</li>"


def render_figures(uris: Iterable[str], caption: str) -> str:
    """Return figures for image URIs, each with the same caption.

    Args:
        uris: Image URIs relative to the page.
        caption: Caption text.

    Returns:
        ``figure.vv-figure`` elements (empty string without images).
    """
    return "".join(
        f'<figure class="vv-figure"><img src="{_esc(uri)}" '
        f'alt="{_esc(caption)}" loading="lazy">'
        f"<figcaption>{_esc(caption)}</figcaption></figure>"
        for uri in uris
    )


def render_figures_block(
    uris: Iterable[str], what: str, *, has_notebook: bool
) -> str:
    """Return the figures of a ``vv-figures`` block, or why there are none.

    Args:
        uris: Image URIs relative to the page.
        what: ``"Scenario"`` or ``"Result"``.
        has_notebook: Whether this build has the row's executed notebook.

    Returns:
        The figures, or a ``p.vv-note``.
    """
    uris = list(uris)
    if uris:
        return render_figures(
            uris, f"{what} figure from the executed notebook."
        )
    if has_notebook:
        return (
            '<p class="vv-note">The executed notebook has no '
            f"{_esc(what.lower())} figure.</p>"
        )
    return (
        f'<p class="vv-note">{_esc(what)} figure: not available in this '
        "build.</p>"
    )


def render_row(
    slug: str,
    results: Mapping | None,
    expected: Mapping[str, str],
    *,
    notebook_href: str | None = None,
    figures: Iterable[str] = (),
    download_href: str | None = None,
    download_executed: bool = False,
) -> str:
    """Return the status block of one V+V row.

    Args:
        slug: The row slug.
        results: Parsed ``results.json`` or ``None`` (fast build).
        expected: Slug to expected outcome.
        notebook_href: Link to the executed notebook page, if built.
        figures: URIs of the result figures.
        download_href: Link to the notebook file (``.ipynb``), if any.
        download_executed: Whether that file is the executed notebook
            (else the notebook as shipped, not executed).

    Returns:
        A ``div.vv-row`` with outcome, expected outcome, mismatch marker,
        records, figures, the notebook link and the notebook download.
    """
    outcome = row_outcome(results, slug)
    want = row_expected(results, slug, expected)
    head = (
        '<p class="vv-status">'
        f'<span class="vv-label">Outcome</span> {badge(outcome)} '
        f'<span class="vv-label">Expected</span> {badge(want)}'
    )
    mismatch = _mismatch(results, slug, expected)
    if mismatch:
        head += (
            ' <span class="vv-mismatch">Mismatch: expected '
            f"{_esc(mismatch[0])}, actual {_esc(mismatch[1])}</span>"
        )
    parts = [head + "</p>"]
    row = _result_row(results, slug)
    if row is None:
        parts.append(
            '<p class="vv-note">No V+V run result for this row in this '
            "build.</p>"
        )
    else:
        status = row.get("notebook_status")
        if status and status != "ok":
            parts.append(
                '<p class="vv-note">Notebook status: '
                f"<code>{_esc(status)}</code></p>"
            )
        if row.get("error"):
            parts.append(f'<pre class="vv-error">{_esc(row["error"])}</pre>')
        records = row.get("records") or []
        if records:
            parts.append(
                '<ul class="vv-records">'
                + "".join(_record_html(r) for r in records)
                + "</ul>"
            )
        else:
            parts.append('<p class="vv-note">No records.</p>')
    parts.append(
        render_figures(figures, "Result figure from the executed notebook.")
    )
    if notebook_href:
        parts.append(
            '<p class="vv-notebook">Executed notebook: '
            f'<a href="{_esc(notebook_href)}">{_esc(slug)}</a></p>'
        )
    else:
        parts.append(
            '<p class="vv-notebook">Executed notebook: not available in '
            "this build.</p>"
        )
    if download_href:
        state = "executed" if download_executed else "not executed"
        parts.append(
            f'<p class="vv-download"><a href="{_esc(download_href)}" '
            f'download="{_esc(slug)}.ipynb">Download {_esc(slug)}.ipynb</a> '
            f"({state})</p>"
        )
    return '<div class="vv-row">' + "".join(parts) + "</div>"


def render_standard_table(
    coverage: Mapping,
    std_id: str,
    results: Mapping | None,
    expected: Mapping[str, str],
    *,
    href: Callable[[str], str],
    titles: Mapping[str, str] | None = None,
    slugs: Iterable[str] | None = None,
) -> str:
    """Return the table of a standard's rows, in coverage order.

    Args:
        coverage: Parsed ``coverage.json``.
        std_id: The standard id (e.g. ``"nist"``).
        results: Parsed ``results.json`` or ``None``.
        expected: Slug to expected outcome.
        href: Slug to the URI of the row page.
        titles: Slug to title (default: the coverage row name).
        slugs: Only these rows (default: all rows of the standard).

    Returns:
        A ``table.vv-table``.

    Raises:
        KeyError: If the standard is unknown or a slug is not one of its
            rows.
    """
    std = _standard(coverage, std_id)
    rows = std["tests"]
    if slugs is not None:
        wanted = set(slugs)
        unknown = wanted - {r["slug"] for r in rows}
        if unknown:
            raise KeyError(f"not rows of {std_id}: {sorted(unknown)}")
        rows = [r for r in rows if r["slug"] in wanted]
    titles = titles or {}
    lines = [
        '<table class="vv-table"><thead><tr><th>Test</th><th>Title</th>'
        "<th>Outcome</th><th>Expected</th></tr></thead><tbody>"
    ]
    for row in rows:
        slug = row["slug"]
        title = titles.get(slug) or row.get("name") or slug
        outcome = badge(row_outcome(results, slug))
        mismatch = _mismatch(results, slug, expected)
        if mismatch:
            outcome += ' <span class="vv-mismatch">mismatch</span>'
        if _blocking(results, slug):
            outcome += ' <span class="vv-blocking">blocking documented</span>'
        lines.append(
            "<tr>"
            f'<td data-label="Test">{_esc(row["id"])}</td>'
            f'<td data-label="Title"><a href="{_esc(href(slug))}">'
            f"{_esc(title)}</a></td>"
            f'<td data-label="Outcome">{outcome}</td>'
            f'<td data-label="Expected">'
            f"{badge(row_expected(results, slug, expected))}</td>"
            "</tr>"
        )
    lines.append("</tbody></table>")
    return "".join(lines)


def render_summary(
    coverage: Mapping,
    results: Mapping | None,
    expected: Mapping[str, str],
    *,
    href: Callable[[str], str],
) -> str:
    """Return one card per standard with its outcome counts.

    Args:
        coverage: Parsed ``coverage.json``.
        results: Parsed ``results.json`` or ``None``.
        expected: Slug to expected outcome.
        href: Standard id to the URI of the standard page.

    Returns:
        A ``div.vv-cards``.
    """
    counts = summary_counts(coverage, results, expected)
    cards = []
    for std in coverage["standards"]:
        c = counts[std["id"]]
        chips = "".join(
            f'<span class="vv-badge vv-badge-{_state_class(state)}'
            f'{"" if n else " vv-zero"}">{_esc(state)} <span>{n}</span></span>'
            for state, n in c["counts"].items()
            if state != NOT_RUN or results is None or n
        )
        foot = []
        ran = c["total"] - c["counts"][NOT_RUN]
        if c["mismatches"] is not None and ran:
            foot.append(f"Mismatches with expected: {c['mismatches']}")
        if c["blocking"]:
            foot.append(f"Blocking documented: {c['blocking']}")
        foot_html = "".join(f'<p class="vv-foot">{f}</p>' for f in foot)
        cards.append(
            '<article class="vv-card">'
            f'<h2><a href="{_esc(href(std["id"]))}">{_esc(std["name"])}</a>'
            "</h2>"
            f'<p class="vv-count">{c["total"]} <span>rows</span></p>'
            f'<p class="vv-full">{_esc(std["full_name"])}</p>'
            f'<div class="vv-chips">{chips}</div>{foot_html}</article>'
        )
    return '<div class="vv-cards">' + "".join(cards) + "</div>"


def render_legend(*, show_not_run: bool = True) -> str:
    """Return the legend of the display states.

    Args:
        show_not_run: Whether to explain "Not run" (some row has no
            result in this build).

    Returns:
        A ``div.vv-legend``.
    """
    items = "".join(
        f"<span>{badge(state)} <b>{_esc(text)}</b></span>"
        for state, text in LEGEND.items()
        if show_not_run or state != NOT_RUN
    )
    return f'<div class="vv-legend" aria-label="Outcome legend">{items}</div>'


def _format_time(ts):
    try:
        dt = datetime.fromisoformat(str(ts))
    except ValueError:
        return str(ts)
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC)
    return dt.strftime("%Y-%m-%d %H:%M UTC")


def render_provenance(results: Mapping | None) -> str:
    """Return where the shown results come from.

    Args:
        results: Parsed ``results.json`` or ``None``.

    Returns:
        A ``ul.vv-provenance`` (or a paragraph without results).
    """
    if results is None:
        return (
            '<p class="vv-provenance">No V+V run: this build shows the '
            "pages without results; every row is shown as "
            f"{badge(NOT_RUN)}.</p>"
        )
    prov = results.get("provenance") or {}
    items = [
        f"Run with jupedsim {_esc(prov.get('jupedsim_version') or 'unknown')}"
    ]
    if prov.get("version"):
        items.append(f"Version {_esc(prov['version'])}")
    if prov.get("source_sha"):
        items.append(
            f"Source commit <code>{_esc(prov['source_sha'][:12])}</code>"
        )
    if prov.get("timestamp"):
        items.append(f"Started {_esc(_format_time(prov['timestamp']))}")
    return (
        '<ul class="vv-provenance">'
        + "".join(f"<li>{i}</li>" for i in items)
        + "</ul>"
    )


def notebook_figures(nb: Mapping) -> dict[str, list[bytes]]:
    """Return the PNG outputs of the cells tagged ``vv-scenario``/``vv-result``.

    Args:
        nb: A parsed notebook (nbformat 4 JSON).

    Returns:
        Tag to the PNG images, in cell and output order; tags without
        images are left out.
    """
    out: dict[str, list[bytes]] = {}
    for cell in nb.get("cells", []):
        tags = cell.get("metadata", {}).get("tags", [])
        for tag in FIGURE_TAGS:
            if tag not in tags:
                continue
            for output in cell.get("outputs", []):
                data = output.get("data", {}).get("image/png")
                if data is None:
                    continue
                if isinstance(data, list):
                    data = "".join(data)
                out.setdefault(tag, []).append(base64.b64decode(data))
    return out


# ------------------------------------------------------------------ sphinx


class VVRowNode(nodes.General, nodes.Element):
    """Placeholder for ``vv-row``."""


class VVFiguresNode(nodes.General, nodes.Element):
    """Placeholder for ``vv-figures``."""


class VVStandardTableNode(nodes.General, nodes.Element):
    """Placeholder for ``vv-standard-table``."""


class VVSummaryNode(nodes.General, nodes.Element):
    """Placeholder for ``vv-summary``."""


class VVLegendNode(nodes.General, nodes.Element):
    """Placeholder for ``vv-legend``."""


class VVProvenanceNode(nodes.General, nodes.Element):
    """Placeholder for ``vv-provenance``."""


def _notebook_doc(slug: str, std_id: str) -> str:
    return f"{NOTEBOOKS_DIR}/{std_id}/{slug}"


def _coverage(app):
    if not hasattr(app, "vv_coverage"):
        app.vv_coverage = load_coverage()
        app.vv_expected = load_expected()
    return app.vv_coverage


class _SlugDirective(Directive):
    required_arguments = 1
    has_content = False

    def _slug(self):
        env = self.state.document.settings.env
        slug = self.arguments[0]
        try:
            info = row_info(_coverage(env.app), slug)
        except KeyError:
            raise self.error(f"unknown V+V row {slug!r}") from None
        return slug, info["standard"]


class VVRowDirective(_SlugDirective):
    def run(self):
        slug, std_id = self._slug()
        env = self.state.document.settings.env
        node = VVRowNode(slug=slug, standard=std_id)
        out = [node]
        doc = _notebook_doc(slug, std_id)
        if doc in env.found_docs:
            # The executed notebook hangs below its row page.
            toc = addnodes.toctree()
            toc["parent"] = env.docname
            toc["entries"] = [(None, doc)]
            toc["includefiles"] = [doc]
            toc["maxdepth"] = -1
            toc["caption"] = None
            toc["glob"] = False
            toc["hidden"] = True
            toc["includehidden"] = False
            toc["numbered"] = 0
            toc["titlesonly"] = False
            wrapper = nodes.compound(classes=["toctree-wrapper"])
            wrapper += toc
            out.append(wrapper)
        return out


class VVFiguresDirective(_SlugDirective):
    option_spec = {"tag": lambda arg: directives.choice(arg, FIGURE_TAGS)}

    def run(self):
        slug, std_id = self._slug()
        tag = self.options.get("tag", "vv-scenario")
        return [VVFiguresNode(slug=slug, standard=std_id, tag=tag)]


class VVStandardTableDirective(Directive):
    required_arguments = 1
    has_content = False
    option_spec = {"rows": directives.unchanged}

    def run(self):
        env = self.state.document.settings.env
        std_id = self.arguments[0]
        rows = self.options.get("rows")
        slugs = re.split(r"[\s,]+", rows.strip()) if rows else None
        try:
            # Validate now, so a typo fails the read with a location.
            render_standard_table(
                _coverage(env.app),
                std_id,
                None,
                env.app.vv_expected,
                href=str,
                slugs=slugs,
            )
        except KeyError as err:
            raise self.error(f"vv-standard-table: {err}") from None
        return [VVStandardTableNode(standard=std_id, slugs=slugs)]


def _simple_directive(node_class):
    class _Directive(Directive):
        has_content = False

        def run(self):
            return [node_class()]

    return _Directive


def _out_href(app, fromdocname, path):
    base = posixpath.dirname(app.builder.get_target_uri(fromdocname))
    return posixpath.relpath(path, base or ".")


def _download_path(std_id, slug):
    return f"{DOWNLOADS_DIR}/{std_id}/{slug}.ipynb"


def _figures_of(app, fromdocname, slug, std_id, tag):
    names = app.vv_figure_files.get(slug, {}).get(tag, [])
    return [
        _out_href(app, fromdocname, f"{FIGURES_DIR}/{std_id}/{slug}/{name}")
        for name in names
    ]


def _title(env, docname, prefix):
    title = env.titles.get(docname)
    text = title.astext() if title is not None else ""
    return text.removeprefix(prefix)


def _raw(markup):
    return nodes.raw("", markup, format="html")


def process_nodes(app, doctree, fromdocname):
    env = app.env
    coverage = _coverage(app)
    results = app.vv_results
    expected = app.vv_expected
    builder = app.builder

    def doc_href(docname):
        return builder.get_relative_uri(fromdocname, docname)

    for node in list(doctree.findall(VVRowNode)):
        slug, std_id = node["slug"], node["standard"]
        doc = _notebook_doc(slug, std_id)
        href = doc_href(doc) if doc in env.all_docs else None
        figures = _figures_of(app, fromdocname, slug, std_id, "vv-result")
        executed = app.vv_downloads.get(slug)
        download = (
            None
            if executed is None
            else _out_href(app, fromdocname, _download_path(std_id, slug))
        )
        node.replace_self(
            _raw(
                render_row(
                    slug,
                    results,
                    expected,
                    notebook_href=href,
                    figures=figures,
                    download_href=download,
                    download_executed=bool(executed),
                )
            )
        )
    for node in list(doctree.findall(VVFiguresNode)):
        figures = _figures_of(
            app, fromdocname, node["slug"], node["standard"], node["tag"]
        )
        what = "Scenario" if node["tag"] == "vv-scenario" else "Result"
        doc = _notebook_doc(node["slug"], node["standard"])
        node.replace_self(
            _raw(
                render_figures_block(
                    figures, what, has_notebook=doc in env.all_docs
                )
            )
        )
    for node in list(doctree.findall(VVStandardTableNode)):
        std_id = node["standard"]
        std = _standard(coverage, std_id)
        titles = {
            row["slug"]: _title(
                env, f"{std_id}/{row['slug']}", f"{row['id']}: "
            )
            for row in std["tests"]
        }
        node.replace_self(
            _raw(
                render_standard_table(
                    coverage,
                    std_id,
                    results,
                    expected,
                    href=lambda slug, s=std_id: doc_href(f"{s}/{slug}"),
                    titles=titles,
                    slugs=node["slugs"],
                )
            )
        )
    for node in list(doctree.findall(VVSummaryNode)):
        node.replace_self(
            _raw(
                render_summary(
                    coverage,
                    results,
                    expected,
                    href=lambda s: doc_href(f"{s}/index"),
                )
            )
        )
    for node in list(doctree.findall(VVLegendNode)):
        show_not_run = any(
            row_outcome(results, row["slug"]) == NOT_RUN
            for std in coverage["standards"]
            for row in std["tests"]
        )
        node.replace_self(_raw(render_legend(show_not_run=show_not_run)))
    for node in list(doctree.findall(VVProvenanceNode)):
        node.replace_self(_raw(render_provenance(results)))


def _copy_notebooks(app, results_dir):
    """Copy the executed notebooks into ``_notebooks`` (fresh each build)."""
    dest = Path(app.srcdir) / NOTEBOOKS_DIR
    if dest.exists():
        shutil.rmtree(dest)
    copied = {}
    if not results_dir:
        return copied
    src = Path(results_dir) / "notebooks"
    for std in _coverage(app)["standards"]:
        for row in std["tests"]:
            nb = src / std["id"] / f"{row['slug']}.ipynb"
            if not nb.is_file():
                logger.info(
                    "vv_report: no executed notebook for %s", row["slug"]
                )
                continue
            target = dest / std["id"] / nb.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(nb, target)
            copied[row["slug"]] = (std["id"], target)
    return copied


def _write_figures(app, copied):
    """Write the tagged notebook figures to ``<outdir>/_vv_figures``."""
    files: dict[str, dict[str, list[str]]] = {}
    out = Path(app.outdir) / FIGURES_DIR
    if out.exists():
        shutil.rmtree(out)
    if app.builder.format != "html":
        return files
    for slug, (std_id, path) in copied.items():
        nb = json.loads(path.read_text(encoding="utf-8"))
        for tag, images in notebook_figures(nb).items():
            folder = out / std_id / slug
            folder.mkdir(parents=True, exist_ok=True)
            for i, png in enumerate(images):
                name = f"{tag}-{i}.png"
                (folder / name).write_bytes(png)
                files.setdefault(slug, {}).setdefault(tag, []).append(name)
    return files


def _write_downloads(app, copied):
    """Write every row's notebook to ``<outdir>/_vv_downloads``.

    The executed notebook where the build has one, else the notebook as
    shipped in ``jupedsim.validation_verification`` (not executed). Returns
    slug to whether the written file is the executed notebook.
    """
    out = Path(app.outdir) / DOWNLOADS_DIR
    if out.exists():
        shutil.rmtree(out)
    if app.builder.format != "html":
        return {}
    shipped = resources.files("jupedsim.validation_verification") / "notebooks"
    written: dict[str, bool] = {}
    for std in _coverage(app)["standards"]:
        for row in std["tests"]:
            slug = row["slug"]
            if slug in copied:
                data = copied[slug][1].read_bytes()
            else:
                source = shipped / std["id"] / f"{slug}.ipynb"
                if not source.is_file():
                    continue
                data = source.read_bytes()
            target = out / std["id"] / f"{slug}.ipynb"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            written[slug] = slug in copied
    return written


def results_digest(results_dir: str | os.PathLike | None) -> str:
    """Return a digest of the run output the report shows.

    It covers ``results.json`` and every executed notebook (names and
    contents), so a rebuild notices a changed run in the same directory.

    Args:
        results_dir: The runner's ``--out`` directory; empty or ``None``
            means no results (fast build).

    Returns:
        A hex digest, or ``""`` without a directory.
    """
    if not results_dir:
        return ""
    root = Path(results_dir)
    files = [root / "results.json"]
    files += sorted((root / "notebooks").glob("*/*.ipynb"))
    digest = hashlib.sha256()
    for path in files:
        if not path.is_file():
            continue
        data = path.read_bytes()
        name = path.relative_to(root).as_posix().encode()
        digest.update(b"%d:%s:%d:" % (len(name), name, len(data)))
        digest.update(data)
    return digest.hexdigest()


def config_inited(app, config):
    # The digest is an "env" config value: when the run output changes,
    # Sphinx re-reads and rewrites every page (summary and tables
    # included), and newly present notebooks get their toctree entries.
    config.vv_results_digest = results_digest(config.vv_results_dir)


def builder_inited(app):
    results_dir = app.config.vv_results_dir
    try:
        app.vv_results = load_results(results_dir)
        check_results(app.vv_results)
    except (OSError, ValueError) as err:
        raise ExtensionError(f"vv_report: {err}") from err
    _coverage(app)
    copied = _copy_notebooks(app, results_dir)
    app.vv_figure_files = _write_figures(app, copied)
    app.vv_downloads = _write_downloads(app, copied)
    if app.vv_results is None:
        logger.info("vv_report: no results (fast build); rows show Not run")
    else:
        logger.info(
            "vv_report: %d result rows, %d executed notebooks",
            len(app.vv_results.get("rows", {})),
            len(copied),
        )


def setup(app):
    # Changing the results directory changes which notebook pages exist.
    app.add_config_value("vv_results_dir", "", "env")
    # Set at config-inited from the content of the results directory.
    app.add_config_value("vv_results_digest", "", "env")
    for node in (
        VVRowNode,
        VVFiguresNode,
        VVStandardTableNode,
        VVSummaryNode,
        VVLegendNode,
        VVProvenanceNode,
    ):
        app.add_node(node)
    app.add_directive("vv-row", VVRowDirective)
    app.add_directive("vv-figures", VVFiguresDirective)
    app.add_directive("vv-standard-table", VVStandardTableDirective)
    app.add_directive("vv-summary", _simple_directive(VVSummaryNode))
    app.add_directive("vv-legend", _simple_directive(VVLegendNode))
    app.add_directive("vv-provenance", _simple_directive(VVProvenanceNode))
    app.connect("config-inited", config_inited)
    app.connect("builder-inited", builder_inited)
    app.connect("doctree-resolved", process_nodes)
    return {
        "version": "0.1",
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
