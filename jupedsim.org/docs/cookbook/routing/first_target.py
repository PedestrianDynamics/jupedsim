# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to start an agent in the middle of a route, or jump ahead.

A route here leads through waypoint A, then B, then the exit.

- ``add_agent(..., first_target=B)`` joins the route at B and skips A.
- ``agent.update_navigation(first_target=exit_)`` jumps to another target of
  the agent's current route while it walks.
- ``agent.current_target`` tells where an agent heads now.

Run: python first_target.py
"""

import pathlib

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 20, 10), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.Hdf5TrajectoryWriter(
        output_file=pathlib.Path("first_target.h5")
    ),
)
waypoint_a = simulation.add_target(
    jps.Waypoint([(jps.circle_to_polygon(center=(6, 8), radius=1), room)]),
    name="A",
)
waypoint_b = simulation.add_target(
    jps.Waypoint([(jps.circle_to_polygon(center=(12, 2), radius=1), room)]),
    name="B",
)
exit_ = simulation.add_target(
    jps.Exit([(shapely.box(19, 4, 20, 6), room)]), name="exit"
)
route = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint_a),
        jps.FixedTransition(waypoint_a, waypoint_b),
        jps.FixedTransition(waypoint_b, exit_),
    ]
)

# [recipe-start]
whole_route = simulation.add_agent(room.at(1, 5), route=route)
from_b = simulation.add_agent(
    room.at(1, 3), route=route, first_target=waypoint_b
)
jumper = simulation.add_agent(room.at(1, 7), route=route)
for name, agent in [("whole_route", whole_route), ("from_b", from_b)]:
    print(f"{name} heads for {agent.current_target.name}")
# [recipe-end]

with simulation:
    simulation.iterate(200)  # 2 s
    jumper.update_navigation(first_target=exit_)
    print(f"jumper now heads for {jumper.current_target.name}")

    while simulation.agent_count() > 0 and simulation.iteration_count() < 10000:
        simulation.iterate()
        for record in simulation.reached_targets():
            print(
                f"t = {record.time:4.1f} s: agent {record.agent_id} "
                f"reached {record.target.name}"
            )
