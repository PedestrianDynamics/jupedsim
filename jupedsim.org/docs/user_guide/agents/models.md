---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Pedestrian models

The pedestrian model decides how the agents move. In every iteration, it
computes each agent's next position based on the direction to its next
target, its neighbors and the walls nearby. Each simulation runs with
one model, which you define when
{ref}`creating the simulation <creating-a-simulation>`, so all agents in
that simulation use it.

## Model and model state

A model has parameters in two places:

- The **model** holds the parameters shared by all agents. You pass them to the
  model's constructor.
- The **model state** holds the parameters of one agent. You pass it to
  {meth}`~jupedsim.Simulation.add_agent` and can change it later through
  {attr}`~jupedsim.Agent.state`.

In this example, the social force model has the body force and friction
for all agents, while each agent has its own mass and desired speed:

```{code-cell} python
:tags: [hide-input]

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
hall = geo_builder.add_region(polygon=shapely.box(0, 0, 12, 6), height=0.0)
exit_area = shapely.box(11.6, 2.5, 12, 3.5)
```

```{code-cell} python
simulation = jps.Simulation(
    model=jps.SocialForceModel(body_force=120000, friction=240000),
    geometry=geo_builder.build(),
)
exit_target = simulation.add_target(jps.Exit([(exit_area, hall)]))
route_to_exit = simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, exit_target)]
)
simulation.add_agent(
    hall.at(2, 2),
    route=route_to_exit,
    state=jps.SocialForceModelState(mass=60, desired_speed=1.0),
)
simulation.add_agent(
    hall.at(2, 4),
    route=route_to_exit,
    state=jps.SocialForceModelState(mass=90, desired_speed=1.4),
);
```

Every model has its own state class, and the state must match the model:
`add_agent()` raises {class}`~jupedsim.InvalidTypeError` for the state of
another model. If you do not pass `state`, the agent uses the model's default
state.

```{note}
A model object can be used for only one simulation. If you create several
simulations, you need to create a new model for each of them.
```

The parameters of a model, with their units and defaults, are listed in the
{doc}`API reference </api/jupedsim/index>` of the model and its state class.
Typical things every state describes are the agent's **desired speed** and its
**size**. Most models represent an agent as a circle with a `radius`. The
generalized centrifugal force model uses an ellipse whose axes depend on the
agent's speed.

Change agent size with care. Larger agents leave less free space between them
at the same starting positions, lower the maximum density you can place
without overlap, and can affect bottleneck capacity. The appropriate size
depends on the model. See {ref}`model-checks` for model-specific requirements.

## Built-in models

*JuPedSim* ships these models. They differ in how they turn the
surroundings of an agent into its movement:

- **Speed and velocity models** compute the velocity of an agent directly.
- **Force models** compute forces that change the velocity of an agent.

| Model | Approach | Agent shape | Publication | Description |
|---|---|---|---|---|
| {class}`~jupedsim.CollisionFreeSpeedModel` | Speed model: speed from the free space ahead, direction from the repulsion of neighbors and walls | Circle | Based on Tordeux et al. (2016), with a vision factor and calibrated defaults ([note](https://pedestriandynamics.org/notes/dakota-defaults/)) | [PedestrianDynamics](https://pedestriandynamics.org/models/collision_free_speed_model/) |
| {class}`~jupedsim.CollisionFreeSpeedModelTordeux2016` | As above, as published | Circle | [Tordeux et al. (2016)](https://arxiv.org/abs/1512.05597) | [PedestrianDynamics](https://pedestriandynamics.org/models/collision_free_speed_model/) |
| {class}`~jupedsim.MotivationCollisionFreeSpeedModel` | Speed model with rotational steering | Circle | [Üsten et al. (2026)](https://arxiv.org/abs/2604.26858) | (see publication) |
| {class}`~jupedsim.AnticipationVelocityModel` | Velocity model: anticipates the movement of neighbors | Circle | [Xu et al. (2021)](https://doi.org/10.1016/j.trc.2021.103464) | [PedestrianDynamics](https://pedestriandynamics.org/models/anticipation_velocity_model/) |
| {class}`~jupedsim.WarpDriverModel` | Velocity model: predicts collisions as probabilities | Circle | [Wolinski, Lin and Pettré (2016)](https://doi.org/10.1145/2980179.2982442) | (see publication) |
| {class}`~jupedsim.GeneralizedCentrifugalForceModel` | Force model | Ellipse | [Chraibi et al. (2010)](https://arxiv.org/abs/1008.4297) | [PedestrianDynamics](https://pedestriandynamics.org/models/generalized_centrifugal_force_model/) |
| {class}`~jupedsim.SocialForceModel` | Force model, with body force and friction when agents touch | Circle | [Helbing et al. (2000)](https://doi.org/10.1038/35035023) | [PedestrianDynamics](https://pedestriandynamics.org/models/social_force_model/) |

```{note}
The collision-free speed models were renamed in 2.0:
`CollisionFreeSpeedModel` of 1.x is now `CollisionFreeSpeedModelTordeux2016`,
`CollisionFreeSpeedModelV2` is now `CollisionFreeSpeedModel` and
`CollisionFreeSpeedModelV3` is now `MotivationCollisionFreeSpeedModel`.
```

## Choosing a model

Start with {class}`~jupedsim.CollisionFreeSpeedModel`. It is the default
model, its parameters are calibrated on bottleneck and gate experiments,
and it is actively maintained. Use
{class}`~jupedsim.CollisionFreeSpeedModelTordeux2016` if you need results
comparable with the publication.

Values far from the defaults can give implausible motion. Before comparing
models, read {doc}`/understanding/model_parameters`: it shows the symptoms of
unsuitable parameters, such as overlaps, oscillations and clogging, and what
*JuPedSim* checks. The example {doc}`/notebooks/model-comparison` runs several
models on the same scenarios.

*JuPedSim* allows writing models in Python, see {doc}`python_models`.
