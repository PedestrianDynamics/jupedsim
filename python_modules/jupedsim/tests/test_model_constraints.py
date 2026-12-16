# SPDX-License-Identifier: LGPL-3.0-or-later
import dataclasses
import math

import jupedsim as jps
import numpy as np
import pytest


@pytest.fixture(
    params=[
        (jps.CollisionFreeSpeedModel, jps.CollisionFreeSpeedModelState),
        (
            jps.CollisionFreeSpeedModelTordeux2016,
            jps.CollisionFreeSpeedModelTordeux2016State,
        ),
    ],
    ids=["default", "tordeux2016"],
)
def square_room_100x100_cfsm(request):
    model_type, state_type = request.param
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(model=model_type(), geometry=surface.build())

    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )
    agent_position = (0, 0)

    return simulation, route, exit_, agent_position, room, state_type


@pytest.fixture
def square_room_100x100_gcfm():
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(
        model=jps.GeneralizedCentrifugalForceModel(), geometry=surface.build()
    )

    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )
    agent_position = (0, 0)

    return simulation, route, exit_, agent_position, room


@pytest.mark.parametrize(
    "radius",
    np.arange(0.01, 2, 0.5),
)
def test_collision_free_speed_models_can_set_radius(
    square_room_100x100_cfsm, radius
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=state_type(radius=radius),
    )


def test_collision_free_speed_models_can_not_set_radius_too_small(
    square_room_100x100_cfsm,
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    with pytest.raises(
        ValueError, match=r"Model constraint violation: radius -1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=state_type(radius=-1),
        )


def test_collision_free_speed_models_can_not_set_radius_zero(
    square_room_100x100_cfsm,
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: radius 0 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=state_type(radius=0),
        )


def test_collision_free_speed_models_can_not_set_radius_too_large(
    square_room_100x100_cfsm,
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: radius 2.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=state_type(radius=2.1),
        )


@pytest.mark.parametrize("desired_speed", np.arange(0.0, 10, 1))
def test_collision_free_speed_models_can_set_desired_speed(
    square_room_100x100_cfsm, desired_speed
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=state_type(desired_speed=desired_speed),
    )


def test_collision_free_speed_models_can_not_set_desired_speed_too_small(
    square_room_100x100_cfsm,
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: v0 -1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=state_type(desired_speed=-1),
        )


def test_collision_free_speed_models_can_not_set_desired_speed_too_large(
    square_room_100x100_cfsm,
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: v0 10.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=state_type(desired_speed=10.1),
        )


@pytest.mark.parametrize("time_gap", [*np.arange(0.1, 10, 1), 10])
def test_collision_free_speed_models_can_set_time_gap(
    square_room_100x100_cfsm, time_gap
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=state_type(time_gap=time_gap),
    )


def test_collision_free_speed_models_can_not_set_time_gap_too_small(
    square_room_100x100_cfsm,
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: timeGap -1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=state_type(time_gap=-1),
        )


def test_collision_free_speed_models_can_not_set_time_too_large(
    square_room_100x100_cfsm,
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: timeGap 10.1 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=state_type(time_gap=10.1),
        )


@pytest.mark.parametrize("radius", np.arange(0.1, 0.5, 0.1))
def test_collision_free_speed_models_can_not_add_agent_too_close_to_wall(
    square_room_100x100_cfsm,
    radius,
):
    simulation, route, exit_, agent_position, room, state_type = (
        square_room_100x100_cfsm
    )

    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: Agent (.+) too close to geometry boundaries, distance .*",
    ):
        simulation.add_agent(
            room.at(50 - (0.99 * radius), 0),
            route=route,
            state=state_type(radius=radius),
        )


def _add_collision_free_speed_model_agent(state):
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(), geometry=surface.build()
    )
    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )
    simulation.add_agent(room.at(0, 0), route=route, state=state)


@pytest.mark.parametrize("anisotropy", [0.0, 0.25, 0.5, 0.75, 1.0])
def test_collision_free_speed_model_can_set_neighbor_repulsion_anisotropy(
    anisotropy,
):
    _add_collision_free_speed_model_agent(
        jps.CollisionFreeSpeedModelState(
            neighbor_repulsion_anisotropy=anisotropy
        )
    )


