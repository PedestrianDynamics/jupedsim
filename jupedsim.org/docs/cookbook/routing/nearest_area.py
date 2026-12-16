# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: a target with several areas, of which agents take the nearest.

A waypoint or an exit can have more than one area. Agents walk to the area
they reach soonest. This one exit has a door on the west and a door on the
east side: agents on the left use the west door, the others the east door.

Run: python nearest_area.py
"""

import pathlib

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 20, 10), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("nearest_area.sqlite")
    ),
)
# [recipe-start]
west_door = shapely.box(0, 4, 1, 6)
east_door = shapely.box(19, 4, 20, 6)
exit_ = simulation.add_target(jps.Exit([(west_door, room), (east_door, room)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
# [recipe-end]
for x in (4, 7, 13, 16):
    simulation.add_agent(room.at(x, 5), route=route)

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 5000:
        simulation.iterate()
        for record in simulation.reached_targets():
            door = "west" if record.location.x < 10 else "east"
            print(
                f"t = {record.time:4.1f} s: agent {record.agent_id} at {door}"
            )
