# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to send agents through waypoints before they leave.

A route is a list of transitions between targets. ``FixedTransition``
always leads to the same next target. Here agents walk from where they
stand to waypoint A, then to waypoint B, then to the exit.
``reached_targets()`` reports every target an agent reaches.

Run: python waypoints.py
"""

import pathlib

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 20, 20), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("waypoints.sqlite")
    ),
)

# [recipe-start]
waypoint_a = simulation.add_target(
    jps.Waypoint([(jps.circle_to_polygon(center=(15, 5), radius=1), room)]),
    name="A",
)
waypoint_b = simulation.add_target(
    jps.Waypoint([(jps.circle_to_polygon(center=(15, 15), radius=1), room)]),
    name="B",
)
exit_ = simulation.add_target(
    jps.Exit([(shapely.box(0, 18, 2, 20), room)]), name="exit"
)
route = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint_a),
        jps.FixedTransition(waypoint_a, waypoint_b),
        jps.FixedTransition(waypoint_b, exit_),
    ]
)
# [recipe-end]
for x, y in [(2, 2), (3, 3), (2, 4)]:
    simulation.add_agent(room.at(x, y), route=route)

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 10000:
        simulation.iterate()
        for record in simulation.reached_targets():
            print(
                f"t = {record.time:4.1f} s: agent {record.agent_id} "
                f"reached {record.target.name}"
            )