@pytest.mark.parametrize("anisotropy", [-0.1, 1.1])
def test_collision_free_speed_model_can_not_set_neighbor_repulsion_anisotropy_out_of_range(
    anisotropy,
):
    with pytest.raises(
        jps.SimulationError,
        match=rf"Model constraint violation: neighborRepulsionAnisotropy {anisotropy} .*",
    ):
        _add_collision_free_speed_model_agent(
            jps.CollisionFreeSpeedModelState(
                neighbor_repulsion_anisotropy=anisotropy
            )
        )


def test_collision_free_speed_model_can_not_set_neighbor_repulsion_anisotropy_nan():
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: neighborRepulsionAnisotropy nan .*",
    ):
        _add_collision_free_speed_model_agent(
            jps.CollisionFreeSpeedModelState(
                neighbor_repulsion_anisotropy=float("nan")
            )
        )


_CFSM_REPULSION_PARAMETERS = {
    "strength_neighbor_repulsion": "strengthNeighborRepulsion",
    "range_neighbor_repulsion": "rangeNeighborRepulsion",
    "strength_geometry_repulsion": "strengthGeometryRepulsion",
    "range_geometry_repulsion": "rangeGeometryRepulsion",
}


@pytest.mark.parametrize("field", _CFSM_REPULSION_PARAMETERS)
@pytest.mark.parametrize("value", [0.01, 1.0, 100.0])
def test_collision_free_speed_model_can_set_repulsion_parameter(field, value):
    _add_collision_free_speed_model_agent(
        jps.CollisionFreeSpeedModelState(**{field: value})
    )


@pytest.mark.parametrize(
    "field", ["strength_neighbor_repulsion", "strength_geometry_repulsion"]
)
def test_collision_free_speed_model_can_set_repulsion_strength_zero(field):
    _add_collision_free_speed_model_agent(
        jps.CollisionFreeSpeedModelState(**{field: 0.0})
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("strength_neighbor_repulsion", -1.0),
        ("range_neighbor_repulsion", 0.0),
        ("range_neighbor_repulsion", -0.1),
        ("strength_geometry_repulsion", -1.0),
        ("range_geometry_repulsion", 0.0),
        ("range_geometry_repulsion", -0.1),
        *(
            (field, v)
            for field in _CFSM_REPULSION_PARAMETERS
            for v in (float("nan"), float("inf"))
        ),
    ],
)
def test_collision_free_speed_model_can_not_set_repulsion_parameter(
    field, value
):
    name = _CFSM_REPULSION_PARAMETERS[field]
    with pytest.raises(
        jps.SimulationError,
        match=rf"Model constraint violation: {name} {value:g} .*",
    ):
        _add_collision_free_speed_model_agent(
            jps.CollisionFreeSpeedModelState(**{field: value})
        )


@pytest.mark.parametrize("mass", [*np.arange(1, 100, 20), 100])
def test_generalized_centrifugal_force_model_can_set_mass(
    square_room_100x100_gcfm, mass
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.GeneralizedCentrifugalForceModelState(
            orientation=(1.0, 0.0), mass=mass
        ),
    )


def test_generalized_centrifugal_force_model_can_not_set_mass_too_small(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: mass 0 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), mass=0
            ),
        )


def test_generalized_centrifugal_force_model_can_not_set_mass_too_large(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: mass 100.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), mass=100.1
            ),
        )


@pytest.mark.parametrize("tau", [*np.arange(0.1, 10, 1), 10])
def test_generalized_centrifugal_force_model_can_set_tau(
    square_room_100x100_gcfm, tau
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.GeneralizedCentrifugalForceModelState(
            orientation=(1.0, 0.0), tau=tau
        ),
    )


def test_generalized_centrifugal_force_model_can_not_set_tau_too_small(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: tau 0 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), tau=0
            ),
        )


def test_generalized_centrifugal_force_model_can_not_set_tau_too_large(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: tau 10.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), tau=10.1
            ),
        )


@pytest.mark.parametrize("desired_speed", [*np.arange(0, 10, 1), 10])
def test_generalized_centrifugal_force_model_can_set_desired_speed(
    square_room_100x100_gcfm, desired_speed
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.GeneralizedCentrifugalForceModelState(
            orientation=(1.0, 0.0), desired_speed=desired_speed
        ),
    )


def test_generalized_centrifugal_force_model_can_not_set_desired_speed_too_small(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: v0 -0.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), desired_speed=-0.1
            ),
        )


def test_generalized_centrifugal_force_model_can_not_set_desired_speed_too_large(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: v0 10.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), desired_speed=10.1
            ),
        )


