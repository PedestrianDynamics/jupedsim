---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Floor plans from files

*JuPedSim* reads no geometry files. It takes shapely polygons, or lists of
points, so any library that produces shapely geometries can supply a floor
plan. This page shows common sources, and best practices before they become
regions: fix the units, move them close to the origin, clean up gaps and
fix short edges.

A file oftentimes describes one floor, without heights. Each floor becomes
a region with the height you provide for it. Afterwards
{doc}`connect the regions <connecting_regions>`.

```{code-cell} python
import jupedsim as jps
import shapely
```

## WKT

WKT (well-known text) is a plain text format for geometries and shapely
reads it directly. A floor plan in WKT is often a `GEOMETRYCOLLECTION` of
several polygons. You can use `union_all` joins its parts into the one
polygon:

```{code-cell} python
wkt = """GEOMETRYCOLLECTION (
    POLYGON ((0 0, 8 0, 8 8, 0 8, 0 0)),
    POLYGON ((8 0, 16 0, 16 8, 8 8, 8 0)))"""
walkable_area = shapely.union_all(shapely.get_parts(shapely.from_wkt(wkt)))
walkable_area
```

See also: {ref}`Load a walkable area from a WKT file`.

## DXF

DXF files are produced by CAD programs. *JuPedSim* cannot use them directly. not read them, but
a library such as [ezdxf](https://ezdxf.mozman.at) does: its closed
polylines can be turned into shapely polygons.

The script `scripts/dxf2wkt.py` in the
[*JuPedSim* repository](https://github.com/PedestrianDynamics/jupedsim/tree/master/scripts)
is an example using [ezdxf](https://ezdxf.mozman.at) to convert the drawing
of a single floor into WKT. A conversion of several floors with their heights
does not exist. You can add each floor as a region of its own with its `height`,
see {ref}`Regions at different heights`. `scripts/dxf2wkt.py` is not part of
the `jupedsim` package.

## GIS data

GeoJSON files, shapefiles and other GIS formats can be read with
[GeoPandas](https://geopandas.org); its `geometry` column holds shapely
geometries. Please note:

- The coordinates must be in metres. Data in longitude and latitude has to
  be projected first, for example with `GeoDataFrame.to_crs` into a UTM zone.
- Projected coordinates are large, see the next section.

## Units and coordinates

All coordinates are in metres. Drawings are often in millimetres or
centimetres. You can e.g. use `shapely.affinity.scale` to convert them:

```python
# mm to m: divide every coordinate by 1000; origin=(0, 0) keeps the
# coordinate system
polygon = shapely.affinity.scale(polygon, 0.001, 0.001, origin=(0, 0))
```

{meth}`~jupedsim.GeometryBuilder.add_region` accepts coordinates up to
100 km in magnitude, because geometric computations with larger coordinates
lose precision. Georeferenced data typically exceeds that. Move such a
geometry close to the origin first:

```{code-cell} python
georeferenced = shapely.box(350_000, 5_600_000, 350_016, 5_600_008)
try:
    jps.GeometryBuilder().add_region(polygon=georeferenced, height=0.0)
except jps.SimulationError as error:
    print(error)

min_x, min_y, _, _ = georeferenced.bounds
local = shapely.affinity.translate(georeferenced, -min_x, -min_y)
local.bounds
```

## Cleaning up polygons

Sometimes you receive polygons that do not fit together exactly. Three typical
examples and how one might fix those are shown below:

1. **Gaps between parts.** E.g. two rooms drawn 1 mm apart form a
   `MultiPolygon` using shapely's `union_all()`, which `add_region` does
   not accept. You can try growing the parts by a small distance and
   shrinking the result again to close such gaps. `join_style="mitre"`
   keeps the corners sharp, so that no short edges appear:

```{code-cell} python
left = shapely.box(0, 0, 8, 8)
right = shapely.box(8.001, 0, 16, 8)
print(shapely.union_all([left, right]).geom_type)

closed = (
    shapely.union_all([left, right])
    .buffer(0.01, join_style="mitre")
    .buffer(-0.01, join_style="mitre")
)
print(closed.geom_type)
```

2. **Short edges.** Walls of a region must be at least 2.5 cm apart, see
   {doc}`regions`. Oftentimes you find curves made of many short segments
   (like round pillars) which break this rule. `shapely.simplify` with a
   tolerance of 2.5 cm removes corners that change the shape by less than that.
   Please note that this does not always work.

```{code-cell} python
room = shapely.box(0, 0, 8, 8).difference(shapely.Point(4, 4).buffer(0.2))
simplified = shapely.simplify(room, 0.025)
print(len(room.interiors[0].coords), "->", len(simplified.interiors[0].coords))
jps.GeometryBuilder().add_region(polygon=simplified, height=0.0);
```

3. **Invalid polygons.** If shapely reports a polygon as invalid,
   `shapely.is_valid_reason` shows you the cause. `shapely.make_valid` can
   repair many of them, but the result might still not be a valid region,
   as it can split a polygon into parts.
