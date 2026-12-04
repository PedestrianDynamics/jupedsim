---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

# Geometry

The geometry is the area the agents can walk on. *JuPedSim* builds it from
**regions**: flat polygons at a height, such as the floors of a building, and
**connectors** such as stairs and ramps that join them. Together they form one
walkable surface. Agents cannot leave it.

This page builds one geometry step by step: two rooms, a wall with a door, a
pillar, and an upper floor reached by a stair. For short solutions to single
tasks, see the {doc}`geometry recipes </cookbook/geometry>`.

```{code-cell} python
import jupedsim as jps
import shapely
from jupedsim.internal.notebook_utils import plot_geometry
```

## Regions

A {class}`~jupedsim.GeometryBuilder` collects the regions; its
{meth}`~jupedsim.GeometryBuilder.build` creates the
{class}`~jupedsim.Geometry` that is passed to {class}`~jupedsim.Simulation`.
A region is one shapely polygon, or a list of boundary points with optional
holes, at a height. `ground_floor()` builds a geometry with a single region;
the next sections change only its polygon:

```{code-cell} python
def ground_floor(polygon):
    geo_builder = jps.GeometryBuilder()
    geo_builder.add_region(polygon=polygon, height=0.0, name="ground floor")
    return geo_builder.build()


left_room = shapely.box(0, 0, 8, 8)
plot_geometry(ground_floor(left_room));
```

After `build()`, the builder is used up, so each geometry needs a new builder.

## Joining polygons

A region is exactly one polygon. Floor plans often come as several polygons,
for example one per room. `union_all` joins them into one:

```{code-cell} python
right_room = shapely.box(8, 0, 16, 8)
rooms = shapely.union_all([left_room, right_room])
plot_geometry(ground_floor(rooms));
```

The same applies to a WKT file, which often holds a `GEOMETRYCOLLECTION` of
several polygons:

```{code-cell} python
wkt = """GEOMETRYCOLLECTION (
    POLYGON ((0 0, 8 0, 8 8, 0 8, 0 0)),
    POLYGON ((8 0, 16 0, 16 8, 8 8, 8 0)))"""
walkable_area = shapely.union_all(shapely.get_parts(shapely.from_wkt(wkt)))
walkable_area.equals(rooms)
```

Recipe: {ref}`Load a walkable area from a WKT file`.

## Obstacles

Obstacles are areas the agents walk around. An obstacle that touches the
boundary is cut from it; an obstacle inside becomes a **hole** of the
polygon. Shapely's `difference` does both. Here a wall with a door of 1 m
separates the rooms, and a pillar stands in the left room:

```{code-cell} python
wall = shapely.box(7.9, 0, 8.1, 3.5).union(shapely.box(7.9, 4.5, 8.1, 8))
pillar = shapely.box(3.6, 3.6, 4.4, 4.4)
floor = rooms.difference(wall).difference(pillar)
plot_geometry(ground_floor(floor));
```

An obstacle must not split the region into two parts: the result of
`difference` is then no longer one polygon. A narrow passage between obstacles
can be closed for the routing although it is open in the geometry; see
{ref}`narrow-passages-close`.

Recipe: {ref}`Build a walkable area with obstacles`.

## Requirements for regions

{meth}`~jupedsim.GeometryBuilder.add_region` rejects a region if

- a ring (the boundary or a hole) has fewer than three points or intersects
  itself,
- a hole does not lie strictly inside the boundary, or two holes overlap or
  touch,
- walls of the region come closer than 2.5 cm to each other, or
- a coordinate or the height is not finite or larger than 100 km in magnitude.

The 2.5 cm rule catches polygons from shapely operations with many short
edges. A small circle made with `buffer` and its default 16 segments per
quarter is such a case:

```{code-cell} python
try:
    jps.GeometryBuilder().add_region(
        polygon=left_room.difference(shapely.Point(4, 4).buffer(0.2)),
        height=0.0,
    )
except jps.SimulationError as error:
    print(error)
```

Fewer segments, for example `buffer(0.2, quad_segs=4)`, or
`shapely.simplify(polygon, 0.025)` avoid this. Coordinates from georeferenced
data can be too large; move such a geometry close to the origin first, for
example with `shapely.affinity.translate`.

## Several floors

Every floor is a region at its own height.
{meth}`~jupedsim.GeometryBuilder.connect_regions` joins an edge of one region to
an edge of another; the connector between the two edges is the stair, a region
of its own. Here an upper floor 3 m higher covers both rooms. A stair, 1.5 m
wide, runs along the north wall of the right room. Its stairwell is cut from
both floors, and the stair joins the west edge of the stairwell on the ground
floor to its east edge on the upper floor:

