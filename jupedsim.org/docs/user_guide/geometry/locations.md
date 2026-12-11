---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Locations

A location is a place on the geometry: a region together with a point
`(x, y)` in it. Agents, targets and queries refer to places by locations.
This page shows how to get a location from a region, what it contains and
where the API uses locations.

The examples use the building of {doc}`connecting_regions`: a ground floor,
an upper floor 3 m above it, and stairs between them.

```{code-cell} python
:tags: [hide-input]

import jupedsim as jps
import shapely

rooms = shapely.box(0, 0, 16, 8)
wall = shapely.box(7.9, 0, 8.1, 3.5).union(shapely.box(7.9, 4.5, 8.1, 8))
pillar = shapely.box(3.6, 3.6, 4.4, 4.4)
stairwell = shapely.box(9, 6.5, 14, 8)

geo_builder = jps.GeometryBuilder()
ground = geo_builder.add_region(
    polygon=rooms.difference(wall).difference(pillar).difference(stairwell),
    height=0.0,
    name="ground floor",
)
upper = geo_builder.add_region(
    polygon=rooms.difference(stairwell), height=3.0, name="upper floor"
)
stairs = geo_builder.connect_regions(
    from_region=ground,
    from_edge=((9, 6.5), (9, 8)),
    to_region=upper,
    to_edge=((14, 6.5), (14, 8)),
    name="stairs",
)
geometry = geo_builder.build()
```

## Locations from regions

{meth}`Region.at(x, y) <jupedsim.Region.at>` returns the
{class}`~jupedsim.Location` of the point `(x, y)` in the region. The same
`(x, y)` on the two floors gives two locations:

```{code-cell} python
print(ground.at(2, 6), upper.at(2, 6))
```

`at()` raises an error if the point lies outside the region. (A point on its
boundary counts as inside.) A point in the stairwell is not on the ground
floor:

```{code-cell} python
try:
    ground.at(11.5, 7.25)
except jps.SimulationError as error:
    print(error)
```

## Properties of a location

A location has these properties:

- `region`: the region handle, `region_id`: the region id
- `x`, `y` and `xy`: the point
- `z`: the height on the surface

On the stairs, the height lies between those of the floors:

```{code-cell} python
on_stairs = stairs.at(11.5, 7.25)
print(on_stairs.region, f"xy={on_stairs.xy}", f"z={on_stairs.z}")
```

```{note}
As the geometry is static, so is a `Location` derived from it. In contrast,
{attr}`Agent.location <jupedsim.Agent.location>` is the agent's place at the
moment it was read. It typically changes each iteration of the simulation.
```


## Where locations are used

- {meth}`~jupedsim.Simulation.add_agent` takes the start location of an
  agent; a steered agent gets a location to walk to.
- {attr}`Agent.location <jupedsim.Agent.location>` is the current location of
  an agent.
- Targets take their areas as pairs of polygon and region:
  `jps.Exit([(shapely.box(15.5, 3, 16, 5), ground)])` defines an exit on the
  ground floor.
- Queries such as {meth}`~jupedsim.Simulation.agents_in_range` and
  {meth}`~jupedsim.Simulation.travel_time` take a location.

Agents are explained in {doc}`/user_guide/agents/index`, targets in
{doc}`/user_guide/routing/index`.
