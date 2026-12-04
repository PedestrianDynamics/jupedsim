# SPDX-License-Identifier: LGPL-3.0-or-later
import jupedsim as jps
import numpy as np
import pytest
import shapely
from jupedsim.models.sph_crowds import (
    PROFILES,
    SPHCrowdModel,
    SPHCrowdState,
    make_state,
)


def _room(width=10.0, height=10.0):
    builder = jps.GeometryBuilder()
    room = builder.add_region(
        polygon=shapely.box(0, 0, width, height), height=0.0
    )
    return builder.build(), room


def test_make_state_draws_the_paper_sizes():
    rng = np.random.default_rng(1)
    states = [make_state(rng, "SF->SPH", uid, k_gas=50.0) for uid in range(50)]
    for uid, state in enumerate(states):
        assert 0.215 <= state.radius <= 0.265
        assert state.mass == pytest.approx((state.radius / 0.24) ** 2)
        assert state.uid == uid
        assert state.profile == "SF->SPH"
        assert state.k_gas == 50.0


@pytest.mark.parametrize("profile", PROFILES)
def test_every_profile_moves_agents_to_their_goal(profile):
    geometry, room = _room()
    sim = jps.Simulation(
        model=SPHCrowdModel(seed=1), geometry=geometry, dt=0.02
    )
    agents = [
        sim.add_agent(
            room.at(1.0, y),
            steer_to=room.at(9.0, y),
            state=SPHCrowdState(profile=profile, uid=k),
        )
        for k, y in enumerate((3.0, 5.0, 7.0))
    ]
    sim.iterate(150)
    for agent in agents:
        assert agent.location.x > 3.0
        assert np.hypot(*agent.state.velocity) <= agent.state.max_speed + 1e-9


def test_density_is_recorded_and_bounded_by_the_rest_density():
    geometry, room = _room()
    sim = jps.Simulation(model=SPHCrowdModel(), geometry=geometry, dt=0.02)
    rng = np.random.default_rng(2)
    agents = []
    for i, x in enumerate(np.arange(1.0, 4.0, 0.55)):
        for j, y in enumerate(np.arange(3.0, 7.0, 0.55)):
            agents.append(
                sim.add_agent(
                    room.at(x, y),
                    steer_to=room.at(9.5, 5.0),
                    state=make_state(rng, "SPH", len(agents), rho0_max=3.0),
                )
            )
    sim.iterate(250)
    densities = [agent.state.density for agent in agents]
    assert min(densities) > 0.0
    assert np.mean(densities) < 5.0


def test_crowd_evacuates_through_an_exit():
    geometry, room = _room(6.0, 6.0)
    sim = jps.Simulation(model=SPHCrowdModel(), geometry=geometry, dt=0.02)
    exit_ = sim.add_target(jps.Exit([(shapely.box(5.5, 2.5, 6.0, 3.5), room)]))
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
    rng = np.random.default_rng(3)
    for k, (x, y) in enumerate([(1, 1), (1, 3), (1, 5), (2.5, 2), (2.5, 4)]):
        sim.add_agent(
            room.at(x, y), route=route, state=make_state(rng, "SF->SPH", k)
        )
    for _ in range(1000):
        sim.iterate()
        if sim.agent_count() == 0:
            break
    assert sim.agent_count() == 0


def test_push_moves_only_the_selected_agents():
    geometry, room = _room()
    model = SPHCrowdModel()
    sim = jps.Simulation(model=model, geometry=geometry, dt=0.02)
    pushed = sim.add_agent(
        room.at(2, 3),
        steer_to=room.at(9, 3),
        state=SPHCrowdState(uid=1, pref_speed=0.5),
    )
    other = sim.add_agent(
        room.at(2, 7),
        steer_to=room.at(9, 7),
        state=SPHCrowdState(uid=2, pref_speed=0.5),
    )
    model.push_uids = frozenset({1})
    model.push_k_goal = 4.0
    sim.iterate(50)
    assert pushed.location.x > other.location.x
