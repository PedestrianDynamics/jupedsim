===============================
Floor Fields: What to Watch For
===============================

Agents on a route are led by floor fields (see :doc:`/user_guide/routing/index`).
The article `Floor Fields in JuPedSim 2.0 </articles/floor-fields.html>`__ explains what a floor field is, how to look at one and how to change it.
A floor field is computed on a grid of square cells, not on the exact geometry.
Most of the time this is invisible.
In narrow passages, however, the grid can behave differently from what the geometry suggests.
This page explains why, which symptoms to look for, and how to avoid them.

How the Grid Sees the Geometry
==============================

The floor field options are set once per simulation with :class:`~jupedsim.FloorfieldOptions`:

.. code:: python

    simulation = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=geometry,
        floorfield_options=jps.FloorfieldOptions(
            cell_size=0.2,              # default, in m
            wall_influence_radius=0.3,  # default, in m
        ),
    )

The grid follows three rules:

- A cell is **walkable** only if its centre lies inside the walkable area **and** no wall runs through the cell.
  A wall that only touches the edge of a cell does not count.
- Each walkable cell holds the travel time to the target.
  Agents follow decreasing travel times.
- Walls slow the field down: within ``wall_influence_radius`` of a wall, the speed used to compute travel times falls linearly towards the wall.
  This keeps routes away from walls.

Two other parts of *JuPedSim* use the exact geometry instead of the grid:

- :doc:`Direct steering </user_guide/routing/index>` walks the shortest path through a triangulation of the geometry.
- Positions, for example of agents, are checked against the polygon.

So a narrow passage can be walkable for the geometry and for direct steering, but closed for the floor field.

Symptoms
========

.. list-table::
    :header-rows: 1
    :widths: 35 35 30

    * - What you see
      - Cause
      - Section
    * - Creating the simulation fails with
        ``Floor field: some walkable cells could not be reached, you can try reducing the cell size.``
      - A passage closed on the grid, and it was the only way to a part of the geometry.
      - :ref:`narrow-passages-close`
    * - Agents ignore a narrow passage and take a longer way around, without any error.
      - The passage closed on the grid without leaving walkable cells inside it, and another way exists.
      - :ref:`the-silent-case`
    * - ``add_agent`` fails with ``location (x, y, z, region=0) cannot be routed: the floor field has no walkable cell within two cells of it.``
      - The agent is placed in a closed passage.
      - :ref:`agents-in-a-closed-passage`
    * - ``iterate()`` fails with ``Floor field: (x, y) is not walkable in region 0`` in the middle of a simulation, and keeps failing.
      - An agent got into a closed passage: by direct steering, by overshooting a waypoint, or squeezed in by other agents.
      - :ref:`agents-in-a-closed-passage`
    * - In a corridor, agents walk in lanes at a fixed distance from the walls.
      - Within ``wall_influence_radius`` of the walls the field points away from them.
      - :ref:`speed-near-walls`

.. _narrow-passages-close:

Narrow Passages Close
=====================

Because a cell that a wall runs through is not walkable, a passage stays open on the grid only if at least one row of cells fits completely inside it.
Whether that happens depends on the width of the passage **and** on where it lies on the grid:

- A passage aligned with the grid (horizontal or vertical) is sure to stay open if it is at least **two cells** wide.
- A slanted passage needs about **three cells**.
  With ``cell_size=0.2``, 8 m long corridors at 15°, 30°, 45° and 60° stayed open at 0.6 m wide in all 15 tested positions.
  At 0.5 m wide, they closed at 30° and 60° in all positions, and at 45° in about half of them.
- Below these widths, the result depends on the position of the passage.
  Moving it by a centimetre can open or close it.

The first figure shows a 0.35 m corridor with the default cell size of 0.2 m.
Starting at y = 7.0 m, one row of cells fits between the walls and the corridor is open.
Starting at y = 7.01 m, the wall at the bottom runs through the lower row of cells, the wall at the top through the upper row, and the corridor is closed.

.. figure:: floor_field_pitfalls/narrow_corridor_cells.png
    :width: 100%
    :align: center

    The entrance of a 0.35 m wide corridor, with ``cell_size=0.2``.
    Arrows: floor field direction per cell.
    Red: cells inside the geometry that are not walkable.
    Top: corridor from y = 7.0 m, open.
    Bottom: the same corridor 1 cm higher, closed.

A slanted wall runs through cells along its whole length, so a slanted passage loses more cells.
In the second figure, a 0.5 m corridor at 45° keeps a connected band of walkable cells in one position and only a diagonal chain of single cells in the other.
Cells that touch only at a corner are not connected, so this corridor is closed.

