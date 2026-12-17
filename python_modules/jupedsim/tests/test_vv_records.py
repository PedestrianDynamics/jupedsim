# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for the V+V recording API and the outcome derivation."""

import json

import pytest
from jupedsim import validation_verification as vv
from jupedsim.validation_verification import Outcome, _records
from jupedsim.validation_verification._records import derive_outcome


@pytest.fixture(autouse=True)
def _fresh_records(monkeypatch):
    monkeypatch.delenv("JUPEDSIM_VV_RESULTS", raising=False)
    monkeypatch.setattr(_records, "_RECORDS", [])


def _check(passed, **fields):
    return {"row": "imo-1", "kind": "check", "passed": passed, **fields}


def test_error_status_is_error():
    assert derive_outcome([_check(True)], "error") is Outcome.ERROR


def test_error_status_beats_not_supported():
    records = [{"row": "imo-1", "kind": "not_supported", "reason": "r"}]
    assert derive_outcome(records, "error") is Outcome.ERROR


def test_no_records_is_error():
    assert derive_outcome([], "ok") is Outcome.ERROR


def test_not_supported_beats_failed_check():
    records = [
        _check(False),
        {"row": "imo-1", "kind": "pending", "reason": "p"},
        {"row": "imo-1", "kind": "not_supported", "reason": "r"},
    ]
    assert derive_outcome(records, "acceptance_failed") is Outcome.NOT_SUPPORTED


def test_pending_beats_failed_check():
    records = [
        _check(False),
        {"row": "imo-1", "kind": "pending", "reason": "p"},
    ]
    assert derive_outcome(records, "acceptance_failed") is Outcome.PENDING


def test_fail_beats_scripted():
    records = [_check(True, scripted="exit times"), _check(False)]
    assert derive_outcome(records, "acceptance_failed") is Outcome.FAIL


def test_scripted_when_all_pass_and_one_scripted():
    records = [_check(True), _check(True, scripted="exit times")]
    assert derive_outcome(records, "ok") is Outcome.SCRIPTED


def test_pass():
    assert derive_outcome([_check(True), _check(True)], "ok") is Outcome.PASS


def test_acceptance_failed_without_failed_check_is_fail():
    # A bare assert failed although every recorded check passed.
    assert derive_outcome([_check(True)], "acceptance_failed") is Outcome.FAIL


def test_unknown_status_raises():
    with pytest.raises(ValueError, match="notebook status"):
        derive_outcome([_check(True)], "crashed")


def test_unknown_kind_raises():
    with pytest.raises(ValueError, match="kind"):
        derive_outcome([{"row": "imo-1", "kind": "maybe"}], "ok")


def test_check_failure_message_with_bounds():
    with pytest.raises(AssertionError) as info:
        vv.check(
            "imo-1",
            passed=False,
            quantity="evacuation time",
            measured=12.5,
            lower=1.0,
            upper=10.0,
        )
    assert str(info.value) == (
        "imo-1: evacuation time = 12.5 not within [1.0, 10.0]"
    )


def test_check_failure_message_one_bound():
    with pytest.raises(AssertionError) as info:
        vv.check("imo-1", passed=False, quantity="t", measured=3, upper=2)
    assert str(info.value) == "imo-1: t = 3 not within [None, 2]"


def test_check_failure_message_without_bounds():
    with pytest.raises(AssertionError) as info:
        vv.check("imo-1", passed=False, quantity="order", measured=[1.0, 2.0])
    assert str(info.value) == "imo-1: order = [1.0, 2.0]"


