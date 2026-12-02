# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests of the V+V report extension (jupedsim.org/vv/_ext/vv_report.py).

The functions behind the directives are tested without a Sphinx app.
"""

import base64
import html
import pathlib
import re
import sys

import pytest

pytest.importorskip("docutils")
pytest.importorskip("sphinx")

_EXT = pathlib.Path(__file__).resolve().parents[3] / "jupedsim.org/vv/_ext"
sys.path.insert(0, str(_EXT))

import vv_report  # noqa: E402

COVERAGE = {
    "standards": [
        {
            "id": "imo",
            "name": "IMO MSC.1/Circ.1533",
            "full_name": "Revised Guidelines",
            "tests": [
                {"slug": "imo-1", "id": "IMO 1", "name": "Corridor"},
                {"slug": "imo-2", "id": "IMO 2", "name": "Stairs up"},
                {"slug": "imo-3", "id": "IMO 3", "name": "Stairs down"},
            ],
        },
        {
            "id": "nist",
            "name": "NIST TN 1822",
            "full_name": "The Process of V+V",
            "tests": [
                {"slug": "nist-2-8", "id": "Verif.2.8", "name": "Counterflow"},
                {"slug": "nist-2-5", "id": "Verif.2.5", "name": "Smoke"},
            ],
        },
    ]
}

EXPECTED = {
    "imo-1": "Pass",
    "imo-2": "Pass",
    "imo-3": "Pending",
    "nist-2-8": "Pass",
    "nist-2-5": "Scripted",
}


def _check(row, **fields):
    record = {
        "row": row,
        "kind": "check",
        "passed": True,
        "quantity": "evacuation_time",
        "measured": 30.3,
        "unit": "s",
        "n": 1,
        "seed": 42,
        "model": "CollisionFreeSpeedModel",
        "rule": "bound: 25.3 <= measured <= 38",
    }
    record.update(fields)
    return record


RESULTS = {
    "provenance": {
        "jupedsim_version": "2.0.0",
        "source_sha": "0123456789abcdef",
        "version": "v2.0.0",
        "timestamp": "2026-12-02T15:53:32.459878+00:00",
    },
    "rows": {
        "imo-1": {
            "outcome": "Pass",
            "expected": "Pass",
            "records": [_check("imo-1", lower=25.333333, upper=38.0)],
            "notebook_status": "ok",
            "error": None,
        },
        "imo-2": {
            "outcome": "Fail",
            "expected": "Pass",
            "records": [
                _check(
                    "imo-2",
                    passed=False,
                    quantity="stair_time",
                    measured=10.75,
                    lower=9.5,
                    upper=10.5,
                    premovement_seed=7,
                    scenario_file="scenarios/imo/imo-2.json",
                    note="blocking documented at level 3",
                    scripted=None,
                )
            ],
            "notebook_status": "acceptance_failed",
            "error": None,
        },
        "imo-3": {
            "outcome": "Scripted",
            "expected": "Pending",
            "records": [
                _check(
                    "imo-3",
                    scripted="the adapter's speed factor",
                    seed=[1, 2, 3],
                )
            ],
            "notebook_status": "ok",
            "error": None,
        },
        "nist-2-8": {
            "outcome": "Pass",
            "expected": "Pass",
            "records": [
                _check(
                    "nist-2-8",
                    quantity="last_entry_time",
                    measured={"counterflow_0": 50.6, "counterflow_50": None},
                    scenario_file=["scenarios/nist/a.json", "b.json"],
                    note="blocking documented at counterflow 50",
                )
            ],
            "notebook_status": "ok",
            "error": None,
        },
        "nist-2-5": {
            "outcome": "Not supported",
            "expected": "Scripted",
            "records": [
                {
                    "row": "nist-2-5",
                    "kind": "not_supported",
                    "reason": "JuPedSim has no smoke model",
                }
            ],
            "notebook_status": "ok",
            "error": None,
        },
    },
}


def _text(markup):
    """Visible text of an HTML fragment, whitespace collapsed."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def _href(slug):
    return f"../{slug.split('-')[0]}/{slug}.html"


