# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to load a walkable area from a WKT file.

WKT (well-known text) is a plain text format for polygons, and
``scripts/dxf2wkt.py`` converts DXF drawings into it. JuPedSim does not
read WKT itself: shapely reads the file, and the resulting polygon goes to
``GeometryBuilder`` like any other. The file ``t_shaped_room.wkt`` next to
this script holds a ``GEOMETRYCOLLECTION``; its parts are joined into one
polygon.

Run: python from_wkt.py
"""

import pathlib

import jupedsim as jps
import shapely

# [recipe-start]
wkt_file = pathlib.Path(__file__).parent / "t_shaped_room.wkt"
collection = shapely.from_wkt(wkt_file.read_text())
walkable_area = shapely.union_all(shapely.get_parts(collection))
print(
    f"Loaded {wkt_file.name}: {walkable_area.area:.0f} m², {walkable_area.bounds}"
)

geo_builder = jps.GeometryBuilder()
region = geo_builder.add_region(polygon=walkable_area, height=0.0)
# [recipe-end]

simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("from_wkt.sqlite")
    ),
)
# The stem of the T, at the bottom, is the exit.
exit_ = simulation.add_target(jps.Exit([(shapely.box(-2, 0, 2, 1), region)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
positions = jps.distribute_by_number(
    polygon=shapely.box(-10, 6, 10, 10),
    number_of_agents=30,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    simulation.add_agent(region.at(*position), route=route)

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 5000:
        simulation.iterate()
    print(
        f"t = {simulation.elapsed_time():.1f} s: "
        f"{simulation.agent_count()} agents still inside"
    )
