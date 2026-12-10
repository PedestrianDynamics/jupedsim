---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Simulation

The {class}`~jupedsim.Simulation` class is the core object to code a simulation.
It stores the {class}`~jupedsim.Geometry`, defines {class}`~jupedsim.Agent`s
and their start positions, targets and routes. It advances the simulation
in fixed time steps.

This page explains how to create, run and close a simulation and what happens
inside a simulation.

You can find short scripts for single tasks in the corresponding {doc}`Cookbook section </cookbook/basics>`.

(creating-a-simulation)=
## Creating a `Simulation` object

To create a {class}`~jupedsim.Simulation`, you need the following

| Parameter | Description | Where to find more information |
|---|---|---|
| `model` | Pedestrian model: Defining the model behavior | {doc}`agents/models` |
| `geometry` | Geometry: the area the agents walk on | {doc}`geometry/index` |
| `dt` | step size in seconds, default `0.01` | {doc}`/understanding/time_step` |
| `floorfield_options` | Parameters of the floor fields that lead agents to their targets; optional | {doc}`routing/index` |
| `trajectory_writer` | Writes the trajectories of the agents to a file; optional | {doc}`output` |


The following example creates a simulation with a 12 m × 6 m hall using a {class}`~jupedsim.CollisionFreeSpeedModel`:

```{code-cell} python
import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
hall = geo_builder.add_region(
    polygon=shapely.box(0, 0, 12, 6), height=0.0, name="hall"
)

simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
)
```

## JuPedSim logging

The C++ core of *JuPedSim* reports debug, info, warning and error messages
through callbacks, which you set with {func}`~jupedsim.set_warning_callback`
and its siblings. Without a callback, the messages are dropped.

```{code-cell} python
jps.set_debug_callback(print)
jps.set_info_callback(print)
jps.set_warning_callback(print)
jps.set_error_callback(print)
```

Recipe: {ref}`Receive log messages`.


## Necessary ingredients to run a simulation

Besides the simulation object, you need to define targets and routes
(see {doc}`routing/index`) as well as add agents (see {doc}`agents/index`) to
your simulation.
The following example adds an exit area at the east border and
an agent heading towards it. More information can be found in the recipe
{ref}`Run a minimal simulation`.

```{code-cell} python
from jupedsim.internal.notebook_utils import plot_simulation

exit_area = shapely.box(11.6, 2.5, 12, 3.5)
exit_target = simulation.add_target(jps.Exit([(exit_area, hall)]), name="exit")
route_to_exit = simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, exit_target)]
)
simulation.add_agent(hall.at(2, 3), route=route_to_exit)

plot_simulation(simulation);
```

## Running the simulation

{meth}`~jupedsim.Simulation.iterate` advances the simulation by one
iteration, or by `count` iterations. The simulation has no stop condition:
your loop decides how long it runs. There are two common stop conditions:

1. Stop after
   - a certain number of iterations, see
     {meth}`~jupedsim.Simulation.iteration_count`
   - a simulated time in seconds, see
     {meth}`~jupedsim.Simulation.elapsed_time`.
2. Stop after all agents have left the simulation, see
   {meth}`~jupedsim.Simulation.agent_count`.

Oftentimes you combine both in one loop:

```{code-cell} python
MAX_NUM_ITERATIONS = 100
while simulation.agent_count() > 0 and simulation.iteration_count() < MAX_NUM_ITERATIONS:
    simulation.iterate(count=5)
```

## Catching errors

Errors within *JuPedSim* are raised as {class}`~jupedsim.SimulationError`.
Where reasonable, the errors also derive from the matching Python error:

| Error | Alternative | Description |
|---|---|---|
| {class}`~jupedsim.InvalidValueError` | `ValueError` | a value out of range, an agent too close to a wall |
| {class}`~jupedsim.InvalidTypeError` | `TypeError` | an argument of the wrong type |
| {class}`~jupedsim.NotFoundError` | `KeyError` | an unknown id or name, an agent that has left |

```{code-cell} python
try:
    simulation.agent("nobody")
except jps.SimulationError as error:
    print(type(error).__name__, error)
```

```{Note}
A {class}`~jupedsim.JupedsimInternalError` signals a bug in *JuPedSim*.
Please [report it](https://github.com/PedestrianDynamics/jupedsim/discussions).
```

Recipe: {ref}`Catch errors`.


## Closing the simulation
It is best practice to {meth}`~jupedsim.Simulation.close` a simulation at the
end, which automatically closes any trajectory writer attached to it. A convenient
way is to use a `with` statement:

```{code-cell} python
MAX_TIME = 60
with simulation:
    while simulation.elapsed_time() < MAX_TIME:
        simulation.iterate()
```


```{note}
Any follow-up call on a closed simulation is rejected with an error.
```


## What happens within a single iteration

One call of `iterate()` runs these stages, in this order:

1. Agents that reached an {class}`exit <jupedsim.Exit>` in the previous
   iteration, or were
   {meth}`marked for removal <jupedsim.Simulation.mark_agent_for_removal>`,
   are removed.
2. Every agent on a {class}`route <jupedsim.Route>` that reached its
   {class}`target <jupedsim.RouteTarget>` gets its next target.
3. {doc}`Routing <routing/index>` determines for every agent the direction towards
   its target.
4. Every agent computes its next internal state and next position based on
   its routing direction, neighbors and walls nearby.
5. The clock advances by `dt`.
6. Agents that have reached their target are recorded.
7. If the simulation has a trajectory writer, it writes the current simulation
   state.

```{important}
- **All agents move at the same time.** In stage 4, every agent sees the
  positions of the others as it was at the start of the iteration without
  any update applied. This means that the order in which agents were added
  does not change the result.
- **An agent leaves at the start of the next iteration.** Marking an agent
  for removal or an agent reaching an exit takes effect at the start of the
  next iteration, not immediately.
```


## What you can do between iterations

Between two iterations, your script can

- add agents, mark agents for removal, change agents' parameters or send
  them elsewhere; see {doc}`agents/index` and {doc}`routing/index`,
- check which agents have reached a target or left the simulation in the
  last iteration, or find agents within a certain area; see
  {doc}`routing/targets_and_routes` and {doc}`agents/changing_agents`.

```{important}
- **Changes take effect in the next iteration.** An agent added, a route
  changed, or a speed changed between two iterations is part of the next one.
```


## Reproducible runs

A simulation is deterministic: the same script with the same version of
*JuPedSim* yields the same outcome.

```{note}
The ids of agents, targets and routes are unique within the Python process,
not within one simulation: a second simulation in the same process does not
use the same ids, but still creates the same results.
```
