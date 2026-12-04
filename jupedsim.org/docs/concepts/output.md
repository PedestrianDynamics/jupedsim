---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

# Output

A simulation keeps no history: it only knows where the agents are now. A
**trajectory writer** records the agents while the simulation runs.
*JuPedSim* comes with a writer for HDF5 files, and
{class}`~jupedsim.Hdf5TrajectoryLoader` reads them back, for example for an
analysis with [PedPy](https://pedpy.readthedocs.io). For other formats, you
can write your own writer.

## Writing trajectories

The writer is passed to the simulation, which calls it in every iteration.
This simulation has ten agents walking to an exit:

```{code-cell} python
import pathlib

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 10, 6), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    dt=0.01,
    trajectory_writer=jps.Hdf5TrajectoryWriter(
        output_file=pathlib.Path("output.h5"),
        every_nth_frame=10,
        write_travel_times=True,
    ),
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(9.5, 2, 10, 4), room)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
positions = jps.distribute_by_number(
    polygon=shapely.box(0.5, 0.5, 4, 5.5),
    number_of_agents=10,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    simulation.add_agent(room.at(*position), route=route)

with simulation:
    while simulation.agent_count() > 0:
        simulation.iterate()
```

The writer records every n-th iteration, not every n-th second: with a time
step `dt` of 0.01 s and `every_nth_frame=10`, the file holds 10 frames per
second. A change of `dt` changes the frame rate, too; see {ref}`output-rate`.

The writer buffers what it records. Leaving the `with` block closes the
simulation and its writer, which writes the rest of the trajectories and
completes the file. Without a `with` block, call
{meth}`~jupedsim.Simulation.close` when the simulation is done.

Recipe: {ref}`Write trajectories to HDF5 and read them back`.

## Reading trajectories

{class}`~jupedsim.Hdf5TrajectoryLoader` reads the file one region at a time:
the trajectory of a region holds the rows recorded while an agent was in it.
On a geometry with several floors, an agent's trajectory is split among the
regions it walks through. The result fits PedPy directly:

```{code-cell} python
import pandas
import pedpy

with jps.Hdf5TrajectoryLoader(pathlib.Path("output.h5")) as loader:
    result = loader.load_region_trajectory(room.id)

trajectories = pedpy.TrajectoryData(
    data=pandas.DataFrame(**result["frame"]), frame_rate=result["fps"]
)
walkable_area = pedpy.WalkableArea(result["wkt"])
trajectories.data.head()
```

```{code-cell} python
:tags: [hide-input]

pedpy.plot_trajectories(
    traj=trajectories, walkable_area=walkable_area, traj_color="C0"
).set_aspect("equal")
```

## Travel times

With `write_travel_times=True`, the writer also stores the floor field of
every target: the travel times and walking directions, see
{doc}`routing`. It records a snapshot when a target is added and again when
its speed fields change, so a run with changing speed fields can be replayed.
The loader returns the grids per region, as
{meth}`~jupedsim.Simulation.travel_times` does:

```{code-cell} python
import matplotlib.pyplot as plt
import numpy as np

with jps.Hdf5TrajectoryLoader(pathlib.Path("output.h5")) as loader:
    grid = loader.load_travel_times(exit_.id)[room.id]

fig, ax = plt.subplots()
image = ax.imshow(
    np.ma.masked_invalid(grid.values), origin="lower", extent=grid.extent
)
fig.colorbar(image, label="travel time to the exit / s", shrink=0.6);
```

## File format

The file is plain HDF5. The trajectory and the travel times are compressed
with Zstandard, so `import hdf5plugin` before reading the file with `h5py`.
This is the layout, from the documentation of
`jupedsim.hdf5_serialization`:

```{code-cell} python
:tags: [hide-input]

import jupedsim.hdf5_serialization

layout = jupedsim.hdf5_serialization.__doc__.split("```txt")[1].split("```")[0]
print(layout.strip("\n"))
```

## Writing your own format

A writer for another format subclasses {class}`~jupedsim.TrajectoryWriter`.
The simulation calls

- `begin_writing(simulation)` once, before the first iteration, for headers
  and metadata,
- `write_iteration_state(simulation)` in every iteration; the writer itself
  decides to record only every `every_nth_frame()`-th one,
- `close()` when the simulation is closed, or `close_after_error()` when a
  `with` block ends with an exception.

{meth}`~jupedsim.Simulation.agent_locations` returns the ids, positions and
regions of all agents at once. Record the height and the region besides
`(x, y)`: on floors above each other, `(x, y)` alone does not tell where an
agent is. The recipe {ref}`Write trajectories in your own format` contains a
complete CSV writer.
