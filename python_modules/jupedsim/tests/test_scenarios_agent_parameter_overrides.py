# SPDX-License-Identifier: LGPL-3.0-or-later
"""Per-area agent parameter overrides resolve in create_agent_state."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from jupedsim.internal.scenarios.agent_parameters import (
    FIELD_BOUNDS,
    OVERRIDES_KEY,
    PER_AGENT_FIELDS,
    active_overrides,
    settings_key_fields,
)
from jupedsim.internal.scenarios.simulation_init import (
    create_agent_state,
)
from jupedsim.internal.scenarios.simulation_init import (
    state_class as state_class_of,
)

EXCLUDED = {
    "radius",
    "desired_speed",
    "orientation",
    "velocity",
    "speed",
    "desired_direction",
}

# Fields of the current <Model>State that the 1.4 agent parameters did not
# have: no config can set them, so they are not per-agent fields of the
# table. CollisionFreeSpeedModelV2 sets neighbor_repulsion_anisotropy to 0
# (isotropic, as in 1.4); the others keep the state's defaults or are
# runtime state of the model.
NEW_STATE_FIELDS = {
    "CollisionFreeSpeedModelV2": {"neighbor_repulsion_anisotropy"},
    "CollisionFreeSpeedModelV3": {"heading_angle"},
    "GeneralizedCentrifugalForceModel": {"orientation_delay"},
    "WarpDriverModel": {
        "stuck_time",
        "displacement_x",
        "displacement_y",
        "detour_time",
        "detour_side",
    },
}

MODELS_WITH_FIELDS = [
    "CollisionFreeSpeedModel",
    "CollisionFreeSpeedModelV2",
    "CollisionFreeSpeedModelV3",
    "AnticipationVelocityModel",
    "GeneralizedCentrifugalForceModel",
    "SocialForceModel",
]

ALL_MODELS = MODELS_WITH_FIELDS + ["WarpDriverModel"]


def _first_field(model):
    field, (keys, fallback) = next(iter(PER_AGENT_FIELDS[model].items()))
    return field, keys, fallback


def _in_bounds_value(model, field, avoid):
    """A value inside the field's bounds that differs from ``avoid``."""
    bound = FIELD_BOUNDS[model][field]
    candidates = [0.35, 0.45, 0.55, 0.15, 3.0]
    for value in candidates:
        if value == avoid:
            continue
        if bound.lo is not None and (
            value < bound.lo or (bound.lo_open and value == bound.lo)
        ):
            continue
        if bound.hi is not None and (
            value > bound.hi or (bound.hi_open and value == bound.hi)
        ):
            continue
        return value
    raise AssertionError(f"no in-bounds candidate for {model}.{field}")


def _params(overrides=None):
    params = {"radius": 0.2, "v0": 1.2}
    if overrides is not None:
        params[OVERRIDES_KEY] = overrides
    return params


@pytest.mark.parametrize("model", MODELS_WITH_FIELDS)
def test_override_used(model):
    field, keys, fallback = _first_field(model)
    value = _in_bounds_value(model, field, fallback)
    global_params = SimpleNamespace(**{keys[0]: fallback})
    agent = create_agent_state(
        model, _params({model: {field: value}}), global_params
    )
    assert getattr(agent, field) == value


@pytest.mark.parametrize("model", MODELS_WITH_FIELDS)
def test_absent_uses_setting(model):
    field, keys, fallback = _first_field(model)
    setting = _in_bounds_value(model, field, fallback)
    global_params = SimpleNamespace(**{keys[0]: setting})
    agent = create_agent_state(model, _params(), global_params)
    assert getattr(agent, field) == setting


def test_other_model_override_ignored():
    global_params = SimpleNamespace(time_gap=1.4)
    params = _params({"AnticipationVelocityModel": {"time_gap": 3.0}})
    agent = create_agent_state(
        "CollisionFreeSpeedModelV2", params, global_params
    )
    assert agent.time_gap == 1.4


def test_avm_override_beats_both_spellings():
    global_params = SimpleNamespace(T=1.0, anticipation_time=2.0)
    params = _params({"AnticipationVelocityModel": {"anticipation_time": 3.0}})
    agent = create_agent_state(
        "AnticipationVelocityModel", params, global_params
    )
    assert agent.anticipation_time == 3.0


def test_v2_geometry_repulsion_settings_read():
    global_params = SimpleNamespace(
        v2_strength_geometry_repulsion=4.0, v2_range_geometry_repulsion=0.05
    )
    agent = create_agent_state(
        "CollisionFreeSpeedModelV2", _params(), global_params
    )
    assert agent.strength_geometry_repulsion == 4.0
    assert agent.range_geometry_repulsion == 0.05


def test_v2_geometry_repulsion_missing_keeps_1_4_default():
    # The current CollisionFreeSpeedModelState has calibrated defaults of
    # its own (5.95 / 0.021); a 1.4 V2 config keeps the 1.4 V2 defaults.
    agent = create_agent_state(
        "CollisionFreeSpeedModelV2", _params(), SimpleNamespace()
    )
    assert agent.strength_geometry_repulsion == pytest.approx(5.0)
    assert agent.range_geometry_repulsion == pytest.approx(0.02)
    assert agent.neighbor_repulsion_anisotropy == 0.0


def _state_fields(state_class):
    return {
        name
        for name in dir(state_class)
        if isinstance(getattr(state_class, name), property)
    }


@pytest.mark.parametrize("model", ALL_MODELS)
def test_table_matches_state_fields(model):
    # Decision 4: the state of the class the 1.4 name maps to.
    state_class = type(create_agent_state(model, _params(), None))
    assert state_class is state_class_of(model)
    expected = (
        _state_fields(state_class)
        - EXCLUDED
        - NEW_STATE_FIELDS.get(model, set())
    )
    assert set(PER_AGENT_FIELDS.get(model, {})) == expected
    assert set(FIELD_BOUNDS.get(model, {})) == expected


def test_active_overrides_absent_is_empty():
    assert active_overrides({}, "SocialForceModel") == {}
    assert active_overrides({OVERRIDES_KEY: {}}, "SocialForceModel") == {}
    assert active_overrides(
        {OVERRIDES_KEY: {"SocialForceModel": {"mass": 70.0}}},
        "SocialForceModel",
    ) == {"mass": 70.0}


def test_settings_key_fields():
    keys = settings_key_fields("AnticipationVelocityModel")
    assert keys["T"] == "anticipation_time"
    assert keys["anticipation_time"] == "anticipation_time"
    assert keys["s0"] == "reaction_time"
    assert keys["avm_time_gap"] == "time_gap"
    assert (
        settings_key_fields("SocialForceModel")["agent_strength"]
        == "agent_scale"
    )
    assert settings_key_fields("WarpDriverModel") == {}
