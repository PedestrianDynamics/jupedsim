---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Python models

Besides the {ref}`built-in models <Built-in models>`, *JuPedSim* can run
pedestrian models written in Python. This allows you to write your own model
without touching the *JuPedSim* source code. Please note that Python models
are much slower than the built-in models and are meant for research or
prototyping.

## Developing a model

This section develops a simplified version of the
{class}`~jupedsim.SocialForceModel` in four steps:
1. agents walk towards their target
2. agents keep their distance to neighbors and walls
3. agents move with random fluctuations
4. optional: the model checks new agents.

It is important to note that this model just shows the interface. This is no
production-grade model.

```{seealso}
The complete social force model is described in detail on
[PedestrianDynamics](https://pedestriandynamics.org/models/social_force_model/).
```

The behavior of agents at a bottleneck is typically critical when developing
models. Therefore we will use a room with a corridor to the exit and twelve
agents throughout this page.

```{code-cell} python
:tags: [hide-input]

import dataclasses

import jupedsim as jps
import numpy as np
import shapely
from matplotlib.patches import Circle

from jupedsim.internal.notebook_utils import plot_simulation

builder = jps.GeometryBuilder()
room = builder.add_region(
    polygon=shapely.Polygon(
        [(0, 0), (8, 0), (8, 1.6), (10, 1.6), (10, 2.4), (8, 2.4), (8, 4), (0, 4)]
    ),
    height=0.0,
)
geometry = builder.build()
start_positions = jps.distribute_by_number(
    polygon=shapely.box(0.5, 0.5, 4, 3.5),
    number_of_agents=12,
    distance_to_agents=0.6,
    distance_to_polygon=0.3,
    seed=1,
)


def add_agents(simulation, state):
    exit_target = simulation.add_target(
        jps.Exit([(shapely.box(9.6, 1.6, 10, 2.4), room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_target)]
    )
    for x, y in start_positions:
        simulation.add_agent(room.at(x, y), route=route, state=state)
    return route


def run_and_plot(simulation, until=5.0):
    ids, xyz, _ = simulation.agent_locations()
    paths = {agent_id: [position[:2]] for agent_id, position in zip(ids, xyz)}
    while simulation.agent_count() and simulation.elapsed_time() < until:
        simulation.iterate()
        ids, xyz, _ = simulation.agent_locations()
        for agent_id, position in zip(ids, xyz):
            paths[agent_id].append(position[:2])
    ax = plot_simulation(simulation)
    for path in paths.values():
        ax.plot(*zip(*path), color="C2", alpha=0.7)
    for agent in simulation.agents():
        ax.add_patch(
            Circle(
                agent.location.xy,
                agent.state.radius,
                facecolor="C0",
                edgecolor="0.2",
                zorder=4,
            )
        )
    ax.set(xlabel="x / m", ylabel="y / m")
```

### Walking towards the target

Like a built-in model, a Python model has a model and a model state, as
explained in {ref}`Model and model state`. Each is a class of its own:

- The **model state** holds the values of one agent. While any class works,
  a frozen dataclass is a good choice, because its instances should not be
  changed directly.
- The **model** subclasses {class}`~jupedsim.CustomOperationalModel` and
  implements {meth}`~jupedsim.CustomOperationalModel.compute_next_state`.
  Parameters shared by all agents go to its constructor.

(compute-next-state)=

In every iteration, the simulation calls `compute_next_state(state, step)`
once per agent. `state` is the agent's current model state and `step` an
{class}`~jupedsim.AgentStep`, which describes what the agent perceives in
this iteration. The method returns the agent's new state and its horizontal
movement `(dx, dy)` in this iteration.

Our first model only has the driving term of the social force model. It
accelerates the agent towards its desired velocity, the desired speed
$v_0$ along the route direction $\mathbf{e}$, within the reaction time
$\tau$:

$$\mathbf{a} = \frac{v_0\,\mathbf{e} - \mathbf{v}}{\tau}$$

```{code-cell} python
@dataclasses.dataclass(frozen=True)
class SimpleSocialForceState:
    velocity: tuple[float, float] = (0.0, 0.0)
    desired_speed: float = 1.2
    radius: float = 0.2


class DrivingForceModel(jps.CustomOperationalModel):
    def __init__(self, reaction_time=0.5):
        self.reaction_time = reaction_time

    def acceleration(self, state, step):
        desired_velocity = state.desired_speed * np.array(step.route_orientation)
        return (desired_velocity - state.velocity) / self.reaction_time

    def compute_next_state(self, state, step):
        velocity = state.velocity + self.acceleration(state, step) * step.dt
        new_state = dataclasses.replace(state, velocity=tuple(velocity))
        return new_state, tuple(velocity * step.dt)
```

