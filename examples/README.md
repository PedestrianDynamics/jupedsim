# Examples

Recipes for single tasks are in the cookbook of the documentation
(`jupedsim.org/docs/cookbook/`), and an example for each built-in model is in
its section of the model overview (`jupedsim.org/docs/pedestrian_models/`).
Each script lives next to the page that explains it. For longer walkthroughs
with plots and analysis, see the notebooks in the documentation.

This folder keeps what the documentation does not show yet:

| Example | Shows |
|---------|-------|
| `models_collision_free_speed_tordeux2016.py` | Collision-free speed model as published in 2016 |
| `models_motivation_collision_free_speed.py` | Motivation collision-free speed model |

Run an example from any directory. It writes its trajectories to `<name>.h5`
in the current directory:

```sh
python examples/models_motivation_collision_free_speed.py
```

## Adding a recipe

Add new recipes to the cookbook, not here. How to write one is explained in
`jupedsim.org/www/articles/writing-guide.md`, section *Cookbook recipes*.
`python_modules/jupedsim/tests/test_examples.py` runs every recipe and the
examples in this folder.

## Other files

- `geometry/`: WKT, DXF and OBJ files, some of them used by tests.
- `simulation_viewer.py`: a small 3D viewer for a running simulation,
  `SimulationViewer(simulation).run()` (needs pyvista and trame).
- `benchmark_distribute_until_filled.py`, `benchmark_models/`: benchmarks,
  not examples.
