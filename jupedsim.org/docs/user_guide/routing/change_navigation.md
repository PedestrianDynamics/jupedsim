---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Change an agent's navigation during the simulation

During a simulation, you can change the route an agent follows, steer it
to a location, or update the speed field that guides it toward its
current route target. See {doc}`index` for how routes, floor fields, and
direct steering work together.

## Change an agent's route or current target

Use {meth}`~jupedsim.Agent.update_navigation` to change where an agent is heading
between calls to {meth}`~jupedsim.Simulation.iterate`. The agent’s
{attr}`~jupedsim.Agent.current_target` updates immediately. The simulation
uses the new target in the next iteration.

### Switch to another route

Pass `route=` to switch to a registered route. Its transition from
{data}`~jupedsim.AGENT_LOCATION` chooses the first target.

In this example, three agents initially head toward the east exit. After
300 iterations, or 3 s at the default time step, we redirect them to the
west exit.

```{code-cell} python
:tags: [hide-input]

from io import BytesIO

import jupedsim as jps
import shapely
from IPython.display import Image, display
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Circle

from jupedsim.internal.notebook_utils import plot_simulation

builder = jps.GeometryBuilder()
room = builder.add_region(polygon=shapely.box(0, 0, 20, 10), height=0.0)
geometry = builder.build()


def new_simulation():
    simulation = jps.Simulation(model=jps.CollisionFreeSpeedModel(), geometry=geometry)
    east_exit = simulation.add_target(
        jps.Exit([(shapely.box(19, 4, 20, 6), room)]), name="east exit"
    )
    west_exit = simulation.add_target(
        jps.Exit([(shapely.box(0, 4, 1, 6), room)]), name="west exit"
    )
    return simulation, east_exit, west_exit


def run_and_record(simulation, *, max_iterations, stop_after_arrival_of=None):
    paths = {agent.id: [agent.location.xy] for agent in simulation.agents()}
    arrivals = []
    removals = []
    for step in range(0, max_iterations, 10):
        if simulation.agent_count() == 0:
            break
        simulation.iterate(count=min(10, max_iterations - step))
        batch_arrivals = simulation.reached_targets()
        arrivals.extend(batch_arrivals)
        removals.extend(simulation.removed_agents())
        for record in batch_arrivals:
            paths[record.agent_id].append(record.location.xy)
        ids, positions, _ = simulation.agent_locations()
        for agent_id, (x, y, _) in zip(ids, positions, strict=True):
            paths[int(agent_id)].append((x, y))
        if any(record.agent_id == stop_after_arrival_of for record in batch_arrivals):
            break
    return paths, arrivals, removals


def plot_setup(simulation):
    ax = plot_simulation(simulation, ax=Figure().subplots())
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
    return ax


def plot_paths(ax, paths, *, color, linestyle="-", zorder=2):
    for path in paths.values():
        ax.plot(*zip(*path), color=color, linestyle=linestyle, zorder=zorder)


def display_plot(ax):
    ax.set(xlabel="x / m", ylabel="y / m")
    output = BytesIO()
    ax.figure.savefig(output, format="png", dpi="figure", bbox_inches="tight")
    display(Image(data=output.getvalue()))


simulation, east_exit, west_exit = new_simulation()
to_east = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, east_exit)])
to_west = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, west_exit)])
agents = [simulation.add_agent(room.at(8, y), route=to_east) for y in (3, 5, 7)]
ax = plot_setup(simulation)
```

```{code-cell} python
with simulation:
    before, _, _ = run_and_record(simulation, max_iterations=300)
    switch_time = simulation.elapsed_time()
    previous_target = agents[0].current_target.name
    for agent in agents:
        agent.update_navigation(route=to_west)
    new_target = agents[0].current_target.name

    after, _, removals = run_and_record(simulation, max_iterations=3000)
    exits_used = [(record.agent_id, record.exit.name) for record in removals]
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Three agents start in the middle of the room and head east along dashed paths. At the crosses, they switch to solid paths leading to the west exit."}, "figure": {"caption": "After 3 s, all three agents switch routes and head to the west exit. Crosses mark their positions when their navigation is updated."}}

plot_paths(ax, after, color="C2")
plot_paths(ax, before, color="C3", linestyle="--", zorder=3)
ax.scatter(*zip(*(path[-1] for path in before.values())), marker="x", color="0.2", zorder=5)
ax.legend(
    handles=[
        Line2D([], [], color="C3", linestyle="--", label="Toward east exit"),
        Line2D([], [], color="C2", label="Toward west exit"),
    ],
    loc="upper center",
    ncols=2,
)
display_plot(ax)
```

The saved removal records show which exit each agent used.

```{code-cell} python
print(f"At {switch_time:.1f} s, the target changes from {previous_target} to {new_target}.")
for agent_id, exit_name in exits_used:
    print(f"Agent {agent_id} left through the {exit_name}.")
```

