# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to steer an agent to a location instead of giving it a route.

``add_agent(..., steer_to=location)`` sends the agent to a point along the
shortest path over the walkable area. Your code decides where it goes next:
here it walks the corners of a square, one after another, using
``reached_targets()`` to learn when it arrived and ``reroute(steer_to=)`` to
send it on. Steered agents never leave on their own; remove them with
``mark_agent_for_removal``.

Run: python examples/routing_direct_steering.py
"""

import pathlib

import jupedsim as jps
import shapely

CORNERS = [(8, 2), (8, 8), (2, 8), (2, 2)]

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 10, 10), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.Hdf5TrajectoryWriter(
        output_file=pathlib.Path("routing_direct_steering.h5")
    ),
)
agent = simulation.add_agent(room.at(2, 2), steer_to=room.at(*CORNERS[0]))


def walk_until_arrived(simulation):
    simulation.iterate()
    while (
        not simulation.reached_targets() and simulation.iteration_count() < 5000
    ):
        simulation.iterate()
    x, y = agent.location.xy
    print(f"t = {simulation.elapsed_time():4.1f} s: at ({x:.1f}, {y:.1f})")


with simulation:
    for corner in CORNERS[1:]:
        walk_until_arrived(simulation)
        agent.reroute(steer_to=room.at(*corner))
    walk_until_arrived(simulation)
    simulation.mark_agent_for_removal(agent)
    simulation.iterate()
    print(f"{simulation.agent_count()} agents still inside")
