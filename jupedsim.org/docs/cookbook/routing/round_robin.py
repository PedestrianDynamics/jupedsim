# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to split agents over several exits by fixed ratios.

``RoundRobinTransition`` sends the agents in turn to its targets, in
proportion to their weights. With weights 2 : 1, two of every three agents
take the east exit and one takes the north exit.

Run: python round_robin.py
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
        output_file=pathlib.Path("round_robin.sqlite")
    ),
)
# [recipe-start]
east = simulation.add_target(
    jps.Exit([(shapely.box(9, 4, 10, 6), room)]), name="east"
)
north = simulation.add_target(
    jps.Exit([(shapely.box(4, 9, 6, 10), room)]), name="north"
)
route = simulation.add_route(
    [jps.RoundRobinTransition(jps.AGENT_LOCATION, {east: 2, north: 1})]
)
# [recipe-end]
positions = jps.distribute_by_number(
    polygon=shapely.box(0, 0, 4, 4),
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
print(
    f"Agents per exit: east {exit_count['east']}, north {exit_count['north']}"
)
