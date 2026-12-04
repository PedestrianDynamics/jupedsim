---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

# Simulation and agents

A {class}`~jupedsim.Simulation` holds everything of a run: the geometry, the
pedestrian model, the targets and routes, and the agents. It advances in fixed
time steps. Between two steps, your script reads the agents and changes them:
adds new ones, gives them other parameters or another route. The simulation
keeps no history; to record the run, pass a trajectory writer, see
{doc}`output`.

For short solutions to single tasks, see the
{doc}`basics </cookbook/basics>` and {doc}`agents </cookbook/agents>` recipes.

## Setting up

A simulation needs a geometry and a model. This one is a hall of 12 m by 6 m
with a door of 1 m in the east wall. The door is an exit: agents that reach
it leave the simulation. The route sends every agent to the door; routes and
targets are explained in {doc}`routing`.

```{code-cell} python
import jupedsim as jps
import shapely
from jupedsim.internal.notebook_utils import plot_simulation

geo_builder = jps.GeometryBuilder()
hall = geo_builder.add_region(
    polygon=shapely.box(0, 0, 12, 6), height=0.0, name="hall"
)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    dt=0.01,
)
door = simulation.add_target(
    jps.Exit([(shapely.box(11.6, 2.5, 12, 3.5), hall)]), name="door"
)
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, door)])
```

The model is passed as an instance; the simulation takes it over, so create a
new one for every simulation. The geometry is not changed and can be shared.

## Agents

{meth}`~jupedsim.Simulation.add_agent` places an agent at a location and
gives it either a route or, for direct steering, a location to walk to. The
`distribute_*` functions compute start positions in an area:

```{code-cell} python
positions = jps.distribute_by_number(
    polygon=shapely.box(3, 0.5, 7, 5.5),
    number_of_agents=20,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    simulation.add_agent(hall.at(*position), route=route)

slow = simulation.add_agent(
    hall.at(1, 3),
    route=route,
    state=jps.CollisionFreeSpeedModelState(desired_speed=0.6),
    name="slow",
)
plot_simulation(simulation);
```

Every agent has a **state** with the parameters of the model, such as its
radius and desired speed. Without `state=`, an agent gets the defaults of the
model; {doc}`/pedestrian_models/index` lists the parameters of every model.
The state belongs to the model: with
{class}`~jupedsim.SocialForceModel`, an agent needs a
{class}`~jupedsim.SocialForceModelState`.

`add_agent` checks the new agent: its location must lie in the given region,
its state must be valid, and the model must allow the agent where it stands.
An agent too close to a wall or to another agent is rejected, and the
simulation stays unchanged:

```{code-cell} python
try:
    simulation.add_agent(hall.at(1.1, 3), route=route)
except jps.SimulationError as error:
    print(error)
```

Agents can be added at any time between two steps, not only before the first.

Recipes: {ref}`Place agents in an area`,
{ref}`Add agents during the run and remove them without an exit`.

## Agent handles

`add_agent` returns a handle to the agent. A handle holds only the simulation
and the agent's id; every access reads the agent from the simulation anew. So
a handle stays valid across iterations and always shows the current values:

```{code-cell} python
print(slow, slow.location, slow.current_target)
print(slow.state.desired_speed, slow.state.radius)
```

`location` is a snapshot: the value at the time it was read. Writing to
`state` changes the running agent, for example `slow.state.desired_speed =
1.0`. The parameters are checked only when an agent is added, not when you
change them later.

Handles also come from lookups:

- {meth}`~jupedsim.Simulation.agents` returns all agents,
  {meth}`~jupedsim.Simulation.agent` one agent by its id or name,
- {meth}`~jupedsim.Simulation.agents_in_range` and
  {meth}`~jupedsim.Simulation.agents_in_polygon` the agents near a location or
  inside an area,
- {meth}`~jupedsim.Simulation.agent_locations` returns no handles, but the
  ids, positions and regions of all agents as numpy arrays: much faster when
  you need everyone.

Once an agent has left the simulation, its handle raises
{class}`~jupedsim.NotFoundError`.

