# SPDX-License-Identifier: LGPL-3.0-or-later
from dataclasses import dataclass

import jupedsim as jps
import numpy as np
import pytest
import shapely
from jupedsim.models.nomad import NomadModel, NomadState


@dataclass
class _Neighbor:
    relative_position: tuple[float, float]
    state: NomadState


class _Step:
    """Stand-in for jupedsim.AgentStep in an open plane."""

    def __init__(self, neighbors, route_orientation=(1.0, 0.0), dt=0.01):
        self._neighbors = neighbors
        self.route_orientation = route_orientation
        self.dt = dt

    def other_agents_in_range(self, radius, predicate=None):
        return [
            n
            for n in self._neighbors
            if np.hypot(*n.relative_position) <= radius
        ]

    def walls_in_range(self, distance):
        return []

    def no_geometry_between(self, target):
        return True


def _acceleration(neighbors, velocity=(1.0, 0.0)):
    model = NomadModel(seed=1)
    state = NomadState(velocity=velocity, pref_speed=1.0, noise=0.0)
    step = _Step(neighbors)
    new_state, _ = model.compute_next_state(state, step)
    return (np.array(new_state.velocity) - np.array(velocity)) / step.dt


def _simulation(polygon, dt=0.01):
    builder = jps.GeometryBuilder()
    room = builder.add_region(polygon=polygon, height=0.0)
    sim = jps.Simulation(model=NomadModel(), geometry=builder.build(), dt=dt)
    return sim, room


def test_agent_relaxes_to_its_preferred_velocity():
    sim, room = _simulation(shapely.box(0, 0, 30, 4))
    agent = sim.add_agent(
        room.at(1, 2),
        steer_to=room.at(29, 2),
        state=NomadState(pref_speed=1.2, noise=0.0),
    )
    sim.iterate(500)
    assert agent.state.velocity == pytest.approx((1.2, 0.0), abs=1e-3)


@pytest.mark.parametrize(
    ("offset", "acts"),
    [
        ((2.0, 0.0), True),  # in front, inside ie_f = 3
        ((-2.0, 0.0), False),  # behind, outside ie_b = 1
        ((-0.8, 0.0), True),  # behind, inside ie_b
        ((0.0, 3.5), False),  # beside, outside r_infl = 3
    ],
)
def test_influence_area_is_anisotropic(offset, acts):
    other = _Neighbor(offset, NomadState(velocity=(1.0, 0.0)))
    acc = _acceleration([other])
    assert (np.hypot(*acc) > 1e-9) == acts


def test_opposing_neighbor_pushes_sideways():
    """Only an opposing neighbour adds the lateral term a_1."""
    offset = (1.5, 0.3)
    same = _acceleration([_Neighbor(offset, NomadState(velocity=(1.0, 0.0)))])
    opposing = _acceleration(
        [_Neighbor(offset, NomadState(velocity=(-1.0, 0.0)))]
    )
    assert opposing[1] < same[1] < 0.0


def test_contact_force_separates_overlapping_agents():
    other = _Neighbor((0.4, 0.0), NomadState(velocity=(1.0, 0.0)))
    acc = _acceleration([other])
    assert acc[0] < -1.0


def test_head_on_agents_pass_without_contact():
    sim, room = _simulation(shapely.box(0, 0, 20, 6))
    first = sim.add_agent(
        room.at(2, 2.95),
        steer_to=room.at(19, 2.95),
        state=NomadState(velocity=(1.34, 0.0)),
    )
    second = sim.add_agent(
        room.at(18, 3.05),
        steer_to=room.at(1, 3.05),
        state=NomadState(velocity=(-1.34, 0.0)),
    )
    min_dist = np.inf
    for _ in range(1100):
        sim.iterate()
        gap = np.hypot(*np.subtract(first.location.xy, second.location.xy))
        min_dist = min(min_dist, gap)
    assert min_dist > 0.5
    assert first.location.x > 15.0 and second.location.x < 5.0


def test_agents_evacuate_through_a_bottleneck():
    room = shapely.union(shapely.box(0, 0, 6, 6), shapely.box(6, 2.5, 9, 3.5))
    sim, region = _simulation(room)
    exit_id = sim.add_target(
        jps.Exit([(shapely.box(8.5, 2.5, 9, 3.5), region)])
    )
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_id)])
    for x in (1.0, 2.0, 3.0):
        for y in (1.5, 3.0, 4.5):
            sim.add_agent(region.at(x, y), route=route, state=NomadState())
    sim.iterate(3000)
    assert sim.agent_count() == 0


def test_lone_agent_passes_a_narrow_entrance():
    """Corners shared by two wall segments repel once, not twice."""
    room = shapely.union(shapely.box(0, 0, 8, 8), shapely.box(8, 3.6, 12, 4.4))
    sim, region = _simulation(room)
    agent = sim.add_agent(
        region.at(7.8, 4.0),
        steer_to=region.at(11.5, 4.0),
        state=NomadState(noise=0.0),
    )
    sim.iterate(1000)
    assert agent.location.x > 9.0
