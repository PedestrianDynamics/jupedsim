# SPDX-License-Identifier: LGPL-3.0-or-later
"""Smoke test: a few fast V+V notebooks through the runner and the comparison.

The rows are cheap (a few seconds each) and their outcome in the full run
equals the expected outcome, so the comparison reports no mismatch.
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


@pytest.fixture(scope="module")
def smoke_run(tmp_path_factory):
    out = tmp_path_factory.mktemp("vv-smoke")
    code = _runner.run(notebooks=SMOKE_ROWS, out=out, jobs=3, timeout=TIMEOUT_S)
    return code, out


def test_smoke_matches_expected(smoke_run, monkeypatch, capsys):
    code, out = smoke_run
    expected = vv.expected_outcomes()

    assert code == 0
    rows = json.loads((out / "results.json").read_text())["rows"]
    assert set(rows) == set(SMOKE_ROWS)
    for slug in SMOKE_ROWS:
        assert rows[slug]["outcome"] == expected[slug].value == "Pass"
        assert rows[slug]["records"]
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert _runner.compare(out) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == "compared 3 rows: 3 match, 0 mismatches"


def test_smoke_detects_mismatch(smoke_run, monkeypatch, capsys):
    _, out = smoke_run
    original = vv.expected_outcomes

    def fail_first():
        outcomes = original()
        outcomes[SMOKE_ROWS[0]] = vv.Outcome.FAIL
        return outcomes

    monkeypatch.setattr(vv, "expected_outcomes", fail_first)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)

    # The comparison reports the mismatch and does not fail.
    assert _runner.compare(out) == 0
    stdout = capsys.readouterr().out
    assert f"MISMATCH {SMOKE_ROWS[0]}: expected Fail, actual Pass" in stdout
    assert stdout.splitlines()[-1] == "compared 3 rows: 2 match, 1 mismatch"
