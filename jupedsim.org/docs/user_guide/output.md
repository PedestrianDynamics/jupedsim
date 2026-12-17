---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Output

A simulation keeps no history: it only knows where the agents are right now.
When {ref}`creating a simulation <creating-a-simulation>`, you can pass a
**trajectory writer** which records the agents while the simulation runs.
*JuPedSim* ships a writer for SQLite files.
{class}`~jupedsim.SqliteTrajectoryLoader` can read those back, for example for an
analysis with [PedPy](https://pedpy.readthedocs.io). For other formats, you
can write your own writer.

This page covers:
- how to write trajectories to a SQLite file
- how to read them back, region by region
- how to store and read the travel times of the floor fields
- how to write trajectories in your own format

You can find short scripts for single tasks in the corresponding
{doc}`Cookbook section </cookbook/output>`.

The examples use the building of {doc}`geometry/connecting_regions`: a
ground floor, an upper floor 3 m above it, and stairs between them.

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

## Writing Trajectories

The writer is passed to the simulation, which calls it in every iteration.
Here ten agents take the walk from the example of
{ref}`Connecting Regions <walking-between-floors>`: they start on the upper
floor and leave the building through a door in the east wall of the ground
floor.

```{code-cell} python
import pathlib

simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geometry,
    dt=0.01,
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("two_floors.sqlite"),
        every_nth_frame=10,
        write_travel_times=True,
    ),
)
exit_area = shapely.box(15.5, 3, 16, 5)
exit_target = simulation.add_target(
    jps.Exit([(exit_area, ground)]), name="exit"
)
route_to_exit = simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, exit_target)]
)
positions = jps.distribute_by_number(
    polygon=shapely.box(0.5, 0.5, 7, 6),
    number_of_agents=10,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    simulation.add_agent(upper.at(*position), route=route_to_exit)

with simulation:
    while simulation.agent_count() > 0:
        simulation.iterate()
```

The writer records every n-th iteration, not every n-th second: with a time
step `dt=0.01` seconds and `every_nth_frame=10`, the file stores 10 frames per
second. A change of `dt` changes the frame rate: see {ref}`output-rate`.

The writer buffers what it records and writes it in blocks. If the process is
killed, the file still holds everything up to the last complete block. Make
sure to always {ref}`close the simulation <Closing the Simulation>`:
This also closes the writer, which writes the rest of the trajectories and
completes the file. You can also explicitly
{meth}`close the trajectory writer <jupedsim.TrajectoryWriter.close>`.

Recipe: {ref}`Write Trajectories to SQLite and Read Them Back`.

## Reading Trajectories

{class}`~jupedsim.SqliteTrajectoryLoader` reads the file one region at a time.
Each row of a trajectory describes one agent in one frame: the agent's `id`,
the `frame` and the agent's position `x`, `y`. The trajectory of a region
holds the rows recorded while the agent was in that region. Therefore an agent
walking down the stairs appears in the trajectories of the upper floor, the
stairs and the ground floor.

```{code-cell} python
with jps.SqliteTrajectoryLoader(pathlib.Path("two_floors.sqlite")) as loader:
    for region_id in loader.load_region_ids():
        rows = loader.load_region_trajectory(region_id)["frame"]["data"]
        print(geometry.region(region_id), len(rows), "rows")
```

The result of {meth}`~jupedsim.SqliteTrajectoryLoader.load_region_trajectory`
can be fed directly into PedPy:

```{code-cell} python
import pandas
import pedpy

with jps.SqliteTrajectoryLoader(pathlib.Path("two_floors.sqlite")) as loader:
    result = loader.load_region_trajectory(ground.id)

trajectories = pedpy.TrajectoryData(
    data=pandas.DataFrame(**result["frame"]), frame_rate=result["fps"]
)
walkable_area = pedpy.WalkableArea(result["wkt"])
trajectories.data[["id", "frame", "x", "y"]].head()
```

```{code-cell} python
:tags: [hide-input]

pedpy.plot_trajectories(
    traj=trajectories, walkable_area=walkable_area, traj_color="C2"
).set_aspect("equal")
```

To replay a recording, read it frame by frame with
{meth}`~jupedsim.SqliteTrajectoryLoader.load_frame`. This works for files of any
size, as the loader only keeps a small part of the file in memory:

```{code-cell} python
with jps.SqliteTrajectoryLoader(pathlib.Path("two_floors.sqlite")) as loader:
    for frame in range(0, loader.load_frame_count(), 50):
        agents = loader.load_frame(frame)
        print(f"frame {frame}: {len(agents)} agents")
```

Please note that the trajectory of a region holds only `x` and `y`, not the
height, as this information is stored within the region.

(output-travel-times)=
## Travel Times

With `write_travel_times=True`, the writer additionally stores the floor field
of every target: its travel times and walking directions, see
{ref}`Inspecting Travel Times <inspecting-travel-times>`. It records a snapshot when a target is added and again when
its speed fields change so that simulations with changing speed fields are
covered. The loader returns the grids per region, as
{meth}`~jupedsim.Simulation.travel_times` does. The plot below shows the ground
floor travel times increasing from the exit in the east towards the west.

```{code-cell} python
import matplotlib.pyplot as plt
import numpy as np

with jps.SqliteTrajectoryLoader(pathlib.Path("two_floors.sqlite")) as loader:
    grid = loader.load_travel_times(exit_target.id)[ground.id]

fig, ax = plt.subplots()
image = ax.imshow(
    np.ma.masked_invalid(grid.values), origin="lower", extent=grid.extent
)
ax.set_aspect("equal")
fig.colorbar(image, label="travel time to the exit / s", shrink=0.6);
```

```{note}
These are estimated travel times used for wayfinding. Actual agent travel
times also depend on the movement model and interactions with other agents
and walls.
```

## File Format

The file is a SQLite database. Every SQLite tool can open it, but the
trajectories, the mesh and the travel times are stored as compressed arrays,
which your own code has to decode. This is the layout and how to decode an
array, from the documentation of
`jupedsim.sqlite_serialization`:

```{code-cell} python
:tags: [hide-input]

import jupedsim.sqlite_serialization

layout = jupedsim.sqlite_serialization.__doc__.split("```txt")[1].split("```")[0]
print(layout.strip("\n"))
```

## Writing Your Own Format

To create a writer for another format, you need to derive it from
{class}`~jupedsim.TrajectoryWriter`. The simulation calls

- {meth}`~jupedsim.TrajectoryWriter.begin_writing` once, before the first
  iteration, for headers and metadata,
- {meth}`~jupedsim.TrajectoryWriter.write_iteration_state` in every
  iteration. You need to take care to record only every
  {meth}`~jupedsim.TrajectoryWriter.every_nth_frame`-th iteration,
- {meth}`~jupedsim.TrajectoryWriter.close` when the simulation is closed, or
  {meth}`~jupedsim.TrajectoryWriter.close_after_error` when a `with` block
  ends with an exception.

For fast access to the positions of all agents, use
{meth}`~jupedsim.Simulation.agent_locations`: It returns the ids, the
positions `(x, y, z)` and the regions of all agents at once.

You can find an example of a simple
{ref}`CSV trajectory writer <Write Trajectories in Your Own Format>` in the
Cookbook.
