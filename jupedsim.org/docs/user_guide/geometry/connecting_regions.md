---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Connecting regions

{doc}`Regions <regions>` are joined by connectors. They can represent stairs
or ramps between floors, but also a flat connector between regions at the same
height. This page adds an upper floor and a stair to the ground floor of
{doc}`regions`, explains what {meth}`~jupedsim.GeometryBuilder.build` checks,
and lets an agent walk down the stair.

```{code-cell} python
import jupedsim as jps
import shapely
from jupedsim.internal.notebook_utils import plot_surface

rooms = shapely.box(0, 0, 16, 8)
wall = shapely.box(7.9, 0, 8.1, 3.5).union(shapely.box(7.9, 4.5, 8.1, 8))
pillar = shapely.box(3.6, 3.6, 4.4, 4.4)
floor = rooms.difference(wall).difference(pillar)
```

## Stairs and ramps

{meth}`~jupedsim.GeometryBuilder.connect_regions` joins an edge of one region
to an edge of another. If the connected regions are at different heights, the
connector is an inclined plane.

```{note}
*JuPedSim* does not know what a connector represents. Therefore it does not
distinguish e.g. a stair from a ramp.
```

As an example. here we define an upper floor 3 m above the ground floor. Both
floors get connected with 1.5 m wide stairs. The staircase needs to be cut out
of both floors, so that the ground floor has an edge where the stair begins, and
the upper floor one where it ends.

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
plot_surface(geometry);
```

A connector is a region as well. Consequently,
{meth}`~jupedsim.GeometryBuilder.connect_regions` returns a handle to it.
The polygon of a connector's handle is its outline seen from above.

See also: {ref}`Join two floors with a stair`.

## Rules for a connector

{meth}`~jupedsim.GeometryBuilder.connect_regions` rejects a connector if

- an edge is not an edge of its region, that is, its two points are not two
  neighboring corners of the boundary or of a hole
- the edge is already used in a connector
- one of the regions is a connector itself: connectors join floors, not
  other connectors even if the connector is flat,
- for regions at different heights: the two edges are not parallel
- the connector overlaps one of the two regions
- the connector is steeper than 50°

```{important}
The edges of a connector must be whole edges. You cannot use a subsection
of a longer wall as an edge for a connector.
```

## Defining Landings and turning stairs

As you cannot use a connector region when connecting regions, you habe to
add the landing area separately via add_region and define connectors from
each floor to the landing area. The recipe {ref}`Join two floors with a stair`
builds a U-shaped stair this way.

## Connectors at the same height

You can connect regions at the same height. It is flat, and its two edges need
not be parallel. Nevertheless it might be better to create the whole flat
area as a single polygon than defining them separately adnd connecting them.

(what-build-checks)=
## What `build()` checks

{meth}`~jupedsim.GeometryBuilder.build` checks the geometry as a whole:

- all regions form one connected surface. E.g. there is no region that is
  not connected to another one.
- no two vertices of different regions are closer than 2.5 cm.
- no connector passes through another region, for example a stair through
  the floor above it.

```{note}
A failed `build()` leaves the builder unchanged. You can fix the error and
safely call `build()` again. It is not possible to remove a regions from the
builder. In order to fix such an error, you need to start overagain with a
new builder object.
```

(walking-between-floors)=
## Example of walking between floors

While {doc}`agents </user_guide/agents>`,
{doc}`targets and routes </user_guide/routing>` are explained later, here is
an example of an agent walking from the upper floor to an exit on the ground
floor using the stairs:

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
    path.append((agent.location.x, agent.location.y, agent.location.z))
    simulation.iterate()

plot_surface(geometry, paths=[path]);
```
