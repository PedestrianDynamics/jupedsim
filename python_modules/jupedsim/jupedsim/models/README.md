# Community models

This directory collects operational models written in Python on top of
`jupedsim.CustomOperationalModel`. It is a place for the community to
share new models and to show how they are implemented. It is part of
the installed `jupedsim` package, so a model here is importable as
`jupedsim.models.my_model`.

## What to expect

- **Community driven.** Models here are contributed by their authors.
  The JuPedSim maintainers do not maintain, validate or support them.
- **Slow.** They run in Python, not C++, and are much slower than the
  built-in models. Use them for research, prototyping, teaching and
  comparison, not for large-scale production runs.
- **Not the reference models.** The maintained models are the C++ models
  shipped with JuPedSim (for example the collision-free speed model, the
  generalized centrifugal force model and the anticipation velocity
  model). A model that proves itself here may later be reimplemented in
  C++, but there is no promise of that.

## Models

| Module | Model | Paper |
|--------|-------|-------|
| `rvo` | `ReciprocalVelocityObstacleModel`: Reciprocal Velocity Obstacles | van den Berg, Lin, Manocha, ICRA 2008 |
| `nomad` | `NomadModel`: anisotropic, anticipating force model (NOMAD) | [Campanella, Hoogendoorn, Daamen, Transp. Res. Procedia 2014](https://doi.org/10.1016/j.trpro.2014.09.061); Hoogendoorn, Bovy, Optim. Control Appl. Methods 2003; defaults from the [TU Delft implementation](https://gitlab.tudelft.nl/active-mode/nomad) |
| `orca` | `ORCAModel`: Optimal Reciprocal Collision Avoidance | van den Berg, Guy, Lin, Manocha, ISRR 2009 (2011) |
| `pledestrians` | `PLEdestriansModel`: least-effort velocity choice (needs scipy) | Guy et al., SCA 2010 |
| `sph_crowds` | `SPHCrowdModel`: SPH for extreme densities, with social force or RVO navigation | van Toll, Chatagnon et al., Computers & Graphics 2021 |
| `universal_power_law` | `UniversalPowerLawModel`: anticipatory time-to-collision force | Karamouzas, Skinner, Guy, PRL 2014 |

Each model's class docstring gives the equations, the parameters and the
known limitations. `examples/example_community_models.py` runs any of them.

## Template

Use the Python social force model as a starting point:
[`pysocial_force.py`](https://github.com/PedestrianDynamics/jupedsim/blob/master/python_modules/jupedsim_examples/jupedsim_examples/models/pysocial_force.py).
It is a developer example in the repository and is not distributed with
the installed package. It shows how to:

- define the per-agent state as a frozen dataclass,
- subclass `CustomOperationalModel`,
- implement `compute_next_state(state, step)` using what the agent
  perceives in `step` (route orientation, neighbours, walls, `dt`),
- return the updated state and the movement the agent wants to make.

## Where to put your model

- Model: `python_modules/jupedsim/jupedsim/models/my_model.py`
  (this directory).
- Test: `python_modules/jupedsim/tests/test_my_model.py`.
- Example script, if any: `examples/`.

## Contributing a model

1. Add one module per model, for example `my_model.py`.
2. Start the file with `# SPDX-License-Identifier: LGPL-3.0-or-later`.
3. In the class docstring, cite the paper, give the equations you
   implement and list every parameter with its unit and default.
4. Add a test and a short usage example for the model.
5. State known limitations and deviations from the original publication.

Further tests of the model implementations and comparisons with results of the source papers are available at [A_bunch_of_models](https://github.com/ThoChat/A_bunch_of_models).