`step.route_orientation` is the unit vector along the route to the agent's
next target and `step.dt` the duration of the iteration in seconds, which you
set when {ref}`creating the simulation <creating-a-simulation>`. A model
implementation is not allowed to change `state`. Instead, it returns a new
state. Here we use `dataclasses.replace()` to do so.

You pass a Python model and its states to the simulation like any built-in
model:

```{code-cell} python
simulation = jps.Simulation(model=DrivingForceModel(), geometry=geometry)
add_agents(simulation, SimpleSocialForceState())
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Twelve paths run straight from the left part of the room towards the corridor and merge into one line. The agents overlap in front of and inside the corridor."}, "figure": {"caption": "With the driving term only, the agents walk straight to the exit and overlap."}}

run_and_plot(simulation)
```

The agents walk straight to the exit and overlap, because the model does not
know about neighbors and walls yet. We will fix this in the next section.

### Keeping distance to neighbors and walls

The second model adds a repulsion from neighbors and walls that decreases
exponentially with the gap between the agent and the other agent or wall.
The agent perceives its surroundings relative to its own position:

- {meth}`~jupedsim.AgentView.other_agents_in_range` returns the neighbors
  within a radius. `relative_position` points from the agent to the neighbor,
  `state` is the neighbor's model state. Typically, neighbors are filtered
  by visibility. The code below does this by passing
  {meth}`~jupedsim.AgentView.no_geometry_between` as a filter.
- {meth}`~jupedsim.AgentView.walls_in_range` returns the walls within a
  distance. `distance` is the distance to the closest point of the wall,
  `normal` the unit vector from the wall towards the agent.

```{code-cell} python
class SimpleSocialForceModel(DrivingForceModel):
    def __init__(self, reaction_time=0.5, strength=3.0, force_range=0.2):
        super().__init__(reaction_time)
        self.strength = strength
        self.force_range = force_range

    def repulsion(self, gap):
        return self.strength * np.exp(-gap / self.force_range)

    def acceleration(self, state, step):
        acceleration = super().acceleration(state, step)
        for neighbor in step.other_agents_in_range(2.0, step.no_geometry_between):
            offset = np.array(neighbor.relative_position)
            distance = np.linalg.norm(offset)
            gap = distance - state.radius - neighbor.state.radius
            acceleration -= self.repulsion(gap) * offset / distance
        for wall in step.walls_in_range(1.0):
            gap = wall.distance - state.radius
            acceleration += self.repulsion(gap) * np.array(wall.normal)
        return acceleration
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Twelve paths run from the left part of the room towards the corridor. The agents keep their distance to each other and queue in front of the corridor."}, "figure": {"caption": "With the repulsion from neighbors and walls, the agents keep their distance and queue in front of the corridor."}}

simulation = jps.Simulation(model=SimpleSocialForceModel(), geometry=geometry)
add_agents(simulation, SimpleSocialForceState())
run_and_plot(simulation)
```

```{important}
`compute_next_state()` for any agent is based on the `state` at the start of
the iteration. This includes the states of the neighbors. Therefore, the result
does not depend on the order in which the agents are computed.
```

### Adding random fluctuations

Some models need random numbers, for example to free agents that are stuck.
The built-in {class}`~jupedsim.AnticipationVelocityModel` and
{class}`~jupedsim.WarpDriverModel` do so. At the same time, a simulation has
to be reproducible: the same input and the same seed must give the same
result. Our third model adds a random acceleration and shows how to achieve
both.

To make the simulation reproducible, the random numbers have to depend on a
seed. If each agent has its own random number stream instead of one
generator for the whole model, its numbers depend only on its own stream,
not on the order in which the agents are computed. Both built-in models
above work the same way.

{meth}`~jupedsim.CustomOperationalModel.seed_agent_state` is the place to
create the stream. The simulation calls it once for every agent you add, in
the order of the `add_agent()` calls, and the agent starts with the state it
returns:

