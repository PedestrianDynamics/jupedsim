# SPDX-License-Identifier: LGPL-3.0-or-later
"""Every packaged V+V scenario file runs on the current jupedsim API."""

import importlib.resources
import importlib.util
import pathlib

import jupedsim as jps
import pytest
from jupedsim.internal.scenarios import load_scenario, run_scenario
from jupedsim.internal.scenarios.runner import MODEL_CLASSES

_SCENARIOS = pathlib.Path(
    str(
        importlib.resources.files("jupedsim.validation_verification")
        / "scenarios"
    )
)
_FILES = sorted(_SCENARIOS.glob("*/*.json"))

# The premovement sampler (``utils.premovement_distributions`` in the
# source) is vendored by Task 6; until then these three files cannot run
# (the runner reports the missing module as a placement failure). The
# test checks for exactly that failure and then xfails; once either module
# below exists the files run like all others.
_NEEDS_PREMOVEMENT = {
    "iso-01-premovement",
    "nist-1-1-premovement",
    "rimea-05-premovement",
}


# Files whose agents do not all leave, by design and as in 1.4 at seed 42:
# their V+V checks measure something else. They run to a shortened horizon
# (their own is 180-400 s; minutes of wall time each) and must still be
# running then, with no agent lost.
_NO_EVACUATION_HORIZON = 30.0
_NO_EVACUATION = {
    # Closed loop through three checkpoints; the exit is on no journey.
    "rimea-16-low-density",
    # Counterflow levels the ISO 6 / NIST 2.8 tests document as blocked
    # ("blocking documented"; 1.4 observed 50 and 100 blocked).
    "iso-06-counterflow-50",
    "iso-06-counterflow-100",
    "nist-2-8-counterflow-50",
    "nist-2-8-counterflow-100",
}


def _premovement_available():
    for name in (
        "jupedsim.internal.validation_verification.premovement",
        "utils.premovement_distributions",
    ):
        try:
            if importlib.util.find_spec(name) is not None:
                return True
        except ModuleNotFoundError:
            continue
    return False


def _add_exit_if_missing(scenario):
    """Give exit-less files (the demographics rows) an exit strip.

    Their V+V tests inspect the assigned speeds and add an exit themselves
    because the runner needs one; this adds a 0.3 m strip along the
    right edge of the walkable area, as ``Iso-05-demographics`` does.
    """
    if scenario.raw.get("exits"):
        return
    _minx, miny, maxx, maxy = scenario.walkable_polygon.bounds
    scenario.add_exit(
        [(maxx, miny), (maxx, maxy), (maxx - 0.3, maxy), (maxx - 0.3, miny)]
    )


# The whole parametrisation takes about half an hour (core iterate time).
@pytest.mark.slow
@pytest.mark.parametrize("path", [pytest.param(p, id=p.stem) for p in _FILES])
def test_scenario_file_runs(path):
    scenario = load_scenario(path)
    _add_exit_if_missing(scenario)
    if path.stem in _NEEDS_PREMOVEMENT and not _premovement_available():
        with pytest.raises(Exception, match="No module named 'utils'"):
            run_scenario(scenario, seed=42)
        pytest.xfail("premovement helpers are vendored in Task 6")
    if path.stem in _NO_EVACUATION:
        scenario.max_simulation_time = _NO_EVACUATION_HORIZON
    result = run_scenario(scenario, seed=42)
    try:
        assert pathlib.Path(result.trajectory_file).exists()
        if path.stem in _NO_EVACUATION:
            assert result.metrics["status"] == "timeout"
            assert result.agents_remaining > 0
            assert result.total_agents > 0
        else:
            assert result.success, result.metrics["message"]
    finally:
        result.cleanup()


def test_model_classes():
    # Decision 4: configs carry 1.4 model names; each maps to the class
    # that implements the 1.4 model, not to the class with that name now.
    assert (
        MODEL_CLASSES["CollisionFreeSpeedModel"]
        is jps.CollisionFreeSpeedModelTordeux2016
    )
    assert MODEL_CLASSES["CollisionFreeSpeedModelV2"] is (
        jps.CollisionFreeSpeedModel
    )
    assert MODEL_CLASSES["CollisionFreeSpeedModelV3"] is (
        jps.MotivationCollisionFreeSpeedModel
    )
    assert MODEL_CLASSES == {
        "CollisionFreeSpeedModel": jps.CollisionFreeSpeedModelTordeux2016,
        "CollisionFreeSpeedModelV2": jps.CollisionFreeSpeedModel,
        "CollisionFreeSpeedModelV3": jps.MotivationCollisionFreeSpeedModel,
        "GeneralizedCentrifugalForceModel": (
            jps.GeneralizedCentrifugalForceModel
        ),
        "SocialForceModel": jps.SocialForceModel,
        "AnticipationVelocityModel": jps.AnticipationVelocityModel,
        "WarpDriverModel": jps.WarpDriverModel,
    }
