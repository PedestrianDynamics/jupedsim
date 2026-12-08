---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Geometry

The geometry defines the walkable area for the agents. It is built once
before the simulation and cannot be modified afterwards anymore. It consists
of flat **regions** (e.g. floors) and you can connect regions to simulate
stairs/ramps.

Here is a simple example of a building with two rooms on the ground floor, an
upper floor and a stair connecting the floors.

```{code-cell} python
:tags: [remove-input]

import jupedsim as jps
import shapely
from jupedsim.internal.notebook_utils import plot_surface

rooms = shapely.box(0, 0, 16, 8)
wall = shapely.box(7.9, 0, 8.1, 3.5).union(shapely.box(7.9, 4.5, 8.1, 8))
pillar = shapely.box(3.6, 3.6, 4.4, 4.4)
stairwell = shapely.box(9, 6.5, 14, 8)

geo_builder = jps.GeometryBuilder()
ground = geo_builder.add_region(
    polygon=rooms.difference(wall).difference(pillar).difference(stairwell),
    height=0.0,
)
upper = geo_builder.add_region(
    polygon=rooms.difference(stairwell), height=3.0
)
geo_builder.connect_regions(
    from_region=ground,
    from_edge=((9, 6.5), (9, 8)),
    to_region=upper,
    to_edge=((14, 6.5), (14, 8)),
)
plot_surface(geo_builder.build());
```

## Pages in this section

| Page | What it covers | Read it if |
|---|---|---|
| {doc}`regions` | `GeometryBuilder`, polygons, obstacles and walls, rules for a region, floors at different heights, region handles | you build your first geometry |
| {doc}`connecting_regions` | Stairs and ramps, flat connectors, rules for the whole geometries | you need more than one level |
| {doc}`locations` | A region and a point in it; where agents, targets and queries use locations | you place agents or targets |
| {doc}`from_files` | Floor plans from WKT, DXF and GIS data, units, coordinates far from the origin, cleaning up polygons | your floor plan comes from CAD or GIS |

You can find short scripts for single tasks in the corresponding {doc}`Cookbook section </cookbook/geometry>`.

```{toctree}
:hidden:
:maxdepth: 1

regions
connecting_regions
locations
from_files
```
