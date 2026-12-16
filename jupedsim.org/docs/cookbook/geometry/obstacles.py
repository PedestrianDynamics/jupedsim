# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to build a walkable area with shapely, including obstacles.

Two rooms and a corridor are joined with ``union``; a pillar is cut out with
``difference`` and becomes a hole of the region. Any shapely polygon, or a
list of points with ``holes``, can be a region.

Run: python obstacles.py
"""

import pathlib

import jupedsim as jps
import shapely

# [recipe-start]
left_room = shapely.box(0, 0, 10, 10)
right_room = shapely.box(15, 0, 25, 10)
corridor = shapely.box(10, 4, 15, 6)
pillar = shapely.box(5, 6, 6.5, 7.5)
walkable_area = shapely.union_all([left_room, corridor, right_room]).difference(
    pillar
)

geo_builder = jps.GeometryBuilder()
region = geo_builder.add_region(polygon=walkable_area, height=0.0)
# The same region from point lists:
# geo_builder.add_region(
#     boundary=[(0, 0), ...], holes=[[(5, 6), ...]], height=0.0
# )
# [recipe-end]

simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("obstacles.sqlite")
    ),
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(24, 4, 25, 6), region)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
for x, y in [(1, 2), (1, 5), (1, 8), (2, 3), (2, 7)]:
    simulation.add_agent(region.at(x, y), route=route)

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 5000:
        simulation.iterate()
    print(
        f"t = {simulation.elapsed_time():.1f} s: "
        f"{simulation.agent_count()} agents still inside"
    )
