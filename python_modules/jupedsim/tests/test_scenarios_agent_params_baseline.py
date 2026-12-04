# SPDX-License-Identifier: LGPL-3.0-or-later
"""Resolved agent parameters must match the 0.7.4 baseline.

The fixture records what create_agent_parameters produced on 0.7.4 for
scenarios saved by the app (the frontend's default simulationParams) and
for no global params at all. Regenerate with
scripts/record_agent_params_baseline.py only for an intended change.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from jupedsim.internal.scenarios.simulation_init import (
    create_agent_state,
    resolve_state_fields,
)

FIXTURE = (
    Path(__file__).parent
    / "data"
    / "scenarios"
    / "agent_params_baseline_0_7_4.json"
)
AREA_PARAMS = {"radius": 0.25, "v0": 1.3}

# Frontend default simulationParams (SimulationContext.js), verbatim.
APP_DEFAULTS = {
    "max_simulation_time": 300.0,
    "dt": None,
    "model_type": "WarpDriverModel",
    "strength_neighbor_repulsion": 2.6,
    "range_neighbor_repulsion": 0.1,
    "time_gap": 1.0,
    "gcfm_strength_neighbor_repulsion": 0.3,
    "gcfm_strength_geometry_repulsion": 0.2,
    "gcfm_max_neighbor_interaction_distance": 2.0,
    "gcfm_max_geometry_interaction_distance": 2.0,
    "gcfm_max_neighbor_repulsion_force": 9.0,
    "gcfm_max_geometry_repulsion_force": 3.0,
    "mass": 80.0,
    "tau": 0.5,
    "a_v": 1.0,
    "a_min": 0.2,
    "b_min": 0.2,
    "b_max": 0.4,
    "relaxation_time": 0.5,
    "agent_strength": 2000,
    "agent_range": 0.08,
    "sfm_obstacle_scale": 2000,
    "sfm_body_force": 120000,
    "sfm_friction": 240000,
    "T": 1.0,
    "s0": 0.5,
}

_MODELS = [
    "CollisionFreeSpeedModel",
    "CollisionFreeSpeedModelV2",
    "CollisionFreeSpeedModelV3",
    "WarpDriverModel",
    "GeneralizedCentrifugalForceModel",
    "SocialForceModel",
    "AnticipationVelocityModel",
]

BASELINE_CASES: list[tuple[str, str, dict | None]] = [
    (f"{model}-{label}", model, params)
    for model in _MODELS
    for label, params in (("none", None), ("app_defaults", APP_DEFAULTS))
] + [
    (
        "AnticipationVelocityModel-app_avm_edited",
        "AnticipationVelocityModel",
        {**APP_DEFAULTS, "T": 2.0, "s0": 0.7},
    )
]

# Fields the 0.7.4 baseline recorded at the 1.4 dataclass defaults; the
# runner leaves them unset, so the current <Model>State's defaults apply.
# Where the state exposes them they are compared below; desired_direction,
# orientation and velocity are constructor-only there.
_STATE_DEFAULTS = {
    "GeneralizedCentrifugalForceModel": {
        "speed",
        "desired_direction",
        "orientation",
    },
    "SocialForceModel": {"velocity", "orientation"},
    "WarpDriverModel": {"orientation"},
}
# Fields that did not exist in 1.4; V2's anisotropy is fixed at 0
# (isotropic neighbor repulsion, as in 1.4).
_NEW = {"CollisionFreeSpeedModelV2": {"neighbor_repulsion_anisotropy": 0.0}}


@pytest.mark.parametrize(
    ("case_id", "model_type", "global_params"),
    BASELINE_CASES,
    ids=[c[0] for c in BASELINE_CASES],
)
def test_resolved_agent_params_match_0_7_4_baseline(
    case_id, model_type, global_params
):
    expected = json.loads(FIXTURE.read_text())[case_id]
    namespace = SimpleNamespace(**global_params) if global_params else None
    resolved = resolve_state_fields(model_type, dict(AREA_PARAMS), namespace)
    unset = _STATE_DEFAULTS.get(model_type, set())
    new = _NEW.get(model_type, {})

    assert set(resolved) == set(expected) - unset | set(new)
    state = create_agent_state(model_type, dict(AREA_PARAMS), namespace)
    for field, value in expected.items():
        if field not in unset:
            assert resolved[field] == pytest.approx(value), field
        readable = isinstance(getattr(type(state), field, None), property)
        if field not in unset or readable:
            assert getattr(state, field) == pytest.approx(value), field
    for field, value in new.items():
        assert getattr(state, field) == pytest.approx(value), field
