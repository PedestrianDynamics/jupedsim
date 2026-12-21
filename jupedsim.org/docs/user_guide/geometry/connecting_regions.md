---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Connecting Regions

{doc}`Regions <regions>` are joined by connectors. They can represent stairs
or ramps between floors, but also a flat connector between regions at the same
height. This page adds an upper floor and stairs to the ground floor of
{doc}`regions`, explains what {meth}`~jupedsim.GeometryBuilder.build` checks,
and lets an agent walk down the stairs.

```{code-cell} python
import jupedsim as jps
import shapely
from jupedsim.internal.notebook_utils import plot_surface

rooms = shapely.box(0, 0, 16, 8)
wall = shapely.box(7.9, 0, 8.1, 3.5).union(shapely.box(7.9, 4.5, 8.1, 8))
pillar = shapely.box(3.6, 3.6, 4.4, 4.4)
floor = rooms.difference(wall).difference(pillar)
```

## Stairs and Ramps

{meth}`~jupedsim.GeometryBuilder.connect_regions` joins an edge of one region
to an edge of another. If the connected regions are at different heights, the
connector is an inclined plane.

```{important}
*JuPedSim* does not know what a connector represents. Therefore it does not
know about stairs or ramps. Agents do not slow down on a connector:
they keep their desired speed, which is horizontal. To realistically simulate
agent movement on stairs, you need to lower the desired speed while an agent is
on the corresponding connector. See the recipe
{ref}`Join Two Floors with a Stair`.
```

As an example, we define an upper floor 3 m above the ground floor. Both
floors get connected with 1.5 m wide stairs. The staircase needs to be cut out
of both floors, so that the ground floor has an edge where the stairs begin, and
the upper floor one where they end.

```{code-cell} python
stairwell = shapely.box(9, 6.5, 14, 8)

geo_builder = jps.GeometryBuilder()
ground = geo_builder.add_region(
    polygon=floor.difference(stairwell), height=0.0, name="ground floor"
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
plot_surface(geometry);
```

A connector is a region as well. Consequently,
{meth}`~jupedsim.GeometryBuilder.connect_regions` returns a handle to it.
The polygon of a connector's handle is its outline seen from above.

Recipe: {ref}`Join Two Floors with a Stair`.

## Rules for a Connector

{meth}`~jupedsim.GeometryBuilder.connect_regions` rejects a connector if

- an edge is not an edge of its region, that is, its two points are not two
  neighboring corners of the boundary or of a hole
- the edge is already used in a connector
- one of the regions is a connector itself: connectors join floors, not
  other connectors, even if the connector is flat
- for regions at different heights: the two edges are not parallel
- the connector would run under or over one of the two regions, e.g. stairs
  that lead through the ceiling
- the two edges are less than 2.5 cm apart
- the connector is steeper than 50°

```{important}
The edges of a connector must be whole edges. You cannot use a subsection
of a longer wall as an edge for a connector.
```

## Defining Landings and Turning Stairs

As you cannot use a connector region when connecting regions, you have to
add the landing area separately via `add_region` and define connectors from
each floor to the landing area. The recipe {ref}`Join Two Floors with a Stair`
builds U-shaped stairs this way.

## Connectors at the Same Height

You can connect regions at the same height. Such a connector is flat, and its
two edges need not be parallel. Nevertheless it might be better to create the whole flat
area as a single polygon than defining them separately and connecting them.

(what-build-checks)=
## Geometry Validation

{meth}`~jupedsim.GeometryBuilder.build` checks the geometry as a whole:

- all regions form one connected surface. E.g. there is no region that is
  not connected to another one.
- no two vertices of different regions are closer than 2.5 cm.
- no connector passes through another region, for example stairs through
  the floor above them.

```{note}
A failed `build()` leaves the builder unchanged. You can fix the error and
safely call `build()` again. It is not possible to remove a region from the
builder. In order to fix such an error, you need to start over again with a
new builder object.
```

(walking-between-floors)=
## Example of Walking between Floors

While {doc}`agents </user_guide/agents/index>`,
{doc}`targets and routes </user_guide/routing/index>` are explained later, here is
an example of an agent walking from the upper floor to an exit on the ground
floor using the stairs:

```{code-cell} python
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=geometry
)
exit_area = shapely.box(15.5, 3, 16, 5)
exit_target = simulation.add_target(jps.Exit([(exit_area, ground)]))
route_to_exit = simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, exit_target)]
)
agent = simulation.add_agent(upper.at(2, 6), route=route_to_exit)

path = []
while simulation.agent_count() > 0 and simulation.iteration_count() < 6000:
    path.append((agent.location.x, agent.location.y, agent.location.z))
    simulation.iterate()

plot_surface(geometry, paths=[path]);
```