Recipe: {ref}`Change an agent's route during the run`.

### Choose the next target on a route

When switching routes, pass `route=` and `first_target=` to join the new
route at a specific target. Pass `first_target=` on its own to jump to
another target on the current route. In either case, the target must
belong to the route the agent will follow.

Here an agent starts toward the west exit. After 200 iterations (2 s at
the default time step), it joins a new route at waypoint B, skipping
waypoint A. After another 200 iterations, it skips waypoint B and heads
directly to the east exit.

```{code-cell} python
:tags: [hide-input]

simulation, east_exit, west_exit = new_simulation()
waypoint_a = simulation.add_target(
    jps.Waypoint([(shapely.box(5, 7, 7, 9), room)]), name="waypoint A"
)
waypoint_b = simulation.add_target(
    jps.Waypoint([(shapely.box(11, 1, 13, 3), room)]), name="waypoint B"
)
```

```{code-cell} python
to_west = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, west_exit)])
via_waypoints = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint_a),
        jps.FixedTransition(waypoint_a, waypoint_b),
        jps.FixedTransition(waypoint_b, east_exit),
    ]
)
agent = simulation.add_agent(room.at(8, 5), route=to_west)
```

```{code-cell} python
:tags: [hide-input]

ax = plot_setup(simulation)
```

```{code-cell} python
with simulation:
    toward_west, _, _ = run_and_record(simulation, max_iterations=200)
    agent.update_navigation(route=via_waypoints, first_target=waypoint_b)
    first_target_name = agent.current_target.name

    toward_b, _, _ = run_and_record(simulation, max_iterations=200)
    agent.update_navigation(first_target=east_exit)
    next_target_name = agent.current_target.name

    toward_east, _, _ = run_and_record(simulation, max_iterations=3000)
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "An agent starts in the middle of the room and heads left toward the west exit. At the first cross it turns toward waypoint B. At the second cross it turns toward the east exit, bypassing both waypoint areas."}, "figure": {"caption": "Crosses mark the switch to waypoint B at 2 s and the jump to the east exit at 4 s."}}

plot_paths(ax, toward_west, color="C3", linestyle="--", zorder=3)
plot_paths(ax, toward_b, color="C0")
plot_paths(ax, toward_east, color="C2")
switch_positions = [toward_west[agent.id][-1], toward_b[agent.id][-1]]
ax.scatter(*zip(*switch_positions), marker="x", color="0.2", zorder=5)
ax.legend(
    handles=[
        Line2D([], [], color="C3", linestyle="--", label="Toward west exit"),
        Line2D([], [], color="C0", label="Toward waypoint B"),
        Line2D([], [], color="C2", label="Toward east exit"),
    ],
    loc="upper center",
    ncols=3,
)
display_plot(ax)
```

```{code-cell} python
print(f"After switching routes, the agent heads to {first_target_name}.")
print(f"After jumping ahead, the agent heads to the {next_target_name}.")
```

```{important}
Update an agent's navigation before it reaches its exit. Once
{attr}`~jupedsim.Agent.leaving` is true, the agent is scheduled for removal
and its navigation can no longer be updated.
```

## Steer an agent to a location

Pass `steer_to=` with a {class}`~jupedsim.Location` to send an agent to a
specific point on the walkable surface. You can set it in
{meth}`~jupedsim.Simulation.add_agent` or change it with
{meth}`~jupedsim.Agent.update_navigation`. The agent follows a shortest path to the
point, and {attr}`~jupedsim.Agent.route` is `None` while it is being steered.

Use {meth}`~jupedsim.Simulation.reached_targets` to detect when the agent
arrives. The record’s `target` is the requested location, and its
`location` is where the agent was when arrival was detected. After
arrival, you can give the agent another location or send it onto a route
with `update_navigation(route=...)`.

In this example, an agent starts on a route to the east exit. We steer it step by step
to two locations, waiting for an arrival record at each
one, then put it back on the route to the exit.

```{code-cell} python
:tags: [hide-input]

simulation, east_exit, _ = new_simulation()
to_east = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, east_exit)])
agent = simulation.add_agent(room.at(3, 3), route=to_east)
ax = plot_setup(simulation)
```

