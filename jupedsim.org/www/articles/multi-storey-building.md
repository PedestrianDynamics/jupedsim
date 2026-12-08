---
date: "2026-12-05"
author: "JuPedSim team"
description: "How a seven-level office building with a double stair core is built from regions and stair connectors in JuPedSim 2.0, and how 300 occupants walk down it."
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# A multi-storey building in JuPedSim 2.0

In JuPedSim 1.x, the walkable area was one polygon in the plane. JuPedSim 2.0
builds it from flat regions at given heights, joined by inclined connectors
such as stairs and ramps. In this article, we show this with one building: an
office building with seven levels and one double stair core. We describe how
its geometry is put together, how agents walk down to the ground floor, and
what one evacuation of 300 occupants looks like.

```{note}
The multi-storey geometry is part of the upcoming JuPedSim 2.0 and available
on the `master` branch today. It is not in the 1.x releases.
```

<div class="yt-facade" style="position:relative; aspect-ratio:16/9; margin:1.5rem 0;">
<button type="button" aria-label="Play the video of 300 occupants leaving a seven-level building (loads YouTube)" onclick="this.parentElement.innerHTML='<iframe src=&quot;https://www.youtube-nocookie.com/embed/NjOlJdATyOU?autoplay=1&quot; title=&quot;Evacuating a seven-storey building in JuPedSim 2.0&quot; style=&quot;position:absolute; inset:0; width:100%; height:100%; border:0;&quot; allow=&quot;autoplay; encrypted-media; picture-in-picture&quot; allowfullscreen></iframe>'" style="position:absolute; inset:0; width:100%; height:100%; padding:0; border:0; cursor:pointer; background:#000 url('../_static/multi-storey-building-poster.jpg') center/cover no-repeat;"><span style="display:inline-block; padding:0.6rem 1.2rem; background:rgba(0,0,0,0.75); color:#fff; font:600 1rem/1 sans-serif; border-radius:4px;">▶ Play the video</span></button>
</div>
<p style="font-size:0.85rem;">300 occupants, 50 on each of the ground floor and floors 1 to 5, leave the building through its double stair core, at 4× speed. The counters show how many are outside, how many are on the stairs and how many are still inside on each floor. The video was rendered from a run on an earlier development build (commit 0653e4311) with the set-up described below; on the current <code>master</code> the last occupant leaves after 129.7 s instead of 129.6 s. The video is played from YouTube (youtube-nocookie.com) only after you press play. You can also <a href="https://youtu.be/NjOlJdATyOU">watch it on YouTube</a>.</p>

## Special Thanks Thunderhead Engineering for providing the geometry / scenario