@pytest.mark.parametrize("a_v", [*np.arange(0.1, 10, 1), 10])
def test_generalized_centrifugal_force_model_can_set_a_v(
    square_room_100x100_gcfm, a_v
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.GeneralizedCentrifugalForceModelState(
            orientation=(1.0, 0.0), a_v=a_v
        ),
    )


def test_generalized_centrifugal_force_model_can_not_set_a_v_too_small(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: Av -0.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), a_v=-0.1
            ),
        )


def test_generalized_centrifugal_force_model_can_not_set_a_v_too_large(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: Av 10.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), a_v=10.1
            ),
        )


@pytest.mark.parametrize("a_min", [*np.arange(0.1, 1, 0.1), 1])
def test_generalized_centrifugal_force_model_can_set_a_min(
    square_room_100x100_gcfm, a_min
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.GeneralizedCentrifugalForceModelState(
            orientation=(1.0, 0.0), a_min=a_min
        ),
    )


def test_generalized_centrifugal_force_model_can_not_set_a_min_too_small(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: AMin 0.099 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), a_min=0.099
            ),
        )


def test_generalized_centrifugal_force_model_can_not_set_a_min_too_large(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: AMin 1.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), a_min=1.1
            ),
        )


@pytest.mark.parametrize("b_min", [*np.arange(0.1, 1, 0.1), 1])
def test_generalized_centrifugal_force_model_can_set_b_min(
    square_room_100x100_gcfm, b_min
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.GeneralizedCentrifugalForceModelState(
            orientation=(1.0, 0.0), b_min=b_min, b_max=b_min
        ),
    )


def test_generalized_centrifugal_force_model_can_not_set_b_min_too_small(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: BMin 0.099 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), b_min=0.099
            ),
        )


def test_generalized_centrifugal_force_model_can_not_set_b_min_too_large(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: BMin 1.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), b_min=1.1
            ),
        )


@pytest.mark.parametrize("b_max", [*np.arange(0.2, 2, 0.3), 2])
def test_generalized_centrifugal_force_model_can_set_b_max(
    square_room_100x100_gcfm, b_max
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.GeneralizedCentrifugalForceModelState(
            orientation=(1.0, 0.0), b_max=b_max
        ),
    )


def test_generalized_centrifugal_force_model_can_not_set_b_max_too_small(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: BMax 0.39 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), b_min=0.4, b_max=0.39
            ),
        )


def test_generalized_centrifugal_force_model_can_not_set_b_max_too_large(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: BMax 2.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), b_max=2.1
            ),
        )


def test_generalized_centrifugal_force_model_b_min_above_b_max_names_both(
    square_room_100x100_gcfm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    agent = simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.GeneralizedCentrifugalForceModelState(
            orientation=(1.0, 0.0), b_min=0.2, b_max=0.4
        ),
    )
    with pytest.raises(
        jps.InvalidValueError,
        match=r"BMax 0.4 must be at least BMin 0.5",
    ):
        agent.state.b_min = 0.5
    assert agent.state.b_min == 0.2

    agent.state.b_max = 0.8
    agent.state.b_min = 0.5
    assert (agent.state.b_min, agent.state.b_max) == (0.5, 0.8)


@pytest.mark.parametrize("b_max", np.arange(0.3, 0.7, 0.1))
def test_generalized_centrifugal_force_model_can_not_add_agent_too_close_to_wall(
    square_room_100x100_gcfm,
    b_max,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    a_min = 0.2
    margin = 0.5 * max(a_min, b_max)
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: Agent (.+) too close to geometry boundaries, distance < \d+\.?\d*",
    ):
        simulation.add_agent(
            room.at(-50 + 0.99 * margin, 10),
            route=route,
            state=jps.GeneralizedCentrifugalForceModelState(
                orientation=(1.0, 0.0), a_min=a_min, b_max=b_max
            ),
        )


@pytest.mark.parametrize("b_max", np.arange(0.3, 0.7, 0.1))
def test_generalized_centrifugal_force_model_can_add_agent_just_outside_the_margin(
    square_room_100x100_gcfm,
    b_max,
):
    """The margin is exclusive: a wall that far away is not too close.

    Together with the test above this pins the margin from both sides, with
    neither of them standing on it.
    """
    simulation, route, exit_, agent_position, room = square_room_100x100_gcfm
    a_min = 0.2
    margin = 0.5 * max(a_min, b_max)
    simulation.add_agent(
        room.at(-50 + 1.01 * margin, 10),
        route=route,
        state=jps.GeneralizedCentrifugalForceModelState(
            orientation=(1.0, 0.0), a_min=a_min, b_max=b_max
        ),
    )


