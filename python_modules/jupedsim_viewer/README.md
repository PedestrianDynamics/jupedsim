# jupedsim_viewer

A viewer for the HDF5 files written by `jupedsim.Hdf5TrajectoryWriter`, meant
for debugging during development. It is not distributed.

## Install & run

`jupedsim` is intentionally **not** a declared dependency: build it and source
`environment` from the build folder before running the viewer.

```sh
source <build-dir>/environment                  # PYTHONPATH: jupedsim + built bindings
pip install -e python_modules/jupedsim_viewer   # from the checkout root, once

jupedsim-viewer [--h5 run.h5] [--native] [--port N]
```

`python -m jupedsim_viewer` works as well.

## Replay

Opening a file written by `jupedsim.Hdf5TrajectoryWriter` (`--h5` or
*File → Load HDF5…*) shows its geometry and replays the recorded agents:
play/pause, a frame slider and a playback speed sit in the drawer. Frames are
read from the file as they are shown. Agents follow the height clip like the
mesh. A file whose run stopped before the writer was closed plays too.

## Travel times

Files written by `jupedsim.Hdf5TrajectoryWriter(..., write_travel_times=True)`
can be opened with `--h5` or *File → Load HDF5…*. The *Travel Times*
mode then colours the walkable surface by the floor field travel time to the
selected target; a right-click reads off the value. An HDF5 file brings only its
mesh, not a `Geometry`, so *Pathfinding* and *Boundary Highlight* are
unavailable until a format that can recreate a `Geometry` exists.
