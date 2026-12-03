# SPDX-License-Identifier: LGPL-3.0-or-later
import jupedsim as jps
import numpy as np
import pytest
import shapely

pytest.importorskip("scipy")

from jupedsim.models.pledestrians import (  # noqa: E402
    ES,
    EW,
    PLEdestriansModel,
    PLEState,
    energy_rate,
    min_energy,
)


def _simulation(model=None, dt=0.05):
    builder = jps.GeometryBuilder()
    room = builder.add_region(polygon=shapely.box(-8, -4, 8, 4), height=0.0)
    sim = jps.Simulation(
        model=model or PLEdestriansModel(), geometry=builder.build(), dt=dt
    )
    return sim, room


def test_energy_helpers():
    assert energy_rate(np.array([0.0, 0.0])) == pytest.approx(ES)
    assert energy_rate(np.array([3.0, 4.0])) == pytest.approx(ES + 25 * EW)
    assert min_energy(10.0) == pytest.approx(20 * np.sqrt(ES * EW))


def test_free_agent_walks_at_the_energy_optimal_speed():
    sim, room = _simulation()
    start, goal = (-6.0, 0.0), (6.0, 0.0)
    agent = sim.add_agent(
        room.at(*start),
        steer_to=room.at(*goal),
        state=PLEState(position=start, goal=goal),
    )
    sim.iterate(40)
    assert np.hypot(*agent.state.velocity) == pytest.approx(np.sqrt(ES / EW))
    assert agent.state.velocity[1] == pytest.approx(0.0, abs=1e-9)


def test_dead_reckoned_position_follows_the_agent():
    sim, room = _simulation()
    start, goal = (-6.0, 1.0), (6.0, -1.0)
    agent = sim.add_agent(
        room.at(*start),
        steer_to=room.at(*goal),
        state=PLEState(position=start, goal=goal),
    )
    sim.iterate(100)
    assert agent.state.position == pytest.approx(agent.location.xy, abs=1e-6)


def test_swap_costs_close_to_the_minimum_energy():
    """Two agents swapping places (Table 1, #1 of the paper)."""
    dt = 0.05
    sim, room = _simulation(dt=dt)
    pairs = [((-5.0, 0.21), (5.0, 0.21)), ((5.0, -0.21), (-5.0, -0.21))]
    agents = [
        sim.add_agent(
            room.at(*start),
            steer_to=room.at(*goal),
            state=PLEState(position=start, goal=goal),
        )
        for start, goal in pairs
    ]
    energy = np.zeros(2)
    arrived = np.zeros(2, dtype=bool)
    for _ in range(int(10.0 / dt)):
        sim.iterate()
        for i, (agent, (_, goal)) in enumerate(zip(agents, pairs)):
            if arrived[i]:
                continue
            energy[i] += energy_rate(np.array(agent.state.velocity)) * dt
            arrived[i] = np.hypot(*np.subtract(agent.location.xy, goal)) < 0.2
    assert arrived.all()
    # Corollary 1: the least energy for 10 m; the paper reports 1.01 times.
    assert energy.mean() < 1.03 * min_energy(10.0)
