# SPDX-License-Identifier: LGPL-3.0-or-later
"""Every packaged V+V scenario file runs on the current jupedsim API."""

import importlib.resources
import pathlib

import jupedsim as jps
import pytest

pytest.importorskip("pedpy")

from jupedsim.internal.scenarios import load_scenario, run_scenario  # noqa: E402
from jupedsim.internal.scenarios.runner import MODEL_CLASSES  # noqa: E402

_SCENARIOS = pathlib.Path(
    str(
        importlib.resources.files("jupedsim.validation_verification")
        / "scenarios"
    )
)
_FILES = sorted(_SCENARIOS.glob("*/*.json"))

# The premovement sampler (``utils.premovement_distributions`` in the
# source) is vendored by Task 6; until then these three files cannot run.
# ``strict`` turns the xfail into a failure once the import resolves, so the
# marker cannot outlive the missing module.
_NEEDS_PREMOVEMENT = {
    "iso-01-premovement",
    "nist-1-1-premovement",
    "rimea-05-premovement",
}


def _param(path):
    marks = []
    if path.stem in _NEEDS_PREMOVEMENT:
        marks.append(
            pytest.mark.xfail(
                raises=ModuleNotFoundError,
                strict=True,
                reason="premovement helpers are vendored in Task 6",
            )
        )
    return pytest.param(path, id=path.stem, marks=marks)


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


def test_sixty_scenario_files():
    assert len(_FILES) == 60


@pytest.mark.parametrize("path", [_param(p) for p in _FILES])
def test_scenario_file_runs(path):
    scenario = load_scenario(path)
    _add_exit_if_missing(scenario)
    result = run_scenario(scenario, seed=42)
    try:
        assert result.success, result.metrics["message"]
        assert pathlib.Path(result.trajectory_file).exists()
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
