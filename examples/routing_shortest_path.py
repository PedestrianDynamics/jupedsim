# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to compute the shortest path between two points.

``SurfaceMeshShortestPathRoutingEngine`` finds the shortest path over the
walkable area of a geometry, around obstacles and across floors. It keeps
``wall_clearance()`` metres away from walls. It works without a simulation;
direct steering (``steer_to=``) uses the same kind of path.

Run: python examples/routing_shortest_path.py
"""

import math

import jupedsim as jps
import shapely

walkable_area = shapely.box(0, 0, 20, 10).difference(shapely.box(8, 0, 10, 7))
geo_builder = jps.GeometryBuilder()
geo_builder.add_region(polygon=walkable_area, height=0.0)
geometry = geo_builder.build()

engine = jps.SurfaceMeshShortestPathRoutingEngine(geometry)
start, goal = (2.0, 2.0, 0.0), (18.0, 2.0, 0.0)
print(f"Wall clearance: {engine.wall_clearance()} m")
print(f"Is (9, 2) walkable? {engine.is_valid_location((9.0, 2.0, 0.0))}")

path = engine.get_shortest_path(start, goal)
length = sum(math.dist(a, b) for a, b in zip(path, path[1:]))
print(f"Path with {len(path)} points, {length:.1f} m long:")
for x, y, z in path:
    print(f"  ({x:.1f}, {y:.1f}, {z:.1f})")