# ------------------------------------------------------------------ row


def test_row_shows_outcome_and_expected_without_mismatch():
    out = vv_report.render_row("imo-1", RESULTS, EXPECTED)
    text = _text(out)
    assert "Outcome Pass" in text
    assert "Expected Pass" in text
    assert "vv-badge-pass" in out
    assert "vv-mismatch" not in out
    assert "Mismatch" not in text


def test_row_marks_mismatch():
    out = vv_report.render_row("imo-2", RESULTS, EXPECTED)
    text = _text(out)
    assert "Outcome Fail" in text
    assert "Expected Pass" in text
    assert "vv-mismatch" in out
    assert "Mismatch: expected Pass, actual Fail" in text


def test_row_expected_comes_from_results_when_present():
    expected = dict(EXPECTED, **{"imo-2": "Fail"})
    out = vv_report.render_row("imo-2", RESULTS, expected)
    assert "Mismatch: expected Pass, actual Fail" in _text(out)


def test_row_renders_record_fields():
    text = _text(vv_report.render_row("imo-2", RESULTS, EXPECTED))
    assert "stair_time" in text
    assert "10.75 s" in text
    assert "accepted 9.5 – 10.5 s" in text
    assert "n = 1" in text
    assert "seed 42" in text
    assert "premovement seed 7" in text
    assert "CollisionFreeSpeedModel" in text
    assert "bound: 25.3 <= measured <= 38" in text
    assert "scenarios/imo/imo-2.json" in text
    assert "blocking documented at level 3" in text
    # the failing check carries its own status
    assert "Fail stair_time" in text


def test_row_renders_scripted_and_seed_lists():
    text = _text(vv_report.render_row("imo-3", RESULTS, EXPECTED))
    assert "Scripted: the adapter's speed factor" in text
    assert "seeds 1, 2, 3" in text


def test_row_renders_dict_measured_with_not_reached():
    text = _text(vv_report.render_row("nist-2-8", RESULTS, EXPECTED))
    assert "counterflow_0: 50.6" in text
    assert "counterflow_50: — (not reached)" in text
    assert "scenarios/nist/a.json" in text and "b.json" in text


def test_row_renders_declared_reason():
    text = _text(vv_report.render_row("nist-2-5", RESULTS, EXPECTED))
    assert "Outcome Not supported" in text
    assert "Expected Scripted" in text
    assert "Not supported: JuPedSim has no smoke model" in text


def test_row_without_results_is_not_run():
    out = vv_report.render_row("imo-2", None, EXPECTED)
    text = _text(out)
    assert "Outcome Not run" in text
    assert "vv-badge-not-run" in out
    assert "Expected Pass" in text
    assert "vv-mismatch" not in out
    assert "stair_time" not in text


def test_row_missing_from_results_is_not_run():
    results = {"provenance": {}, "rows": {}}
    text = _text(vv_report.render_row("imo-1", results, EXPECTED))
    assert "Outcome Not run" in text
    assert "Mismatch" not in text


def test_row_shows_notebook_error():
    results = {
        "provenance": {},
        "rows": {
            "imo-1": {
                "outcome": "Error",
                "expected": "Pass",
                "records": [],
                "notebook_status": "error",
                "error": "ZeroDivisionError: division by zero",
            }
        },
    }
    text = _text(vv_report.render_row("imo-1", results, EXPECTED))
    assert "Outcome Error" in text
    assert "ZeroDivisionError: division by zero" in text
    assert "No records" in text


def test_row_links_notebook_and_figures():
    out = vv_report.render_row(
        "imo-1",
        RESULTS,
        EXPECTED,
        notebook_href="../_notebooks/imo/imo-1.html",
        figures=["../_vv_figures/imo/imo-1/vv-result-0.png"],
    )
    assert 'href="../_notebooks/imo/imo-1.html"' in out
    assert 'src="../_vv_figures/imo/imo-1/vv-result-0.png"' in out
    no_nb = _text(vv_report.render_row("imo-1", None, EXPECTED))
    assert "Executed notebook: not available in this build" in no_nb


