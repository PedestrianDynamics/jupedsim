# Examples

Each example shows one part of the JuPedSim API in a short script. Everything
that is not being shown is kept at its simplest: a rectangular room, the
collision-free speed model, one exit. They change one thing in the minimal
simulation of the cookbook, `jupedsim.org/docs/cookbook/basics/`.

Run an example from any directory. Most write their trajectories to
`<name>.h5` in the current directory; a few write a `.png` or `.csv`
instead, or nothing:

```sh
python examples/agents_query.py
```

Recipes for basics, geometry and routing are in the cookbook of
the documentation (`jupedsim.org/docs/cookbook/`), next to the page that
explains them. For longer walkthroughs with plots and analysis, see the
notebooks in the documentation.

| Example | Shows |
|---------|-------|
| **Agents** | |
| `agents_distribute.py` | The `distribute_*` functions for start positions (plot, no simulation) |
| `agents_desired_speed.py` | Agents with different desired speeds |
| `agents_change_state.py` | Changing an agent's parameters while the simulation runs |
| `agents_add_and_remove.py` | Adding agents during a run, `mark_agent_for_removal` |
| `agents_query.py` | `agent_locations`, `agents_in_range`, `agents_in_polygon`, `agent(name)` |
| **Models** | |
| `models_collision_free_speed.py` | Collision-free speed model and its agent parameters |
| `models_collision_free_speed_tordeux2016.py` | Collision-free speed model as published in 2016 |
| `models_motivation_collision_free_speed.py` | Motivation collision-free speed model |
| `models_anticipation_velocity.py` | Anticipation velocity model |
| `models_social_force.py` | Social force model |
| `models_generalized_centrifugal_force.py` | Generalized centrifugal force model |
| `models_warp_driver.py` | WarpDriver model |
| `models_custom_python.py` | Writing your own model in Python (`CustomOperationalModel`) |
| **Output** | |
| `output_hdf5_write_and_load.py` | Writing trajectories to HDF5 and reading them back |
| `output_custom_writer.py` | Writing trajectories in your own format (CSV) |

## Adding an example

- One topic per file, named `<topic>_<what>.py` with a topic from the table.
- Start with the SPDX line and a docstring: `Shows:` in one line, a short
  explanation, and `Run:`.
- Use the public API only and close the simulation with `with simulation:`.
- Cap every loop, fix seeds, and keep the run under a few seconds.
- `python_modules/jupedsim/tests/test_examples.py` runs every example.

## Other files

- `geometry/`: WKT, DXF and OBJ files used by examples and tests.
- `simulation_viewer.py`: a small 3D viewer for a running simulation,
  `SimulationViewer(simulation).run()` (needs pyvista and trame).
- `benchmark_distribute_until_filled.py`, `benchmark_models/`: benchmarks,
  not examples.
