# jupedsim_viewer

A viewer for the SQLite files written by `jupedsim.SqliteTrajectoryWriter`, meant
for debugging during development. It is not distributed.

## Install & run

`jupedsim` is intentionally **not** a declared dependency: build it and source
`environment` from the build folder before running the viewer.

```sh
source <build-dir>/environment                  # PYTHONPATH: jupedsim + built bindings
pip install -e python_modules/jupedsim_viewer   # from the checkout root, once

jupedsim-viewer [--file run.sqlite] [--native] [--port N]
```

`python -m jupedsim_viewer` works as well.

## Replay

Opening a file written by `jupedsim.SqliteTrajectoryWriter` (`--file` or
*File → Load recording…*) shows its geometry and replays the recorded agents:
play/pause, a frame slider and a playback speed sit in the drawer. Frames are
read from the file as they are shown. Agents follow the height clip like the
mesh. A file whose run stopped before the writer was closed plays too.

## Travel times

Files written by `jupedsim.SqliteTrajectoryWriter(..., write_travel_times=True)`
also hold the floor field travel times. The *Show* switch in the drawer's
*Travel Times* section then colours the walkable surface by the travel time to
the selected target, in effect at the replay frame; a right-click reads off
the value.