def test_check_writes_json_line(monkeypatch, tmp_path):
    path = tmp_path / "records.jsonl"
    monkeypatch.setenv("JUPEDSIM_VV_RESULTS", str(path))
    vv.check(
        "imo-1",
        passed=True,
        quantity="evacuation time",
        measured=9.5,
        lower=8.0,
        upper=12.0,
        unit="s",
        n=1,
        seed=[1, 2],
        model="CollisionFreeSpeedModel",
        scenario_file="imo-1",
        rule="d/v +/- 20%",
    )
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0]) == {
        "row": "imo-1",
        "kind": "check",
        "passed": True,
        "quantity": "evacuation time",
        "measured": 9.5,
        "lower": 8.0,
        "upper": 12.0,
        "unit": "s",
        "n": 1,
        "seed": [1, 2],
        "model": "CollisionFreeSpeedModelTordeux2016",
        "scenario_file": "imo-1",
        "rule": "d/v +/- 20%",
    }


def test_check_rejects_unknown_model_name():
    with pytest.raises(KeyError, match="CollisionFreeSpeedModelTordeux2016"):
        vv.check(
            "imo-1",
            passed=True,
            quantity="q",
            measured=1.0,
            model="CollisionFreeSpeedModelTordeux2016",
        )
    assert _records._RECORDS == []


def test_failed_check_is_written_before_raising(monkeypatch, tmp_path):
    path = tmp_path / "records.jsonl"
    monkeypatch.setenv("JUPEDSIM_VV_RESULTS", str(path))
    with pytest.raises(AssertionError):
        vv.check("imo-2", passed=False, quantity="q", measured=None)
    vv.pending("imo-3", "needs a model")
    vv.not_supported("imo-4", "no stairs")
    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert records == [
        {"row": "imo-2", "kind": "check", "passed": False, "quantity": "q"},
        {"row": "imo-3", "kind": "pending", "reason": "needs a model"},
        {"row": "imo-4", "kind": "not_supported", "reason": "no stairs"},
    ]


def test_check_without_env_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    vv.check("imo-1", passed=True, quantity="q", measured=1.0)
    assert list(tmp_path.iterdir()) == []


def test_numpy_values_are_recorded_as_plain_json(monkeypatch, tmp_path):
    np = pytest.importorskip("numpy")
    path = tmp_path / "records.jsonl"
    monkeypatch.setenv("JUPEDSIM_VV_RESULTS", str(path))
    vv.check(
        "imo-1",
        passed=np.bool_(True),
        quantity="q",
        measured=np.array([1.5, 2.5]),
        lower=np.float32(1.0),
        n=np.int64(3),
    )
    record = json.loads(path.read_text())
    assert record["passed"] is True
    assert record["measured"] == [1.5, 2.5]
    assert record["lower"] == 1.0
    assert record["n"] == 3


@pytest.mark.parametrize(
    "call",
    [
        lambda: vv.check("no-such-row", passed=True, quantity="q", measured=1),
        lambda: vv.pending("no-such-row", "r"),
        lambda: vv.not_supported("no-such-row", "r"),
        lambda: vv.outcome("no-such-row"),
    ],
)
def test_unknown_slug_raises_key_error(call):
    with pytest.raises(KeyError, match="no-such-row"):
        call()
    assert _records._RECORDS == []


def test_outcome_reflects_in_memory_records():
    assert vv.outcome("imo-1") is Outcome.ERROR
    vv.check("imo-1", passed=True, quantity="q", measured=1.0)
    assert vv.outcome("imo-1") is Outcome.PASS
    vv.check("imo-1", passed=True, quantity="q", measured=1.0, scripted="s")
    assert vv.outcome("imo-1") is Outcome.SCRIPTED
    with pytest.raises(AssertionError):
        vv.check("imo-1", passed=False, quantity="q", measured=1.0)
    assert vv.outcome("imo-1") is Outcome.FAIL
    vv.pending("imo-1", "later")
    assert vv.outcome("imo-1") is Outcome.PENDING
    vv.not_supported("imo-1", "never")
    assert vv.outcome("imo-1") is Outcome.NOT_SUPPORTED
    assert vv.outcome("imo-2") is Outcome.ERROR


def test_public_api():
    assert set(vv.__all__) == {
        "Outcome",
        "check",
        "expected_outcomes",
        "not_supported",
        "outcome",
        "pending",
    }