.. figure:: floor_field_pitfalls/slanted_corridor_cells.png
    :width: 100%
    :align: center

    A 0.5 m corridor (2.5 cells) at 45°, with ``cell_size=0.2``.
    Grey: walkable cells. Red: cells inside the geometry that a wall runs through.
    Left: shifted up by 6 cm, open. Right: closed.

The same applies to doors.
With ``cell_size=0.5``, a 0.8 m door in a 0.1 m thick wall closed in two of five tested positions.
With ``cell_size=0.4``, it stayed open in all of them.

.. _the-silent-case:

The Silent Case
===============

If the closed passage is the only way to a part of the geometry, creating the simulation fails, and the message points to the cell size.

If there is another way, the result depends on what is left inside the passage:

- If walkable cells remain inside the closed passage, as in the slanted corridor above, they cannot be reached, and creating the simulation fails with the same message.
- If no walkable cell remains, as in the 0.35 m corridor above, nothing fails.

In the second case, the floor field leads agents along the other way, as if the narrow passage were a wall.
The result is a plausible-looking simulation in which a passage of the geometry is never used.
This is easy to miss, so check the floor field of every geometry with narrow passages, see :ref:`check-the-floor-field`.

.. _agents-in-a-closed-passage:

Agents in a Closed Passage
==========================

An agent on a route needs a walkable cell near it: the floor field takes the direction of the nearest walkable cell within about two cells.
Further into a closed passage, ``add_agent`` fails with ``location (x, y, z, region=0) cannot be routed: the floor field has no walkable cell within two cells of it.``
In a 0.35 m corridor with ``cell_size=0.2``, agents placed 0.1 m and 0.3 m into the closed corridor were accepted, at 0.5 m they were rejected.

An agent can still get there during the simulation.
The agents of the collision-free speed model below have a radius of 0.15 m and a wall repulsion range (``range_geometry_repulsion``) of 0.021 m; with the default range, a single agent stops in front of a corridor this narrow (see :ref:`single-agent-door`).

- **By direct steering.**
  Direct steering uses the exact geometry, so an agent steered to a point behind the narrow corridor walks through it.
  If the agent is put on a route while it is inside the corridor (``agent.reroute(route=...)``), the next ``iterate()`` fails.
- **By overshooting a waypoint.**
  With the social force model, an agent heading for a waypoint at the mouth of the closed corridor ran about 0.4 m into it, with no other agent nearby, and ``iterate()`` failed after 2 s.
- **Squeezed in by other agents.**
  With the collision-free speed model, 150 agents led to a waypoint 1.5 m before the closed corridor squeezed one of them about 0.4 m into it, and ``iterate()`` failed after 17 s.
  With the social force model, the same setup ran for 60 s without an error.

.. figure:: floor_field_pitfalls/agents_in_closed_corridor.png
    :width: 100%
    :align: center

    The closed 0.35 m corridor of the first figure.
    Top: an agent under direct steering (blue path) walks into it; put on a route there, it makes ``iterate()`` fail.
    Bottom: a crowd waiting 1.5 m before the corridor squeezes an agent (red) into it.

Then ``iterate()`` fails with ``Floor field: (x, y) is not walkable in region 0``, and so does every following ``iterate()`` as long as the agent stays there.
Steering the agent out of the passage, for example with ``agent.reroute(steer_to=...)``, lets the simulation continue.
The better fix is to avoid closed passages in the first place: choose a cell size at which the passage is open, or remove the passage from the geometry if agents are not meant to use it.

.. _speed-near-walls:

Speed near Walls
================

Within ``wall_influence_radius`` (default 0.3 m) of a wall, the field is slowed down, so routes keep a distance from walls.
In the 1 m corridor of the figure, only the cells next to the walls point away from them: 48° off the corridor axis with the default radius and 60° with 0.5 m.
The cells in between point along the corridor, and with 0.1 m all cells do.
Agents walk in two lanes along the walls and rarely in the middle.
A small radius moves these lanes towards the walls: the median distance of an agent's centre from the nearer wall was 0.32 m with 0.5 m, 0.34 m with the default and 0.28 m with 0.1 m, where agents with the default radius of 0.119 m keep 16 cm between body and wall.
In the run of the figure, the flow of 50 agents through the corridor was 1.56 /s with a radius of 0.5 m, 1.65 /s with the default and 1.63 /s with 0.1 m; with one run each, these differences are within the scatter between seeds.
Discussion `#1756 <https://github.com/PedestrianDynamics/jupedsim/discussions/1756>`__ reports the flow of 100 agents through such a corridor.

.. figure:: floor_field_pitfalls/centre_line.png
    :width: 100%
    :align: center

    A 1 m wide corridor with 50 agents, for three values of ``wall_influence_radius``.
    Arrows: floor field direction per cell.
    Bars: where across the corridor the agents walk.

