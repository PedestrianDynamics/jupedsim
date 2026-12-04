# SPDX-License-Identifier: LGPL-3.0-or-later
import jupedsim as jps
import numpy as np
import pytest
import shapely
from jupedsim.models.universal_power_law import (
    PowerLawState,
    UniversalPowerLawModel,
)


def _simulation(dt=0.01):
    builder = jps.GeometryBuilder()
    room = builder.add_region(polygon=shapely.box(-15, -10, 15, 10), height=0.0)
    sim = jps.Simulation(
        model=UniversalPowerLawModel(), geometry=builder.build(), dt=dt
    )
    return sim, room


def _add_pair(sim, room, agents, interaction):
    return [
        sim.add_agent(
            room.at(*start),
            steer_to=room.at(*goal),
            state=PowerLawState(
                velocity=velocity, pref_speed=1.3, interaction=interaction
            ),
        )
        for start, goal, velocity in agents
    ]


def test_agent_relaxes_to_its_preferred_velocity():
    sim, room = _simulation()
    agent = sim.add_agent(
        room.at(-10, 0),
        steer_to=room.at(10, 0),
        state=PowerLawState(velocity=(0.0, 0.0), pref_speed=1.2),
    )
    sim.iterate(600)
    assert agent.state.velocity == pytest.approx((1.2, 0.0), abs=1e-3)


def test_head_on_agents_avoid_each_other_early():
    """Fig. 1a of the paper: the avoidance starts several metres apart."""
    sim, room = _simulation()
    first, second = _add_pair(
        sim,
        room,
        [
            ((-8.0, -0.1), (14.0, -0.1), (1.3, 0.0)),
            ((8.0, 0.1), (-14.0, 0.1), (-1.3, 0.0)),
        ],
        "ttc",
    )
    dist_at_first_reaction = None
    min_dist = np.inf
    for _ in range(1200):
        sim.iterate()
        d = np.hypot(*np.subtract(first.location.xy, second.location.xy))
        min_dist = min(min_dist, d)
        if (
            dist_at_first_reaction is None
            and abs(first.state.velocity[1]) > 0.01
        ):
            dist_at_first_reaction = d
    assert min_dist > 0.5
    assert dist_at_first_reaction > 3.0


@pytest.mark.parametrize(
    "interaction, pushed_apart", [("ttc", False), ("distance", True)]
)
def test_side_by_side_agents_interact_only_by_distance(
    interaction, pushed_apart
):
    """Fig. 1b of the paper: no time to collision, no anticipatory force."""
    sim, room = _simulation()
    first, second = _add_pair(
        sim,
        room,
        [
            ((-8.0, -0.35), (14.0, -0.35), (1.3, 0.0)),
            ((-8.0, 0.35), (14.0, 0.35), (1.3, 0.0)),
        ],
        interaction,
    )
    sim.iterate(300)
    gap = second.location.y - first.location.y
    if pushed_apart:
        assert gap > 0.75
    else:
        assert gap == pytest.approx(0.7, abs=1e-6)


def test_self_propelled_agent_keeps_its_heading():
    sim, room = _simulation()
    agent = sim.add_agent(
        room.at(0, 0),
        steer_to=room.at(10, 0),
        state=PowerLawState(
            velocity=(0.0, 0.5), pref_speed=1.0, self_propelled=True
        ),
    )
    sim.iterate(300)
    # It speeds up along its own heading and ignores the route to (10, 0).
    assert agent.state.velocity[0] == pytest.approx(0.0, abs=1e-9)
    assert agent.state.velocity[1] > 0.9


def test_agent_does_not_walk_into_a_wall():
    builder = jps.GeometryBuilder()
    corridor = builder.add_region(
        polygon=shapely.box(0, 0, 10, 1.0), height=0.0
    )
    sim = jps.Simulation(
        model=UniversalPowerLawModel(), geometry=builder.build(), dt=0.01
    )
    agent = sim.add_agent(
        corridor.at(1.0, 0.5),
        steer_to=corridor.at(9.0, 0.5),
        state=PowerLawState(velocity=(1.0, 1.0)),
    )
    for _ in range(400):
        sim.iterate()
        assert 0.0 < agent.location.y < 1.0
    assert agent.location.x > 4.0
