---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Regions

A region is a flat polygon at a certain height. Complex geometries are
built by connecting regions. Therefore regions form the basis of each
geometry.

In this chapter you will learn:
- how to build a geometry with the `GeometryBuilder`
- how to define a region
- what rules a region must fulfill
- how you can refer to regions in *JuPedSim*


```{code-cell} python
import jupedsim as jps
import shapely
from jupedsim.internal.notebook_utils import plot_geometry
```

## The GeometryBuilder

Geometries are built using a {class}`~jupedsim.GeometryBuilder` object: add
regions with {meth}`~jupedsim.GeometryBuilder.add_region` and connect them
(see {doc}`connecting_regions`). Finally call {meth}`~jupedsim.GeometryBuilder.build`
which returns the {class}`~jupedsim.Geometry` for the simulation. A builder builds
one geometry; after `build()`, it cannot be used anymore.

## Adding a region

A region is a single polygon at a certain height. You can define it as a
{class}`shapely polygon <shapely.Polygon>`, or as a list of boundary points with
an optional list of holes:

```python
geo_builder = jps.GeometryBuilder()
geo_builder.add_region(polygon=shapely.box(0, 0, 8, 8), height=0.0)
# or
geo_builder.add_region(boundary=[(0, 0), (8, 0), (8, 8), (0, 8)], height=0.0)
```

Both calls add the same region.

```{note}
In the list of boundary points, the first point may be repeated at the end
or left out.
```

A region can get a `name`, which must be unique within the geometry. If provided,
it will be shown in error messages and you can look up the region up using it, see
{ref}`Region handles`:

```python
geo_builder.add_region(
    polygon=shapely.box(0, 0, 8, 8), height=0.0, name="ground floor"
)
```

To create complex polygons, it is convenient to use shapely functions to do
so as the following sections will show. The `ground_floor()` helper below
builds a geometry with a single region from a polygon.

```{code-cell} python
def ground_floor(polygon):
    geo_builder = jps.GeometryBuilder()
    geo_builder.add_region(polygon=polygon, height=0.0, name="ground floor")
    return geo_builder.build()

left_room = shapely.box(0, 0, 8, 8)
plot_geometry(ground_floor(left_room));
```

## Joining polygons

You can extend a polygon by using `shapely.union_all`. Here we will add a
second room to the right. We will add the wall between the rooms below.
(Obviously, here we could have just defined a larger box right from the start.)

```{code-cell} python
right_room = shapely.box(8, 0, 16, 8)
rooms = shapely.union_all([left_room, right_room])
plot_geometry(ground_floor(rooms));
```

```{warning}
The polygons to join must share an edge or overlap, otherwise the union is a
`MultiPolygon` of two parts, which does not form a region. See
{ref}`what-build-checks`.
```

## Obstacles

Obstacles are areas the agents walk around like inside walls, pillars, furniture.
You can use shapely's `difference` to cut them out of the polygon. An obstacle that
touches the boundary adds to the boundary; an obstacle inside the polygon becomes a
**hole**.

Here two walls of 20 cm define a door of 1 m between the two rooms, and a pillar
is added to the left room:

```{code-cell} python
wall = shapely.box(7.9, 0, 8.1, 3.5).union(shapely.box(7.9, 4.5, 8.1, 8))
pillar = shapely.box(3.6, 3.6, 4.4, 4.4)
floor = rooms.difference(wall).difference(pillar)
plot_geometry(ground_floor(floor));
```

```{important}
- **Walls have a thickness.** A wall cannot be a line, it must have an area.
- **An obstacle must not split the region.** If it does, the result of
  `difference` has two parts and is no longer one polygon.
```

See also: {ref}`Build a walkable area with obstacles`.

## Walls

Every edge of the boundary and of the holes is a wall. Agents cannot cross
walls, and the pedestrian models keep agents at a distance from them. As a
consequence, {meth}`~jupedsim.Simulation.add_agent` rejects an agent that
overlaps a wall.

```{important}
Make sure to create corridors or doors that are wide enough. Otherwise,
agents can get stuck or cannot even enter those areas; see
{ref}`narrow-passages-close`.
```

## Regions at different heights

Regions at the same height must not touch. Typically you define a building
with several levels has one region per floor, each at its own `height`.
Regions above each other may overlap, but they need a headroom of at least
1.5 m where they do. To allow agents to walk from one floor to another, you
need to {doc}`connect the regions <connecting_regions>`.

## Rules for a region

{meth}`~jupedsim.GeometryBuilder.add_region` rejects a region if

- a ring (the boundary or a hole) has fewer than three distinct points or
  intersects itself
- a hole does not lie strictly inside the boundary
- two holes overlap or touch
- walls of the region come closer than 2.5 cm to each other
- a coordinate or the height is not finite or larger than 100 km in
  magnitude
- the region overlaps or touches another region at the same height, or lies
  less than 1.5 m above or below another region where they overlap

A rejected region is not added, and the builder can still be used afterwards.
Please note that you can create valid shapely polygons that get rejected in
*JuPedSim*. A small circle made with `buffer` and its default of 16 segments
per quarter circle is such a case:

```{code-cell} python
round_pillar = shapely.Point(4, 4).buffer(0.2)
try:
    jps.GeometryBuilder().add_region(
        polygon=left_room.difference(round_pillar), height=0.0
    )
except jps.SimulationError as error:
    print(error)
```

Fewer segments, for example `buffer(0.2, quad_segs=4)`, avoid this.
{doc}`from_files` shows how to clean up polygons from other sources.

## Region handles

{meth}`~jupedsim.GeometryBuilder.add_region` returns a
{class}`~jupedsim.Region`: a handle to the region. Internally, it has
a numeric `id` and the region's `name` if provided:

```{code-cell} python
geo_builder = jps.GeometryBuilder()
ground = geo_builder.add_region(polygon=floor, height=0.0, name="ground floor")
geometry = geo_builder.build()
print(ground)
```

Handles are equal if they refer to the same region, and you use them
to refer to a region throughout the API. You can loolk up a region by
its id or name, and list all of them:

```{code-cell} python
print(geometry.region("ground floor"), geometry.region(ground.id))
print(geometry.regions())
```

A region's {meth}`~jupedsim.Region.polygon` returns the polygon as given in
its definition. You can convert it back into a shapely polygon:

```{code-cell} python
shapely.from_wkt(ground.polygon().as_wkt())
```

```{important}
You cannot use region handles inside the *JuPedSim* API (e.g. to get
the {doc}`location <locations>` for adding an agent) before the geometry has
been built via {meth}`~jupedsim.GeometryBuilder.build`. Beforehand, they can
only be passed back to the builder, e.g. to
{meth}`~jupedsim.GeometryBuilder.connect_regions`.
```