```{code-cell} python
stairwell = shapely.box(9, 6.5, 14, 8)

geo_builder = jps.GeometryBuilder()
ground = geo_builder.add_region(
    polygon=floor.difference(stairwell), height=0.0, name="ground floor"
)
upper = geo_builder.add_region(
    polygon=rooms.difference(stairwell), height=3.0, name="upper floor"
)
stair = geo_builder.connect_regions(
    from_region=ground,
    from_edge=((9, 6.5), (9, 8)),
    to_region=upper,
    to_edge=((14, 6.5), (14, 8)),
    name="stair",
)
geometry = geo_builder.build()
```

{meth}`~jupedsim.GeometryBuilder.add_region` and
{meth}`~jupedsim.GeometryBuilder.connect_regions` return handles to the
regions. Agents and targets name the region they are in: `ground.at(2, 6)` is
a location on the ground floor, `upper.at(2, 6)` the location above it on the
upper floor; see {doc}`routing`.

Seen from above, the floors would cover each other; `plot_surface()` draws the
walkable surface of the geometry in 3D, from its triangles:

```{code-cell} python
:tags: [hide-input]

import collections

import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


def plot_surface(geometry, path=None, exit_area=None, height=0.0):
    vertices = np.array(geometry.vertices())
    triangles = np.array(geometry.triangles())
    region_ids = np.array(geometry.region_id_per_face())
    fig = plt.figure(figsize=(8, 5))
    ax = fig.add_subplot(projection="3d")
    for region in geometry.regions():
        faces = triangles[region_ids == region.id]
        is_stair = region.name == "stair"
        ax.add_collection3d(
            Poly3DCollection(
                vertices[faces],
                facecolors="C3" if is_stair else "C0",
                edgecolors="none",
                alpha=0.35 if is_stair else 0.08,
            )
        )
        # Edges of only one triangle of the region are its outline.
        edges = collections.Counter(
            tuple(sorted(edge))
            for face in faces
            for edge in ((face[0], face[1]), (face[1], face[2]), (face[2], face[0]))
        )
        for edge, count in edges.items():
            if count == 1:
                ax.plot(*vertices[list(edge)].T, color="0.35", lw=0.8)
    if exit_area is not None:
        x, y = exit_area.exterior.xy
        ax.plot(x, y, np.full(len(x), height), color="C1", lw=1.5)
    if path is not None:
        ax.plot(*np.array(path).T, color="C1", lw=1.8)
    ax.set_box_aspect((16, 8, 3))
    ax.view_init(elev=28, azim=-62)
    ax.grid(False)
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.pane.set_visible(False)
    ax.set_xlabel("x / m")
    ax.set_ylabel("y / m")
    ax.set_zlabel("z / m")
    return ax


plot_surface(geometry);
```

The rules for several regions:

- An edge to connect must be an edge of the region: of its boundary or of one
  of its holes. The stairwell here touches the wall, so its edges are part of
  the boundary.
- The two edges of a connector at different heights must be parallel, and the
  connector must not be too steep to walk. This stair rises 3 m over 5 m,
  about 30° like a common stair.
- Regions at the same height must neither overlap nor touch; join them into
  one polygon instead. Regions above each other must be at least 1.5 m apart
  in height where they overlap.
- {meth}`~jupedsim.GeometryBuilder.build` checks that all regions form one
  connected surface and that no connector passes through another region.

Recipe: {ref}`Join two floors with a stair`.

## Walking on the surface

Agents walk across regions and connectors without further setup. This agent
starts on the upper floor, above the left room, and leaves the building
through a door in the east wall of the ground floor:

```{code-cell} python
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=geometry
)
exit_area = shapely.box(15.5, 3, 16, 5)
exit_ = simulation.add_target(jps.Exit([(exit_area, ground)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
agent = simulation.add_agent(upper.at(2, 6), route=route)

path = []
while simulation.agent_count() > 0 and simulation.iteration_count() < 6000:
    location = agent.location
    path.append((location.x, location.y, location.z))
    simulation.iterate()
```

Every location has a height `z` and the region it lies in. The agent walks
along the upper floor to the stair, goes down and crosses the right room to
the exit:

```{code-cell} python
:tags: [hide-input]

plot_surface(geometry, path=path, exit_area=exit_area);
```