@pytest.fixture
def square_room_100x100_sfm():
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(
        model=jps.SocialForceModel(), geometry=surface.build()
    )

    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )
    agent_position = (0, 0)

    return simulation, route, exit_, agent_position, room


@pytest.mark.parametrize(
    ("field", "name"), [("mass", "mass"), ("reaction_time", "reaction time")]
)
def test_social_force_model_can_not_set_zero(
    square_room_100x100_sfm, field, name
):
    simulation, route, exit_, agent_position, room = square_room_100x100_sfm
    with pytest.raises(
        jps.SimulationError,
        match=rf"Model constraint violation: {name} 0 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.SocialForceModelState(**{field: 0.0}),
        )


@pytest.mark.parametrize(
    ("model", "parameters"),
    [
        (
            jps.GeneralizedCentrifugalForceModel,
            {"strength_neighbor_repulsion": math.nan},
        ),
        (
            jps.GeneralizedCentrifugalForceModel,
            {"strength_wall_repulsion": -1.0},
        ),
        (
            jps.GeneralizedCentrifugalForceModel,
            {"max_neighbor_interaction_distance": 0.0},
        ),
        (
            jps.GeneralizedCentrifugalForceModel,
            {"max_geometry_interaction_distance": math.inf},
        ),
        (
            jps.GeneralizedCentrifugalForceModel,
            {"max_neighbor_interpolation_distance": -1.0},
        ),
        (
            jps.GeneralizedCentrifugalForceModel,
            {"max_geometry_interpolation_distance": math.nan},
        ),
        (
            jps.GeneralizedCentrifugalForceModel,
            {"max_neighbor_repulsion_force": -1.0},
        ),
        (
            jps.GeneralizedCentrifugalForceModel,
            {"max_geometry_repulsion_force": math.inf},
        ),
        (
            jps.CollisionFreeSpeedModelTordeux2016,
            {"strength_neighbor_repulsion": math.nan},
        ),
        (
            jps.CollisionFreeSpeedModelTordeux2016,
            {"range_neighbor_repulsion": 0.0},
        ),
        (
            jps.CollisionFreeSpeedModelTordeux2016,
            {"strength_geometry_repulsion": -1.0},
        ),
        (
            jps.CollisionFreeSpeedModelTordeux2016,
            {"range_geometry_repulsion": math.inf},
        ),
        (jps.WarpDriverModel, {"sigma": math.nan}),
        (jps.WarpDriverModel, {"time_horizon": 0.0}),
        (jps.WarpDriverModel, {"step_size": math.nan}),
        (jps.WarpDriverModel, {"num_samples": 0}),
        (jps.WarpDriverModel, {"time_uncertainty": -1.0}),
        (jps.WarpDriverModel, {"velocity_uncertainty_x": math.inf}),
        (jps.WarpDriverModel, {"velocity_uncertainty_y": -1.0}),
    ],
)
def test_models_reject_invalid_parameters_on_construction(model, parameters):
    with pytest.raises(jps.InvalidValueError):
        model(**parameters)


@pytest.mark.parametrize("value", [math.nan, math.inf])
@pytest.mark.parametrize(
    ("model", "state", "field"),
    [
        (jps.SocialForceModel, jps.SocialForceModelState, "mass"),
        (jps.SocialForceModel, jps.SocialForceModelState, "desired_speed"),
        (jps.SocialForceModel, jps.SocialForceModelState, "reaction_time"),
        (jps.SocialForceModel, jps.SocialForceModelState, "radius"),
        (jps.SocialForceModel, jps.SocialForceModelState, "agent_scale"),
        (jps.SocialForceModel, jps.SocialForceModelState, "obstacle_scale"),
        (jps.SocialForceModel, jps.SocialForceModelState, "force_distance"),
        (jps.WarpDriverModel, jps.WarpDriverModelState, "desired_speed"),
        (jps.WarpDriverModel, jps.WarpDriverModelState, "radius"),
    ],
)
def test_models_reject_non_finite_state_values(model, state, field, value):
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(0, 0), (10, 0), (10, 10), (0, 10)], height=0.0
    )
    simulation = jps.Simulation(model=model(), geometry=surface.build())
    with pytest.raises(jps.InvalidValueError, match="not in allowed range"):
        simulation.add_agent(
            room.at(5, 5), steer_to=room.at(8, 5), state=state(**{field: value})
        )


