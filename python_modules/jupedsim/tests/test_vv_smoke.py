# SPDX-License-Identifier: LGPL-3.0-or-later
"""Smoke test: a few fast V+V notebooks through the runner, with comparison.

The rows are cheap (a few seconds each) and their outcome in the full run
equals the expected outcome, so the run without the skip flag returns 0.
"""

import json

import pytest

pytest.importorskip("nbclient")
pytest.importorskip("nbformat")
pytest.importorskip("ipykernel")
pytest.importorskip("pandas")
pytest.importorskip("pedpy")

from jupedsim import validation_verification as vv  # noqa: E402
from jupedsim.validation_verification import _runner  # noqa: E402

# Expected outcome Pass; each notebook runs in < 5 s in the full run.
SMOKE_ROWS = ["imo-1", "rimea-1", "nist-2-1"]
# Per-notebook budget: a hung kernel fails the test instead of blocking CI.
TIMEOUT_S = 300


def test_smoke_matches_expected(tmp_path):
    expected = vv.expected_outcomes()

    code = _runner.run(
        notebooks=SMOKE_ROWS, out=tmp_path, jobs=3, timeout=TIMEOUT_S
    )

    assert code == 0
    rows = json.loads((tmp_path / "results.json").read_text())["rows"]
    assert set(rows) == set(SMOKE_ROWS)
    for slug in SMOKE_ROWS:
        assert rows[slug]["outcome"] == expected[slug].value == "Pass"
        assert rows[slug]["expected"] == expected[slug].value
        assert rows[slug]["records"]


def test_smoke_detects_mismatch(tmp_path, monkeypatch, capsys):
    original = vv.expected_outcomes

    def fail_first():
        outcomes = original()
        outcomes[SMOKE_ROWS[0]] = vv.Outcome.FAIL
        return outcomes

    monkeypatch.setattr(vv, "expected_outcomes", fail_first)

    code = _runner.run(
        notebooks=SMOKE_ROWS, out=tmp_path, jobs=3, timeout=TIMEOUT_S
    )

    assert code == 1
    assert (
        f"MISMATCH {SMOKE_ROWS[0]}: expected Fail, actual Pass"
        in capsys.readouterr().out
    )