The building is inspired by and simplified from the
[Pathfinder fundamentals example](https://www.thunderheadeng.com/docs/2026-2/pathfinder/examples/fundamentals/).
We thank Bryan Klein (Thunderhead Engineering and Apex Erudition), who
provided the model file. For simplicity, the building has no elevators. It has seven levels, 3.05 m apart: the
ground floor, five office floors of 273 m² each, and the roof at 18.29 m,
which is not occupied. The ground region also contains the area outside the
building, where the assembly strip lies.

All occupants leave through one double stair core outside the south facade.
From each floor, a west and an east flight lead down to a shared mid landing.
From there, two more flights continue to the floor below. Each of the 24
flights is 1.07 m wide and rises 1.52 m over 2.27 m, i.e. about 34°.

## Regions and connectors

In this section, we show how the geometry is built with
`jps.GeometryBuilder`. Each level and each mid landing is a flat region: a
polygon with holes at a given height. This gives 13 regions. Each flight is a
connector between two regions, i.e. between an edge of a floor and an edge of
a landing:

```{literalinclude} multi-storey-building/building.py
:language: python
:pyobject: build
```

`connect_regions` spans a planar quadrilateral between the two edges. Since
the connector is planar, the two edges of regions at different heights have
to be parallel. Furthermore, it may not be steeper than 50° and may not pass
through another region. Regions may overlap in the plan only if they are at
least 1.5 m apart in height. Therefore, the part of a floor that lies less
than 2 m above a flight was cut out of the floor. The builder checks these
rules when a region or connector is added, or at the latest in `build()`.
The result is one connected surface of 2630 triangles.

```{figure} multi-storey-building/plan.png
:alt: Plan of the first floor around the stair core. The floor surrounds the core on three sides. In the core, a mid landing lies between two pairs of stair flights; black lines mark the floor and landing edges that the flights join.

The first floor around the stair core. On each side, the upper flight leads
from the floor up to the mid landing at 4.57 m, and the lower flight arrives
from the landing below at 1.52 m. Black lines mark the edges that
`connect_regions` joins.
```

The outlines in `building.py` were generated from an IFC model of the
building. The slab tops became regions. Walls, curtain walls, columns and
railings were cut 0.5 m above a slab, like a floor plan, and became holes.
Each stair flight became a connector. The converter needs `ifcopenshell` and
is not part of JuPedSim; only its result is.

## Walking down

All agents have the same target: an exit on the ground region, a strip of
12 m × 1 m south of the core. One route leads from the agent's location to
this exit:

```python
target = sim.add_target(jps.Exit([(ASSEMBLY, regions["floor_0"])]))
route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, target)])
```

No waypoint is needed on the way down. The floor fields of JuPedSim 2.0 are
computed over all regions and connectors, so an agent on the fifth floor
walks to the stair core and down the flights to the exit.

The desired speed in JuPedSim is horizontal. On the floors, we draw it from a
normal distribution with mean 1.34 m/s and standard deviation 0.26 m/s,
clipped to [0.8, 1.9] m/s. On the flights, we use 0.70 m/s for walking down,
a value from the range 0.6–0.9 m/s that Burghardt et al. (2013) measured for
the horizontal component. Each agent keeps its own ratio to the mean, so a
fast walker stays fast on the stairs. The desired speed is switched whenever
an agent moves onto or off a flight:

```{literalinclude} multi-storey-building/make_figures.py
:language: python
:start-after: "# [speed-switch-start]"
:end-before: "# [speed-switch-end]"
:dedent: 4
```

We use `CollisionFreeSpeedModel` with its default parameters and a time step
of 0.01 s.

## One evacuation

The figure below shows the trajectories of all 300 occupants. The occupants
of each floor walk to the nearer of the two flights. On every floor below the
fifth, they join the stream coming down from the floors above.

```{figure} multi-storey-building/trajectories.png
:alt: Three-dimensional view of the building with the trajectories of all occupants, coloured by their floor. They lead from the offices to the stair core, down the flights and out to the south.

Trajectories of all 300 occupants, coloured by the floor they start on. The
stair flights are dark grey.
```

All agents reach the exit. The last one leaves after 129.7 s, and the run
takes about 8 s of computing time on a laptop. The height of every agent over
time shows where they wait. A horizontal line is an agent standing or walking
on one level; the upper floors wait until the stream from above leaves room
on the flights.

```{figure} multi-storey-building/heights.png
:alt: Height of every agent over time. The lines start at the height of their floor, stay flat while the agent waits and step down flight by flight to zero.

Height of every agent over time, coloured by the floor it starts on. The
short steps between two floors are the mid landings.
```

## Limits

The run shows the geometry, not an assessment of the building. First, all
occupants start at $t = 0$ without pre-movement time, which is the largest
simplification for an office building. Second, a flight is an inclined plane
without steps; the stairs only slow the agents through their desired speed.
Third, the IFC model contains no doors. The exits of the ground floor are
the gaps in the curtain wall, and the assembly strip was placed by hand. Fourth, the floor fields are static and
do not react to queues. With a symmetric core this matters little; with an
asymmetric one, agents would not switch to a less used flight. Finally, we
used one operational model with its default parameters and one downstairs
speed for everyone.

## Further reading

- `building.py` builds the geometry; `python building.py` opens it in the 3D
  viewer. `make_figures.py` runs the evacuation and draws the figures. Both
  are next to the source of this article.
- Burghardt, S., Seyfried, A., Klingsch, W. (2013). Performance of stairs –
  fundamental diagram and topographical measurements. Transportation Research
  Part C.
  [doi:10.1016/j.trc.2013.05.002](https://doi.org/10.1016/j.trc.2013.05.002).
- [Pathfinder fundamentals example](https://www.thunderheadeng.com/docs/2026-2/pathfinder/examples/fundamentals/),
  the building this geometry is inspired by. Bryan Klein (Thunderhead
  Engineering and Apex Erudition) provided the model file.