@pytest.mark.parametrize(
    ("model", "state", "values"),
    [
        (
            jps.CollisionFreeSpeedModel,
            jps.CollisionFreeSpeedModelState,
            {"desired_speed": -1.0, "time_gap": 0.0, "radius": math.nan},
        ),
        (
            jps.CollisionFreeSpeedModelTordeux2016,
            jps.CollisionFreeSpeedModelTordeux2016State,
            {"desired_speed": -1.0, "time_gap": 0.0, "radius": math.nan},
        ),
        (
            jps.MotivationCollisionFreeSpeedModel,
            jps.MotivationCollisionFreeSpeedModelState,
            {"desired_speed": -1.0, "range_x_scale": 0.0, "radius": math.nan},
        ),
        (
            jps.AnticipationVelocityModel,
            jps.AnticipationVelocityModelState,
            {"desired_speed": -1.0, "reaction_time": 0.0, "radius": math.nan},
        ),
        (
            jps.GeneralizedCentrifugalForceModel,
            jps.GeneralizedCentrifugalForceModelState,
            {"desired_speed": -1.0, "mass": 0.0, "b_min": 0.05},
        ),
        (
            jps.SocialForceModel,
            jps.SocialForceModelState,
            {"desired_speed": -1.0, "mass": 0.0, "reaction_time": 0.0},
        ),
        (
            jps.WarpDriverModel,
            jps.WarpDriverModelState,
            {"desired_speed": -1.0, "radius": 0.0},
        ),
    ],
)
def test_values_set_after_add_agent_are_checked(model, state, values):
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(0, 0), (10, 0), (10, 10), (0, 10)], height=0.0
    )
    simulation = jps.Simulation(model=model(), geometry=surface.build())
    agent = simulation.add_agent(
        room.at(5, 5), steer_to=room.at(8, 5), state=state()
    )
    # A force model's agent has no orientation while it stands still.
    agent.state.desired_speed = 0.0
    simulation.iterate(10)
    for field, value in values.items():
        before = getattr(agent.state, field)
        with pytest.raises(jps.InvalidValueError, match="not in allowed range"):
            setattr(agent.state, field, value)
        assert getattr(agent.state, field) == before
    agent.state.desired_speed = 1.0
    simulation.iterate(10)
    assert agent.state.desired_speed == 1.0


@pytest.fixture
def square_room_100x100_avm():
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(
        model=jps.AnticipationVelocityModel(rng_seed=1234),
        geometry=surface.build(),
    )

    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )
    agent_position = (0, 0)

    return simulation, route, exit_, agent_position, room


@pytest.mark.parametrize("strength", [*np.arange(0.1, 10, 1)])
def test_anticipation_velocity_model_can_set_strength_neighbor_repulsion(
    square_room_100x100_avm, strength
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.AnticipationVelocityModelState(
            strength_neighbor_repulsion=strength
        ),
    )


def test_anticipation_velocity_model_can_not_set_strength_neighbor_repulsion_too_small(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: strengthNeighborRepulsion -0.1 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(
                strength_neighbor_repulsion=-0.1
            ),
        )


def test_anticipation_velocity_model_can_not_set_strength_neighbor_repulsion_too_large(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: strengthNeighborRepulsion 20.1 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(
                strength_neighbor_repulsion=20.1
            ),
        )


@pytest.mark.parametrize("range_repulsion", [*np.arange(0.1, 5, 1)])
def test_anticipation_velocity_model_can_set_range_neighbor_repulsion(
    square_room_100x100_avm, range_repulsion
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.AnticipationVelocityModelState(
            range_neighbor_repulsion=range_repulsion
        ),
    )


def test_anticipation_velocity_model_can_not_set_range_neighbor_repulsion_too_small(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: rangeNeighborRepulsion 0 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(
                range_neighbor_repulsion=0
            ),
        )


def test_anticipation_velocity_model_can_not_set_range_neighbor_repulsion_too_large(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: rangeNeighborRepulsion 5.1 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(
                range_neighbor_repulsion=5.1
            ),
        )