def test_row_escapes_html():
    results = {
        "provenance": {},
        "rows": {
            "imo-1": {
                "outcome": "Pass",
                "expected": "Pass",
                "records": [_check("imo-1", rule="a <b> & c")],
                "notebook_status": "ok",
                "error": None,
            }
        },
    }
    out = vv_report.render_row("imo-1", results, EXPECTED)
    assert "a &lt;b&gt; &amp; c" in out
    assert "<b>" not in out


def test_nested_measured_becomes_value_table():
    results = {
        "provenance": {},
        "rows": {
            "imo-1": {
                "outcome": "Pass",
                "expected": "Pass",
                "records": [
                    _check(
                        "imo-1",
                        quantity="fd",
                        measured={
                            "main": {
                                "density": [0.5, 1.0],
                                "speed": [1.2, 1.1],
                            },
                            "ctl": {"density": [0.4, 0.9], "speed": [1.3, 1.2]},
                        },
                        unit="P/m^2, m/s",
                    )
                ],
                "notebook_status": "ok",
                "error": None,
            }
        },
    }
    out = vv_report.render_row("imo-1", results, EXPECTED)
    assert "<table" in out and "vv-values" in out
    text = _text(out)
    assert "density [P/m^2]" in text
    assert "speed [m/s]" in text
    assert "main 1 0.5 1.2" in text
    assert "ctl 2 0.9 1.2" in text


# ------------------------------------------------------------------ numbers


def test_format_number_keeps_bound_comparison():
    assert vv_report.format_number(30.3) == "30.3"
    assert vv_report.format_number(25.333333333) == "25.33"
    # 4 digits would print 1.000, equal to the bound; more digits keep it apart
    assert vv_report.format_number(1.00004, (1.0,)) == "1.00004"
    assert vv_report.format_number(7) == "7"


# ------------------------------------------------------------------ summary


def test_summary_counts_outcomes_per_standard():
    counts = vv_report.summary_counts(COVERAGE, RESULTS, EXPECTED)
    assert counts["imo"]["total"] == 3
    assert counts["imo"]["counts"]["Pass"] == 1
    assert counts["imo"]["counts"]["Fail"] == 1
    assert counts["imo"]["counts"]["Scripted"] == 1
    assert counts["imo"]["counts"]["Not run"] == 0
    assert counts["imo"]["mismatches"] == 2
    assert counts["nist"]["counts"]["Pass"] == 1
    assert counts["nist"]["counts"]["Not supported"] == 1
    assert counts["nist"]["mismatches"] == 1
    assert counts["nist"]["blocking"] == 1
    assert list(counts["imo"]["counts"]) == [
        "Pass",
        "Fail",
        "Scripted",
        "Pending",
        "Not supported",
        "Error",
        "Not run",
    ]


def test_summary_counts_without_results_are_not_run():
    counts = vv_report.summary_counts(COVERAGE, None, EXPECTED)
    assert counts["imo"]["counts"]["Not run"] == 3
    assert counts["imo"]["counts"]["Pass"] == 0
    assert counts["imo"]["mismatches"] is None


def test_render_summary_has_one_card_per_standard():
    out = vv_report.render_summary(
        COVERAGE, RESULTS, EXPECTED, href=lambda std: f"{std}/index.html"
    )
    assert out.count('class="vv-card"') == 2
    assert 'href="imo/index.html"' in out
    text = _text(out)
    assert "IMO MSC.1/Circ.1533 3 rows" in text
    assert "Pass 1" in text
    assert "Mismatches with expected: 2" in text
    fast = _text(
        vv_report.render_summary(
            COVERAGE, None, EXPECTED, href=lambda std: f"{std}/index.html"
        )
    )
    assert "Not run 3" in fast
    assert "Mismatches" not in fast


# ------------------------------------------------------------------ standard


def test_standard_table_lists_rows_in_coverage_order():
    out = vv_report.render_standard_table(
        COVERAGE, "imo", RESULTS, EXPECTED, href=_href
    )
    text = _text(out)
    assert text.index("IMO 1") < text.index("IMO 2") < text.index("IMO 3")
    assert 'href="../imo/imo-2.html"' in out
    assert "nist" not in out


