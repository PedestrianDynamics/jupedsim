# SPDX-License-Identifier: LGPL-3.0-or-later
import jupedsim as jps
import numpy as np
import pytest
import shapely
from jupedsim.models.orca import ORCAModel, ORCAState


def _simulation(model=None, dt=0.05):
    builder = jps.GeometryBuilder()
    room = builder.add_region(polygon=shapely.box(-10, -10, 10, 10), height=0.0)
    sim = jps.Simulation(
        model=model or ORCAModel(), geometry=builder.build(), dt=dt
    )
    return sim, room


def test_agent_stops_at_its_goal():
    sim, room = _simulation()
    agent = sim.add_agent(
        room.at(-4, 0), steer_to=room.at(4, 0), state=ORCAState()
    )
    sim.iterate(200)
    assert agent.state.arrived
    assert agent.location.xy == pytest.approx((4, 0), abs=0.1)
    assert agent.state.velocity == pytest.approx((0.0, 0.0))


def test_head_on_agents_avoid_each_other():
    sim, room = _simulation(ORCAModel(pref_noise=1e-4, seed=1))
    radius = 0.25
    first = sim.add_agent(
        room.at(-4, 0), steer_to=room.at(4, 0), state=ORCAState(radius=radius)
    )
    second = sim.add_agent(
        room.at(4, 0), steer_to=room.at(-4, 0), state=ORCAState(radius=radius)
    )
    min_dist = np.inf
    for _ in range(200):
        sim.iterate()
        d = np.subtract(first.location.xy, second.location.xy)
        min_dist = min(min_dist, np.hypot(*d))
    assert min_dist >= 2 * radius - 1e-3
    assert first.state.arrived and second.state.arrived


def test_walls_are_not_crossed():
    builder = jps.GeometryBuilder()
    corridor = builder.add_region(
        polygon=shapely.box(0, 0, 10, 1.2), height=0.0
    )
    sim = jps.Simulation(model=ORCAModel(), geometry=builder.build(), dt=0.05)
    radius = 0.25
    agent = sim.add_agent(
        corridor.at(0.5, 0.6),
        steer_to=corridor.at(9.5, 0.6),
        state=ORCAState(radius=radius, velocity=(0.0, 1.0)),
    )
    for _ in range(150):
        sim.iterate()
        assert radius - 1e-6 <= agent.location.y <= 1.2 - radius + 1e-6
    assert agent.location.x > 9


def test_crowded_crossing_uses_the_least_penetration_program():
    model = ORCAModel(pref_noise=1e-4, seed=2)
    sim, room = _simulation(model)
    # Two rings walking to the antipodes, 0.65 m apart at the start.
    for n, ring_radius, phase in [(24, 2.5, 0.0), (30, 3.2, np.pi / 30)]:
        for a in np.linspace(0, 2 * np.pi, n, endpoint=False) + phase:
            start = (ring_radius * np.cos(a), ring_radius * np.sin(a))
            sim.add_agent(
                room.at(*start),
                steer_to=room.at(-start[0], -start[1]),
                state=ORCAState(radius=0.3),
            )
    sim.iterate(100)
    assert model.n_3d_lp > 0