@pytest.mark.parametrize("wall_buffer", [*np.arange(0.1, 1, 0.2)])
def test_anticipation_velocity_model_can_set_wall_buffer_distance(
    square_room_100x100_avm, wall_buffer
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.AnticipationVelocityModelState(
            wall_buffer_distance=wall_buffer
        ),
    )


def test_anticipation_velocity_model_can_not_set_wall_buffer_distance_too_small(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: wallBufferDistance -0.1 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(wall_buffer_distance=-0.1),
        )


def test_anticipation_velocity_model_can_not_set_wall_buffer_distance_too_large(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: wallBufferDistance 2.1 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(wall_buffer_distance=2.1),
        )


@pytest.mark.parametrize("anticipation_time", [*np.arange(0.1, 5, 0.5)])
def test_anticipation_velocity_model_can_set_anticipation_time(
    square_room_100x100_avm, anticipation_time
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.AnticipationVelocityModelState(
            anticipation_time=anticipation_time
        ),
    )


def test_anticipation_velocity_model_can_not_set_anticipation_time_too_small(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: anticipationTime -0.1 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(anticipation_time=-0.1),
        )


def test_anticipation_velocity_model_can_not_set_anticipation_time_too_large(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: anticipationTime 5.1 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(anticipation_time=5.1),
        )


@pytest.mark.parametrize("reaction_time", [*np.arange(0.1, 1, 0.2)])
def test_anticipation_velocity_model_can_set_reaction_time(
    square_room_100x100_avm, reaction_time
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.AnticipationVelocityModelState(reaction_time=reaction_time),
    )


def test_anticipation_velocity_model_can_not_set_reaction_time_too_small(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: reactionTime 0 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(reaction_time=0),
        )


def test_anticipation_velocity_model_can_not_set_reaction_time_too_large(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: reactionTime 2.1 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(reaction_time=2.1),
        )


@pytest.mark.parametrize("time_gap", [*np.arange(0.1, 10, 1)])
def test_anticipation_velocity_model_can_set_time_gap(
    square_room_100x100_avm, time_gap
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.AnticipationVelocityModelState(time_gap=time_gap),
    )


def test_anticipation_velocity_model_can_not_set_time_gap_too_small(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: timeGap 0 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(time_gap=0),
        )


def test_anticipation_velocity_model_can_not_set_time_gap_too_large(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: timeGap 10.1 .*",
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(time_gap=10.1),
        )


@pytest.mark.parametrize("desired_speed", [*np.arange(0.1, 10, 1)])
def test_anticipation_velocity_model_can_set_desired_speed(
    square_room_100x100_avm, desired_speed
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.AnticipationVelocityModelState(desired_speed=desired_speed),
    )


def test_anticipation_velocity_model_can_not_set_desired_speed_too_small(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: v0 -0.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(desired_speed=-0.1),
        )


def test_anticipation_velocity_model_can_not_set_desired_speed_too_large(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: v0 10.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(desired_speed=10.1),
        )


@pytest.mark.parametrize("radius", [*np.arange(0.1, 2, 0.2)])
def test_anticipation_velocity_model_can_set_radius(
    square_room_100x100_avm, radius
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.AnticipationVelocityModelState(radius=radius),
    )


def test_anticipation_velocity_model_can_not_set_radius_too_small(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: radius 0 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(radius=0),
        )


def test_anticipation_velocity_model_can_not_set_radius_too_large(
    square_room_100x100_avm,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm
    with pytest.raises(
        jps.SimulationError, match=r"Model constraint violation: radius 2.1 .*"
    ):
        simulation.add_agent(
            room.at(*agent_position),
            route=route,
            state=jps.AnticipationVelocityModelState(radius=2.1),
        )


@pytest.mark.parametrize("radius", [*np.arange(0.1, 0.5, 0.1)])
def test_anticipation_velocity_model_can_not_add_agent_too_close_to_wall(
    square_room_100x100_avm,
    radius,
):
    simulation, route, exit_, agent_position, room = square_room_100x100_avm

    with pytest.raises(
        jps.SimulationError,
        match=r"Model constraint violation: Agent (.+) too close to geometry boundaries, distance .*",
    ):
        simulation.add_agent(
            room.at(50 - (0.99 * radius), 0),
            route=route,
            state=jps.AnticipationVelocityModelState(radius=radius),
        )


@dataclasses.dataclass(frozen=True)
class _MinimalCustomState:
    marker: int = 0


class _MinimalCustomModel(jps.CustomOperationalModel):
    def compute_next_state(self, state, step):
        return dataclasses.replace(state), (0.0, 0.0)


def test_add_agent_rejects_state_of_different_model_on_custom_simulation():
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(
        model=_MinimalCustomModel(), geometry=surface.build()
    )
    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )

    with pytest.raises(
        TypeError,
        match="does not match the simulation's operational model",
    ):
        simulation.add_agent(
            room.at(0, 0),
            route=route,
            state=jps.SocialForceModelState(),
        )