def test_standard_table_subset_keeps_coverage_order():
    out = vv_report.render_standard_table(
        COVERAGE,
        "imo",
        RESULTS,
        EXPECTED,
        href=_href,
        slugs=["imo-3", "imo-1"],
        titles={"imo-1": "Walking in a corridor"},
    )
    text = _text(out)
    assert "IMO 2" not in text
    assert text.index("IMO 1") < text.index("IMO 3")
    assert "Walking in a corridor" in text
    assert "Stairs down" in text  # coverage name when no title is given


def test_standard_table_shows_outcome_expected_and_mismatch():
    out = vv_report.render_standard_table(
        COVERAGE, "imo", RESULTS, EXPECTED, href=_href
    )
    rows = re.findall(r"<tr>.*?</tr>", out, re.S)
    assert "Pass" in _text(rows[1]) and "vv-mismatch" not in rows[1]
    assert "Fail" in _text(rows[2]) and "vv-mismatch" in rows[2]
    fast = vv_report.render_standard_table(
        COVERAGE, "imo", None, EXPECTED, href=_href
    )
    assert fast.count("Not run") == 3
    assert "vv-mismatch" not in fast


def test_standard_table_unknown_slug_raises():
    with pytest.raises(KeyError):
        vv_report.render_standard_table(
            COVERAGE, "imo", None, EXPECTED, href=_href, slugs=["nist-2-8"]
        )


def test_row_standard_lookup():
    assert vv_report.row_info(COVERAGE, "nist-2-5")["id"] == "Verif.2.5"
    assert vv_report.row_info(COVERAGE, "nist-2-5")["standard"] == "nist"
    with pytest.raises(KeyError):
        vv_report.row_info(COVERAGE, "nope")


# ------------------------------------------------------------------ other


def test_provenance():
    text = _text(vv_report.render_provenance(RESULTS))
    assert "jupedsim 2.0.0" in text
    assert "0123456789ab" in text
    assert "2026-12-02 15:53 UTC" in text
    fast = _text(vv_report.render_provenance(None))
    assert "No V+V run" in fast


def test_legend_lists_every_display_state():
    text = _text(vv_report.render_legend())
    for state in [*vv_report.OUTCOMES, vv_report.NOT_RUN]:
        assert state in text


def test_notebook_figures_from_tagged_cells():
    png = b"\x89PNG\r\n\x1a\nfake"
    data = base64.b64encode(png).decode()
    nb = {
        "cells": [
            {
                "cell_type": "code",
                "metadata": {"tags": ["vv-scenario"]},
                "outputs": [{"data": {"image/png": data}}],
            },
            {
                "cell_type": "code",
                "metadata": {},
                "outputs": [{"data": {"image/png": data}}],
            },
            {
                "cell_type": "code",
                "metadata": {"tags": ["vv-result"]},
                "outputs": [
                    {"data": {"text/plain": "x"}},
                    {"data": {"image/png": data + "\n"}},
                    {"data": {"image/png": [data[:8], data[8:]]}},
                ],
            },
        ]
    }
    figures = vv_report.notebook_figures(nb)
    assert figures == {"vv-scenario": [png], "vv-result": [png, png]}


def test_load_results(tmp_path):
    assert vv_report.load_results(None) is None
    assert vv_report.load_results("") is None
    with pytest.raises(FileNotFoundError):
        vv_report.load_results(tmp_path)
    (tmp_path / "results.json").write_text('{"provenance": {}, "rows": {}}')
    assert vv_report.load_results(tmp_path) == {"provenance": {}, "rows": {}}


def test_package_coverage_and_expected():
    coverage = vv_report.load_coverage()
    slugs = [t["slug"] for s in coverage["standards"] for t in s["tests"]]
    assert len(slugs) == 70
    expected = vv_report.load_expected()
    assert list(expected) == slugs
    assert set(expected.values()) <= set(vv_report.OUTCOMES)