Recipes: {ref}`Change an agent's parameters during the run`,
{ref}`Find agents by position or name`.

## Running

{meth}`~jupedsim.Simulation.iterate` advances the simulation by one step of
`dt` seconds, or by `count` steps. There is no stop condition: your loop
decides how long to run, usually until all agents have left or a time has
passed. {meth}`~jupedsim.Simulation.elapsed_time` is the simulated time,
{meth}`~jupedsim.Simulation.iteration_count` the number of steps.

One iteration runs in this order:

1. Agents that reached an exit, or were marked for removal, are removed.
2. Every agent on a route that reached its target gets the next one.
3. The routing determines the direction to the target.
4. The model computes the next position and velocity of every agent. All
   agents see the positions before this step, so the order of the agents does
   not matter.
5. The clock advances by `dt`, and the targets reached in this step are
   recorded.

Agents move in jumps of their speed times `dt`. The default of 0.01 s is a
safe choice; what a larger `dt` does is explained in
{doc}`/understanding/time_step`.

## Leaving the simulation

An agent that reaches an exit leaves the simulation at the beginning of the
next iteration. Until then,
{attr}`Agent.leaving <jupedsim.Agent.leaving>` is true. To remove an agent
anywhere else, call {meth}`~jupedsim.Simulation.mark_agent_for_removal`.

The simulation reports both events after every
{meth}`~jupedsim.Simulation.iterate` call:

- {meth}`~jupedsim.Simulation.reached_targets`: which agent reached which
  target, when and where,
- {meth}`~jupedsim.Simulation.removed_agents`: which agent left, through which
  exit, and when.

The records cover only the most recent `iterate` call, so read them in the
loop. This loop runs until the hall is empty and collects the removal times:

```{code-cell} python
removal_times = []
with simulation:
    while simulation.agent_count() > 0:
        simulation.iterate()
        for record in simulation.removed_agents():
            removal_times.append(record.time)
            if record.agent_id == slow.id:
                print(f"The slow agent left through the {record.exit.name} "
                      f"after {record.time:.1f} s.")
```

Leaving the `with` block closes the simulation, and with it the trajectory
writer, if there is one. Without a `with` block, call
{meth}`~jupedsim.Simulation.close` when you are done. A closed simulation
cannot be read any more, not even its
{meth}`~jupedsim.Simulation.elapsed_time`, and neither can the handles in its
records. Read what you need before, as the loop above does with the name of
the exit.

```{code-cell} python
:tags: [hide-input]

import matplotlib.pyplot as plt

times = [0.0, *sorted(removal_times)]
fig, ax = plt.subplots(figsize=(6, 3))
ax.step(times, range(len(times) - 1, -1, -1), where="post")
ax.set_xlabel("time / s")
ax.set_ylabel("agents in the hall");
```

The 20 agents leave between 4 s and 9 s. The slow agent started behind them
and leaves long after.

## Messages and errors

Invalid input raises an error derived from
{class}`~jupedsim.SimulationError`, and the message says what is wrong. The
errors also derive from the matching Python error, so `except ValueError`
catches them as well:

| Error | Also a | Raised for |
|---|---|---|
| {class}`~jupedsim.InvalidValueError` | `ValueError` | a value out of range, an agent too close to a wall |
| {class}`~jupedsim.InvalidTypeError` | `TypeError` | an argument of the wrong type |
| {class}`~jupedsim.NotFoundError` | `KeyError` | an unknown id or name, an agent that has left |

The `distribute_*` functions
raise their own errors, such as {class}`~jupedsim.AgentNumberError` when not
all agents fit. {class}`~jupedsim.JupedsimInternalError` signals a bug in
*JuPedSim*; please [report it](https://github.com/PedestrianDynamics/jupedsim/issues).

Messages of the C++ core, such as warnings, go to callbacks that you set with
{func}`~jupedsim.set_warning_callback` and its siblings for debug, info and
error messages.

Recipes: {ref}`Receive log messages`, {ref}`Catch errors`.