```{code-cell} python
@dataclasses.dataclass(frozen=True)
class NoisySocialForceState(SimpleSocialForceState):
    rng: np.random.Generator | None = dataclasses.field(
        default=None, compare=False, repr=False
    )


class NoisySocialForceModel(SimpleSocialForceModel):
    def __init__(self, seed, noise=0.3, **kwargs):
        super().__init__(**kwargs)
        self.noise = noise
        self.seeds = np.random.SeedSequence(seed)

    def seed_agent_state(self, state):
        rng = np.random.default_rng(self.seeds.spawn(1)[0])
        return dataclasses.replace(state, rng=rng)

    def acceleration(self, state, step):
        acceleration = super().acceleration(state, step)
        # 1/sqrt(dt) keeps the effect of the noise over time
        # the same for any step size.
        fluctuation = self.noise / np.sqrt(step.dt) * state.rng.standard_normal(2)
        return acceleration + fluctuation
```

Drawing a number advances the generator in the state. This is the one
change of a state in place that is safe, because only the agent itself
draws from its stream.

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Twelve wavy paths run from the left part of the room towards the corridor. The agents keep their distance to each other."}, "figure": {"caption": "With random fluctuations, the paths become irregular."}}

simulation = jps.Simulation(model=NoisySocialForceModel(seed=1), geometry=geometry)
add_agents(simulation, NoisySocialForceState())
run_and_plot(simulation)
```

The same seed gives the same result, a different seed a different one:

```{code-cell} python
def positions_after_3s(seed):
    simulation = jps.Simulation(
        model=NoisySocialForceModel(seed=seed), geometry=geometry
    )
    add_agents(simulation, NoisySocialForceState())
    simulation.iterate(300)
    _, xyz, _ = simulation.agent_locations()
    return xyz


print(np.array_equal(positions_after_3s(1), positions_after_3s(1)))
print(np.array_equal(positions_after_3s(1), positions_after_3s(2)))
```

### Validating new agents

When you add an agent, the simulation calls the model's
{meth}`~jupedsim.CustomOperationalModel.check_model_constraint`, before
`seed_agent_state()`. This lets the model check whether the agent can start
at its position. A typical check is whether the agent overlaps with a
neighbor or a wall. To reject the agent, the method raises an
exception, which `add_agent()` passes on. The method receives an
{class}`~jupedsim.AgentView`, which offers the same queries of the
surroundings as `step` does for
[`compute_next_state()`](#compute-next-state).

```{code-cell} python
class ValidatedSocialForceModel(NoisySocialForceModel):
    def check_model_constraint(self, state, view):
        for neighbor in view.other_agents_in_range(2.0):
            distance = np.linalg.norm(neighbor.relative_position)
            if distance < state.radius + neighbor.state.radius:
                raise ValueError(
                    f"Agent overlaps with a neighbor {distance:.2f} m away"
                )
        if view.walls_in_range(state.radius):
            raise ValueError("Agent overlaps with a wall")
```

Given our implementation above, an agent placed 0.1 m next to another one is
rejected:

```{code-cell} python
simulation = jps.Simulation(
    model=ValidatedSocialForceModel(seed=1), geometry=geometry
)
route = add_agents(simulation, NoisySocialForceState())
x, y = start_positions[0]
try:
    simulation.add_agent(
        room.at(x + 0.1, y), route=route, state=NoisySocialForceState()
    )
except ValueError as error:
    print(error)
```

## Rules

- Never change a state in place, neither the agent's nor a neighbor's.
  Return a new state from `compute_next_state()`. Returning `state` itself
  raises an error.
- The `step` and everything you get from it are valid only during the call.
  Do not store them.
- Do not change the simulation from within the model: adding or removing
  agents or updating their navigation raises {class}`~jupedsim.SimulationError`.

## Community models

The module `jupedsim.models` contains Python models contributed by the
community. They are not maintained or validated by the *JuPedSim* team.
The
[README](https://github.com/PedestrianDynamics/jupedsim/blob/master/python_modules/jupedsim/jupedsim/models/README.md)
lists the models with their publications. The docstring of each model
provides equations, parameters and known limitations.

## Going further

- A complete Python social force model, with body force and friction:
  [`pysocial_force.py`](https://github.com/PedestrianDynamics/jupedsim/blob/master/python_modules/jupedsim_examples/jupedsim_examples/models/pysocial_force.py).
- A minimal model in the Cookbook:
  {ref}`Write your own movement model in Python`.
- To delegate to a built-in model, see
  {meth}`~jupedsim.AgentStep.with_neighbor_state_mapping` and
  {meth}`~jupedsim.CustomOperationalModel.seed_agent_state`.
- To contribute a model to `jupedsim.models`, see its
  [README](https://github.com/PedestrianDynamics/jupedsim/blob/master/python_modules/jupedsim/jupedsim/models/README.md).