def test_add_agent_rejects_custom_state_on_builtin_model_simulation():
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(
        model=jps.SocialForceModel(), geometry=surface.build()
    )
    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )

    with pytest.raises(
        jps.SimulationError,
        match="does not match the simulation's operational model",
    ):
        simulation.add_agent(
            room.at(0, 0),
            route=route,
            state=_MinimalCustomState(),
        )


class _NoPairModel(jps.CustomOperationalModel):
    def compute_next_state(self, state, step):
        return dataclasses.replace(state)


class _WrongMovementTypeModel(jps.CustomOperationalModel):
    def compute_next_state(self, state, step):
        return dataclasses.replace(state), "not-a-tuple"


class _SameStateModel(jps.CustomOperationalModel):
    def compute_next_state(self, state, step):
        return state, (0.0, 0.0)


class _ConstantMovementModel(jps.CustomOperationalModel):
    def __init__(self, movement):
        self._movement = movement

    def compute_next_state(self, state, step):
        return dataclasses.replace(state), self._movement


def _custom_model_simulation_with_agent(model):
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(model=model, geometry=surface.build())
    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )
    simulation.add_agent(
        room.at(0, 0),
        route=route,
        state=_MinimalCustomState(),
    )
    return simulation


def test_add_agent_spawns_the_agent_where_add_agent_says():
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(
        model=_MinimalCustomModel(), geometry=surface.build()
    )
    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )

    agent = simulation.add_agent(
        room.at(5.0, 5.0),
        route=route,
        state=_MinimalCustomState(),
    )

    assert agent.location.xy == (5.0, 5.0)


def test_custom_model_update_without_movement_names_source():
    simulation = _custom_model_simulation_with_agent(_NoPairModel())

    with pytest.raises(
        jps.SimulationError,
        match=r"compute_next_state\(\) must return a \(state, movement\) pair",
    ):
        simulation.iterate()


def test_custom_model_update_wrong_movement_type_names_source():
    simulation = _custom_model_simulation_with_agent(_WrongMovementTypeModel())

    with pytest.raises(
        jps.SimulationError,
        match=r"Movement returned by compute_next_state\(\) is of wrong type",
    ):
        simulation.iterate()


@pytest.mark.parametrize("movement", [(float("nan"), 0.0), (0.0, float("inf"))])
def test_custom_model_update_non_finite_movement_is_rejected(movement):
    simulation = _custom_model_simulation_with_agent(
        _ConstantMovementModel(movement)
    )

    with pytest.raises(
        ValueError,
        match=r"Movement returned by compute_next_state\(\) must be finite",
    ):
        simulation.iterate()


def test_custom_model_update_returning_the_current_state_is_rejected():
    simulation = _custom_model_simulation_with_agent(_SameStateModel())

    with pytest.raises(
        jps.SimulationError,
        match="Current and updated model state are the same instance",
    ):
        simulation.iterate()


def test_custom_model_movement_is_applied_as_given():
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(
        model=_ConstantMovementModel((0.25, -0.5)), geometry=surface.build()
    )
    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )
    agent = simulation.add_agent(
        room.at(0.0, 0.0),
        route=route,
        state=_MinimalCustomState(),
    )

    simulation.iterate()

    assert agent.location.xy == (0.25, -0.5)


class _AddAgentDuringIterateModel(jps.CustomOperationalModel):
    """Calls add_agent from within the compute callback."""

    def __init__(self):
        self.simulation = None
        self.route = None
        self.region = None
        self.error = None

    def compute_next_state(self, state, step):
        try:
            self.simulation.add_agent(
                self.region.at(5, 5),
                route=self.route,
                state=_MinimalCustomState(),
            )
        except Exception as e:
            self.error = e
        return dataclasses.replace(state), (0.0, 0.0)


