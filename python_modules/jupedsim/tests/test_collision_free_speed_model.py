# SPDX-License-Identifier: LGPL-3.0-or-later
import jupedsim as jps
import shapely

_CORRIDOR = [(0, 0), (20, 0), (20, 2), (0, 2)]


def _simulation_with_agents(agents):
    """Corridor with a waypoint at the far end; `agents` is a list of (position, state)."""
    builder = jps.GeometryBuilder()
    room = builder.add_region(boundary=_CORRIDOR, height=0.0)
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(), geometry=builder.build()
    )
    wp = sim.add_target(
        jps.Waypoint(
            [(jps.circle_to_polygon(center=(19, 1), radius=0.5), room)]
        )
    )
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, wp)])
    agents = [
        sim.add_agent(room.at(*position), route=route, state=state)
        for position, state in agents
    ]
    return sim, agents


def _front_agent_lateral_heading(anisotropy):
    """Lateral heading of an agent with a neighbor behind it and to its left."""
    front = jps.CollisionFreeSpeedModelState(
        neighbor_repulsion_anisotropy=anisotropy
    )
    sim, (front_agent, _) = _simulation_with_agents(
        [
            ((5.0, 1.0), front),
            ((4.6, 1.2), jps.CollisionFreeSpeedModelState()),
        ]
    )
    sim.iterate()
    return front_agent.state.orientation[1]


def test_full_anisotropy_ignores_neighbor_behind():
    assert _front_agent_lateral_heading(anisotropy=0.0) < -0.01
    assert abs(_front_agent_lateral_heading(anisotropy=1.0)) < 1e-6


def test_agent_without_route_direction_still_feels_neighbors():
    """An agent standing on its target has no route direction; with full
    anisotropy its neighbors must still push it away."""
    builder = jps.GeometryBuilder()
    room = builder.add_region(boundary=_CORRIDOR, height=0.0)
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(), geometry=builder.build()
    )
    standing = sim.add_agent(
        room.at(5.0, 1.0),
        steer_to=room.at(5.0, 1.0),
        state=jps.CollisionFreeSpeedModelState(
            neighbor_repulsion_anisotropy=1.0
        ),
    )
    sim.add_agent(
        room.at(5.35, 1.0),
        steer_to=room.at(5.35, 1.0),
        state=jps.CollisionFreeSpeedModelState(),
    )
    sim.iterate()
    assert standing.location.xy[0] < 5.0


def test_agent_behind_a_neighbor_heading_away_does_not_yield():
    """Stuck right behind a neighbor that heads the same way is a queue, not a
    mutual blockage: the agent waits instead of stepping back. The weak
    repulsion keeps it pressed against the neighbor, i.e. stuck."""
    sim, (_, behind) = _simulation_with_agents(
        [
            ((5.0, 1.0), jps.CollisionFreeSpeedModelState(desired_speed=0.0)),
            (
                (4.689, 1.0),
                jps.CollisionFreeSpeedModelState(
                    strength_neighbor_repulsion=0.5
                ),
            ),
        ]
    )
    for _ in range(200):
        sim.iterate()
        assert behind.state.yield_time == 0.0
    assert behind.location.xy[0] > 4.68


def test_pair_wedged_in_bottleneck_entrance_gets_free():
    """Two agents in contact in a funnelled 0.5 m bottleneck, each in the
    other's way: the walls press them together and their speed would stay zero.
    One of them has to yield so that both get through."""
    geometry = shapely.Polygon(
        [(3.5, -2), (3.5, 8), (-3.5, 8), (-3.5, -2)],
        holes=[
            [(-0.7, -1.1), (-0.25, -1.1), (-0.25, -0.15), (-0.4, 0.0)]
            + [(-2.8, 0.0), (-2.8, 6.7), (-3.05, 6.7), (-3.05, -0.3)]
            + [(-0.7, -0.3)],
            [(0.25, -1.1), (0.7, -1.1), (0.7, -0.3), (3.05, -0.3)]
            + [(3.05, 6.7), (2.8, 6.7), (2.8, 0.0), (0.4, 0.0), (0.25, -0.15)],
        ],
    )
    builder = jps.GeometryBuilder()
    region = builder.add_region(polygon=geometry, height=0.0)
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(), geometry=builder.build()
    )
    exit_ = sim.add_target(
        jps.Exit([(shapely.box(-0.2, -1.9, 0.2, -1.7), region)])
    )
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
    for position in ((-0.1332, -0.059), (0.1062, -0.0868)):
        sim.add_agent(
            region.at(*position),
            route=route,
            state=jps.CollisionFreeSpeedModelState(radius=0.12),
        )
    while sim.agent_count() > 0 and sim.elapsed_time() < 20.0:
        sim.iterate()
    assert sim.agent_count() == 0
