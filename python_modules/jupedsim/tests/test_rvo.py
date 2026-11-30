# SPDX-License-Identifier: LGPL-3.0-or-later
import jupedsim as jps
import numpy as np
import pytest
import shapely
from jupedsim.models.rvo import ReciprocalVelocityObstacleModel, RVOState


def _simulation(dt=0.025):
    builder = jps.GeometryBuilder()
    room = builder.add_region(polygon=shapely.box(-10, -10, 10, 10), height=0.0)
    sim = jps.Simulation(
        model=ReciprocalVelocityObstacleModel(),
        geometry=builder.build(),
        dt=dt,
    )
    return sim, room


def test_agent_reaches_its_goal():
    sim, room = _simulation()
    agent = sim.add_agent(
        room.at(-5, 0),
        steer_to=room.at(5, 0),
        state=RVOState(velocity=(0.0, 0.0)),
    )
    sim.iterate(400)
    assert agent.location.xy == pytest.approx((5, 0), abs=0.1)


def test_head_on_agents_avoid_each_other():
    sim, room = _simulation()
    radius = 0.25
    first = sim.add_agent(
        room.at(-4, 0),
        steer_to=room.at(4, 0),
        state=RVOState(velocity=(0.0, 0.0), radius=radius),
    )
    second = sim.add_agent(
        room.at(4, 0.05),
        steer_to=room.at(-4, 0.05),
        state=RVOState(velocity=(0.0, 0.0), radius=radius),
    )
    min_dist = np.inf
    for _ in range(400):
        sim.iterate()
        d = np.subtract(first.location.xy, second.location.xy)
        min_dist = min(min_dist, np.hypot(*d))
    assert min_dist >= 2 * radius - 1e-3
    assert first.location.x > 3.5
    assert second.location.x < -3.5


def test_non_reactive_agent_drives_straight():
    sim, room = _simulation()
    car = sim.add_agent(
        room.at(-8, 0),
        steer_to=room.at(8, 0),
        state=RVOState(
            velocity=(2.0, 0.0), radius=0.9, max_speed=2.0, is_reactive=False
        ),
    )
    pedestrian = sim.add_agent(
        room.at(0, -3),
        steer_to=room.at(0, 3),
        state=RVOState(velocity=(0.0, 0.0)),
    )
    for _ in range(200):
        sim.iterate()
        assert car.location.y == pytest.approx(0.0, abs=1e-9)
    assert car.state.velocity == pytest.approx((2.0, 0.0))
    assert pedestrian.location.y > -3


def test_state_parameters_survive_iterations():
    sim, room = _simulation()
    agent = sim.add_agent(
        room.at(0, 0),
        steer_to=room.at(5, 0),
        state=RVOState(velocity=(0.0, 0.0), max_speed=0.8, n_angle_samples=8),
    )
    sim.iterate(20)
    assert agent.state.max_speed == 0.8
    assert agent.state.n_angle_samples == 8
    assert np.hypot(*agent.state.velocity) <= 0.8 + 1e-9
