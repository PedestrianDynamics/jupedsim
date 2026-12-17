# SPDX-License-Identifier: LGPL-3.0-or-later
"""Recording of V+V results and the outcome derivation (internal helpers).

The public functions are re-exported by ``jupedsim.validation_verification``.
``derive_outcome`` is the single implementation of the outcome precedence;
``outcome()`` and the runner both use it.
"""

import functools
import json
import os

from jupedsim.internal.scenarios.simulation_init import MODEL_CLASSES
from jupedsim.validation_verification._outcome import Outcome, row_slugs

RESULTS_ENV = "JUPEDSIM_VV_RESULTS"
NOTEBOOK_STATUSES = ("ok", "acceptance_failed", "error")
KINDS = ("check", "pending", "not_supported")

# Records of this process, in recording order.
_RECORDS: list[dict] = []


@functools.cache
def _known_slugs() -> frozenset[str]:
    return frozenset(row_slugs())


def _require_row(row: str) -> None:
    if row not in _known_slugs():
        raise KeyError(f"unknown V+V row slug: {row!r}")


def _model_class_name(model: str | None) -> str | None:
    """Return the name of the jupedsim class a scenario model name runs."""
    if model is None:
        return None
    if model not in MODEL_CLASSES:
        raise KeyError(f"unknown scenario model name: {model!r}")
    return MODEL_CLASSES[model].__name__


def _plain(value):
    """Return value as plain JSON data (numpy scalars and arrays included)."""
    if value is None or isinstance(value, (bool, int, float, str)):
        if isinstance(value, float) and type(value) is not float:
            return float(value)
        if isinstance(value, int) and type(value) not in (int, bool):
            return int(value)
        return value
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if hasattr(value, "tolist"):  # numpy scalar or array
        return _plain(value.tolist())
    raise TypeError(
        f"cannot record a value of type {type(value).__name__}: {value!r}"
    )


def _record(record: dict) -> dict:
    record = {k: _plain(v) for k, v in record.items() if v is not None}
    line = json.dumps(record, allow_nan=True)
    _RECORDS.append(record)
    path = os.environ.get(RESULTS_ENV)
    if path:
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(line + "\n")
    return record


def check(
    row: str,
    *,
    passed: bool,
    quantity: str,
    measured: float | list[float] | dict[str, float] | None,
    lower: float | None = None,
    upper: float | None = None,
    unit: str | None = None,
    n: int | None = None,
    seed: int | list[int] | None = None,
    premovement_seed: int | None = None,
    model: str | None = None,
    scenario_file: str | list[str] | None = None,
    rule: str | None = None,
    scripted: str | None = None,
    note: str | None = None,
) -> None:
    """Record one acceptance check of a V+V row.

    The record is kept in memory and, when the environment variable
    ``JUPEDSIM_VV_RESULTS`` names a file, appended to it as one JSON line.
    A failed check raises after recording, so the rest of its cell is
    skipped; a later cell that needs a name defined after the check fails
    with another exception, which makes the row Error instead of Fail.

    Args:
        row: Slug of the V+V row, e.g. ``"imo-1"``.
        passed: Whether the acceptance criterion holds.
        quantity: Name of the checked quantity.
        measured: Measured value(s).
        lower: Lower bound of the criterion, if any.
        upper: Upper bound of the criterion, if any.
        unit: Unit of ``measured`` and the bounds.
        n: Number of runs or agents the value is based on.
        seed: Simulation seed(s).
        premovement_seed: Seed of the premovement time distribution.
        model: Model name as in the scenario files (1.4 names). The record
            holds the name of the current class that runs, e.g.
            ``CollisionFreeSpeedModelTordeux2016`` for
            ``CollisionFreeSpeedModel``.
        scenario_file: Scenario file name(s).
        rule: The acceptance rule in words.
        scripted: What is scripted instead of simulated; marks the row
            Scripted when all its checks pass.
        note: Free-text remark shown with the record.

    Raises:
        KeyError: ``row`` is not a V+V row slug, or ``model`` is not a
            scenario model name.
        AssertionError: ``passed`` is false (raised after recording).
    """
    _require_row(row)
    record = _record(
        {
            "row": row,
            "kind": "check",
            "passed": bool(passed),
            "quantity": quantity,
            "measured": measured,
            "lower": lower,
            "upper": upper,
            "unit": unit,
            "n": n,
            "seed": seed,
            "premovement_seed": premovement_seed,
            "model": _model_class_name(model),
            "scenario_file": scenario_file,
            "rule": rule,
            "scripted": scripted,
            "note": note,
        }
    )
    if not record["passed"]:
        message = f"{row}: {quantity} = {record.get('measured')!r}"
        if record.get("lower") is not None or record.get("upper") is not None:
            message += (
                f" not within [{record.get('lower')}, {record.get('upper')}]"
            )
        raise AssertionError(message)


def pending(row: str, reason: str) -> None:
    """Declare a V+V row Pending (its check cannot be decided yet).

    Args:
        row: Slug of the V+V row.
        reason: Why the row is pending.

    Raises:
        KeyError: ``row`` is not a V+V row slug.
    """
    _require_row(row)
    _record({"row": row, "kind": "pending", "reason": reason})


def not_supported(row: str, reason: str) -> None:
    """Declare a V+V row Not supported by JuPedSim.

    Args:
        row: Slug of the V+V row.
        reason: Why the row is not supported.

    Raises:
        KeyError: ``row`` is not a V+V row slug.
    """
    _require_row(row)
    _record({"row": row, "kind": "not_supported", "reason": reason})


def outcome(row: str) -> Outcome:
    """Return the outcome of a V+V row from this process's records.

    The notebook counts as status ``ok`` here; the runner additionally
    takes the notebook status into account (a failed bare ``assert`` makes
    the row Fail, any other exception Error), so its outcome can differ.

    Args:
        row: Slug of the V+V row.

    Returns:
        The outcome derived with the same rules the runner uses; ``ERROR``
        when nothing was recorded for the row.

    Raises:
        KeyError: ``row`` is not a V+V row slug.
    """
    _require_row(row)
    return derive_outcome([r for r in _RECORDS if r["row"] == row], "ok")


def derive_outcome(records: list[dict], notebook_status: str) -> Outcome:
    """Return the outcome of one row from its records.

    Precedence: Error (notebook status ``error`` or no record) > Not
    supported > Pending > Fail (a check not passed, or status
    ``acceptance_failed``: an assertion of the notebook failed) > Scripted
    (all checks passed, one with ``scripted``) > Pass.

    Args:
        records: The records of the row.
        notebook_status: ``ok``, ``acceptance_failed`` or ``error``.

    Returns:
        The derived outcome.

    Raises:
        ValueError: unknown notebook status or record kind.
    """
    if notebook_status not in NOTEBOOK_STATUSES:
        raise ValueError(f"unknown notebook status: {notebook_status!r}")
    kinds = {r.get("kind") for r in records}
    unknown = kinds - set(KINDS)
    if unknown:
        raise ValueError(f"unknown record kind(s): {sorted(map(str, unknown))}")
    if notebook_status == "error" or not records:
        return Outcome.ERROR
    if "not_supported" in kinds:
        return Outcome.NOT_SUPPORTED
    if "pending" in kinds:
        return Outcome.PENDING
    checks = [r for r in records if r["kind"] == "check"]
    if notebook_status == "acceptance_failed" or not all(
        r.get("passed") for r in checks
    ):
        return Outcome.FAIL
    if any(r.get("scripted") for r in checks):
        return Outcome.SCRIPTED
    return Outcome.PASS
