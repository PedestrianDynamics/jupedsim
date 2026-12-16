# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to send each agent to the exit that fewest agents head for.

``LeastTargetedTransition`` decides when an agent joins the route: it picks
the target with the fewest agents walking to it at that moment. All agents
start close to the east exit, yet they split evenly over both exits.

Run: python least_targeted.py
"""

import collections
import pathlib

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 10, 10), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("least_targeted.sqlite")
    ),
)
east = simulation.add_target(
    jps.Exit([(shapely.box(9, 4, 10, 6), room)]), name="east"
)
west = simulation.add_target(
    jps.Exit([(shapely.box(0, 4, 1, 6), room)]), name="west"
)
# [recipe-start]
route = simulation.add_route(
    [jps.LeastTargetedTransition(jps.AGENT_LOCATION, [east, west])]
)
# [recipe-end]
positions = jps.distribute_by_number(
    polygon=shapely.box(6, 0, 10, 10),
    number_of_agents=12,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    simulation.add_agent(room.at(*position), route=route)

exit_count = collections.Counter()
with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 5000:
        simulation.iterate()
        exit_count.update(r.exit.name for r in simulation.removed_agents())
print(f"Agents per exit: east {exit_count['east']}, west {exit_count['west']}")