```{code-cell} python
destinations = [room.at(5, 7), room.at(11, 8)]
steered_paths = []
steering_arrivals = []

with simulation:
    before, _, _ = run_and_record(simulation, max_iterations=100)
    for destination in destinations:
        agent.update_navigation(steer_to=destination)
        paths, arrivals, _ = run_and_record(
            simulation, max_iterations=1500, stop_after_arrival_of=agent.id
        )
        if not arrivals:
            raise RuntimeError("The agent did not reach the steering location.")
        steered_paths.append(paths)
        steering_arrivals.extend(arrivals)

    agent.update_navigation(route=to_east)
    after, _, removals = run_and_record(simulation, max_iterations=3000)
    exits_used = [(record.agent_id, record.exit.name) for record in removals]
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "An agent starts in the lower left. Teal paths show route following at the start and near the east exit. Orange paths connect the agent’s two direct steering locations."}, "figure": {"caption": "The agent follows a route, visits two locations using direct steering, and resumes its route to the east exit. Crosses mark the steering locations."}}

plot_paths(ax, before, color="C2")
for paths in steered_paths:
    plot_paths(ax, paths, color="C3")
plot_paths(ax, after, color="C2")
ax.scatter(*zip(*(destination.xy for destination in destinations)), marker="x", color="0.2")
ax.legend(
    handles=[
        Line2D([], [], color="C2", label="Route following"),
        Line2D([], [], color="C3", label="Direct steering"),
    ],
    loc="upper left",
)
display_plot(ax)
```

```{code-cell} python
for record in steering_arrivals:
    x, y = record.target.xy
    print(f"Agent {record.agent_id} reached ({x:g}, {y:g}) at {record.time:.2f} s.")
for agent_id, exit_name in exits_used:
    print(f"Agent {agent_id} resumed its route and left through the {exit_name}.")
```

An agent steered to a location stays in the simulation after arrival.
Use {meth}`~jupedsim.Simulation.mark_agent_for_removal` to remove it at the
start of the next iteration, or assign a route that leads to the next target.

Recipe: {ref}`Steer an agent to a location without a route`.

(changing-wayfinding)=
## Change wayfinding with a speed field

For agents following a route, the speed field sets the assumed walking
speeds used to calculate the floor field. Reducing the assumed speed in an
area makes travel through it take longer in the floor field. Agents may
then take a different path to the same target. The movement model still
determines how fast the agents walk.

Use {meth}`~jupedsim.Simulation.default_speed_fields` to read the speed
grid for a region, then pass the modified values to
{meth}`~jupedsim.Simulation.set_default_speed_field` between iterations.
The change affects targets that use the region’s default speed field.
Their floor fields are recomputed when next needed.

In this example, an agent starts toward the east exit. After 3 s, we
reduce the assumed speed in a rectangle ahead of the agent to 10% of the
default. The plot compares its path with a run using the original field.

```{code-cell} python
:tags: [hide-input]

import numpy as np

simulation, east_exit, _ = new_simulation()
to_east = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, east_exit)])
agent = simulation.add_agent(room.at(2, 5), route=to_east)
ax = plot_setup(simulation)

baseline_simulation, baseline_exit, _ = new_simulation()
baseline_route = baseline_simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, baseline_exit)]
)
baseline_simulation.add_agent(room.at(2, 5), route=baseline_route)
with baseline_simulation:
    baseline, _, _ = run_and_record(baseline_simulation, max_iterations=3000)
```

```{code-cell} python
with simulation:
    before_update, _, _ = run_and_record(simulation, max_iterations=300)
    update_location = agent.location
    time_before = simulation.travel_time(east_exit, update_location)

    grid = simulation.default_speed_fields()[room]
    x, y = grid.cell_centers
    in_slow_area = (8 < x) & (x < 12) & (3 < y) & (y < 9)
    speeds = np.where(in_slow_area, 0.1, 1.0) * grid.values
    simulation.set_default_speed_field(room, speeds)
    time_after = simulation.travel_time(east_exit, update_location)

    after_update, _, _ = run_and_record(simulation, max_iterations=3000)
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Both paths start on the left and end at the east exit. The dotted path crosses the shaded rectangle. The solid path turns below it after the speed field is updated at the cross."}, "figure": {"caption": "Updating the speed field sends the agent around the slow area on its way to the same exit. The cross shows where the agent was when the field changed."}}

from matplotlib.patches import Rectangle

ax.add_patch(Rectangle((8, 3), 4, 6, facecolor="C3", edgecolor="C3", alpha=0.25))
plot_paths(ax, baseline, color="0.35", linestyle=":", zorder=3)
plot_paths(ax, before_update, color="C2")
plot_paths(ax, after_update, color="C2")
ax.scatter(*update_location.xy, marker="x", color="0.2", zorder=5)
ax.legend(
    handles=[
        Line2D([], [], color="0.35", linestyle=":", label="Original speed field"),
        Line2D([], [], color="C2", label="Speed field updated during the run"),
    ],
    loc="upper center",
    bbox_to_anchor=(0.5, 1.13),
    ncols=2,
)
display_plot(ax)
```

```{code-cell} python
print(f"Estimated travel time before the update: {time_before:.1f} s")
print(f"Estimated travel time after the update: {time_after:.1f} s")
```

See {doc}`advanced_navigation` for inspecting floor fields, setting speeds for a
single target, and updating speeds for congestion.

Recipe: {ref}`Make agents walk around a slow area`.