def test_add_agent_during_iterate_raises_simulation_error():
    model = _AddAgentDuringIterateModel()
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(-50, -50), (50, -50), (50, 50), (-50, 50)], height=0.0
    )
    simulation = jps.Simulation(model=model, geometry=surface.build())
    exit_ = simulation.add_target(
        jps.Exit([([(49, -3), (49, 3), (50, 3), (50, -3)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )
    model.simulation = simulation
    model.route = route
    model.region = room
    simulation.add_agent(
        room.at(0, 0),
        route=route,
        state=_MinimalCustomState(),
    )

    simulation.iterate()

    assert isinstance(model.error, jps.SimulationError)
    assert "add_agent is not allowed while iterate is running" in str(
        model.error
    )
    # The re-entrant call must not have added an agent.
    assert simulation.agent_count() == 1


class _ReenteringModel(jps.CustomOperationalModel):
    """Calls back into the simulation from one of the hooks add_agent runs."""

    def __init__(self, hook):
        self.hook = hook
        self.call = None
        self.error = None

    def compute_next_state(self, state, step):
        return dataclasses.replace(state), (0.0, 0.0)

    def _reenter(self, hook):
        # An accepted add_agent runs the hooks again.
        if hook != self.hook or self.call is None:
            return
        call, self.call = self.call, None
        try:
            call()
        except Exception as e:
            self.error = e

    def check_model_constraint(self, state, view):
        self._reenter("check_model_constraint")

    def seed_agent_state(self, state):
        self._reenter("seed_agent_state")
        return state


@pytest.mark.parametrize("hook", ["check_model_constraint", "seed_agent_state"])
@pytest.mark.parametrize(
    "operation",
    ["add_agent", "mark_agent_for_removal", "add_target", "iterate", "close"],
)
def test_the_simulation_cannot_be_changed_while_an_agent_is_added(
    hook, operation
):
    model = _ReenteringModel(hook)
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(0, 0), (10, 0), (10, 10), (0, 10)], height=0.0
    )
    sim = jps.Simulation(model=model, geometry=surface.build())
    exit_area = [([(9, 4), (10, 4), (10, 6), (9, 6)], room)]
    route = sim.add_route(
        [
            jps.FixedTransition(
                jps.AGENT_LOCATION, sim.add_target(jps.Exit(exit_area))
            )
        ]
    )

    def add(x, name):
        return sim.add_agent(
            room.at(x, 5), route=route, state=_MinimalCustomState(), name=name
        )

    first = add(2, "first")
    model.call = {
        "add_agent": lambda: add(6, "anna"),
        "mark_agent_for_removal": lambda: sim.mark_agent_for_removal(first),
        "add_target": lambda: sim.add_target(jps.Exit(exit_area)),
        "iterate": sim.iterate,
        "close": sim.close,
    }[operation]

    anna = add(4, "anna")

    assert isinstance(model.error, jps.SimulationError)
    assert f"{operation} is not allowed while add_agent is running" in str(
        model.error
    )
    assert [agent.name for agent in sim.agents()] == ["first", "anna"]
    assert sim.agent("anna") == anna
    assert not first.leaving
    assert len(sim.targets()) == 1
    assert sim.iteration_count() == 0


@pytest.mark.parametrize("operation", ["iterate", "close"])
def test_a_rejected_iterate_or_close_leaves_the_writer_and_the_records_alone(
    tmp_path, operation
):
    model = _ReenteringModel("seed_agent_state")
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(0, 0), (10, 0), (10, 10), (0, 10)], height=0.0
    )
    sim = jps.Simulation(
        model=model,
        geometry=surface.build(),
        trajectory_writer=jps.SqliteTrajectoryWriter(
            output_file=tmp_path / "trajectory.sqlite"
        ),
    )
    exit_ = sim.add_target(
        jps.Exit([([(9, 4), (10, 4), (10, 6), (9, 6)], room)])
    )
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
    # Added inside the exit and removed in the first iteration: a record to
    # lose. After it, the writer is writing.
    sim.add_agent(room.at(9.5, 5), route=route, state=_MinimalCustomState())
    sim.iterate()
    model.call = getattr(sim, operation)

    sim.add_agent(room.at(4, 5), route=route, state=_MinimalCustomState())

    assert f"{operation} is not allowed while add_agent is running" in str(
        model.error
    )
    assert len(sim.removed_agents()) == 1
    sim.iterate()
    sim.close()