.. _choosing-the-cell-size:

Choosing the Cell Size and the Wall Influence Radius
====================================================

There is no cell size that is right for every geometry.
The cell size decides three things at once:

- **Which passages exist.** A passage needs two cells (aligned with the grid) to three cells (slanted) to stay open, see :ref:`narrow-passages-close`.
- **How precise routes are.** In open space, travel times were within about 4 % of the exact distance at every cell size tested, from 0.05 m to 0.4 m.
  Agents reach a target on the grid, so arrival is off by up to half a cell.
- **What the field costs.** Every target has its own field in every region it reaches, with one 32-bit number per cell.
  Halving the cell size gives four times as many cells, so four times the memory, and about four times the setup and solve time.

The table shows the cost for a 100 m × 100 m hall with 289 pillars:

.. list-table::
    :header-rows: 1

    * - ``cell_size``
      - Cells
      - Creating the simulation
      - Solving one target
      - Memory per target
    * - 0.4 m
      - 0.06 million
      - 0.13 s
      - 0.01 s
      - 0.3 MB
    * - 0.2 m (default)
      - 0.26 million
      - 0.5 s
      - 0.02 s
      - 1 MB
    * - 0.1 m
      - 1 million
      - 1.9 s
      - 0.1 s
      - 4 MB
    * - 0.05 m
      - 4 million
      - 7.5 s
      - 0.4 s
      - 16 MB

A target is solved when the first agent heads for it, and solved again whenever a speed field it uses changes.
Memory adds up over targets and regions.
For a region, estimate it as::

    bounding-box area / cell_size² × 4 bytes × number of targets

For example, a floor of 10,000 m² with 50 targets needs about 50 MB at 0.2 m, 200 MB at 0.1 m and 800 MB at 0.05 m.
A single region's grid is limited to 10\ :sup:`8` cells; above that, creating the simulation fails.

Recommendations:

1. **Start with the defaults**, ``cell_size=0.2`` and ``wall_influence_radius=0.3``.
   They keep passages of 0.6 m and more open, and they are cheap.
2. **Find the narrowest passage agents should use.**
   If it is narrower than three cells, first check that it is meant to be walkable: small gaps often come from imprecise drawings.
   If it is, choose a cell size of at most a third of its width, and estimate the memory with the formula above.
3. **Use larger cells only when memory is the limit**, for example for large geometries with many targets, and only if every passage is at least three cells wide: 1.2 m for 0.4 m cells.
   A cell size of 0.5 m cannot represent a 0.8 m door reliably, and such doors are common.
4. **Lower the wall influence radius** to 0.1–0.2 m if agents should use the full width of narrow corridors, as in the figure above.
   Agents then walk closer to walls and pass corners more closely.
5. **Look at the field once** for every new geometry or cell size, see :ref:`check-the-floor-field`.

.. _check-the-floor-field:

Check the Floor Field
=====================

For the methods and an example of inspecting live travel-time fields, see
:ref:`inspecting-travel-times` in Advanced Navigation Control.
Cells that are not walkable hold ``inf``.
Plot them over the geometry and check that every passage agents should use is coloured along its whole length:

.. code:: python

    import matplotlib.pyplot as plt
    import numpy as np

    grid = simulation.travel_times(exit_)[region]
    fig, ax = plt.subplots()
    image = ax.imshow(
        np.ma.masked_invalid(grid.values),
        origin="lower",
        extent=grid.extent,
        interpolation="nearest",
    )
    ax.plot(*polygon.exterior.xy, color="k")
    for hole in polygon.interiors:
        ax.plot(*hole.xy, color="k")
    fig.colorbar(image, label="travel time / s")
    plt.show()

Here ``exit_`` is the target returned by :meth:`~jupedsim.Simulation.add_target`, ``region`` the region returned by :meth:`~jupedsim.GeometryBuilder.add_region` and ``polygon`` the shapely polygon of that region.

The figure and the numbers on this page come from
`make_figures.py <https://github.com/PedestrianDynamics/jupedsim/blob/master/jupedsim.org/docs/understanding/floor_field_pitfalls/make_figures.py>`__,
next to the source of this page.
They were computed with *JuPedSim* at commit `4519e27 <https://github.com/PedestrianDynamics/jupedsim/commit/4519e27e5>`__.
To reproduce them, run it from the root of the repository with a build of *JuPedSim* on the path:

.. code:: bash

    PYTHONPATH=<build-dir>/stage uv run jupedsim.org/docs/understanding/floor_field_pitfalls/make_figures.py

The script prints the numbers and writes the figures next to itself.
