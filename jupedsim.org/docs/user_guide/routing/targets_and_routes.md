---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Targets and transitions

A route tells an agent which targets to visit. This page shows how to
create targets, connect them with fixed transitions, and inspect which
targets have been reached during a simulation.

## Create and assign a route

The following example uses a 20 m × 10 m room. We add two agents that follow
different routes. Agent A moves directly to the exit. Agent B takes a
detour via a waypoint and then moves to the exit.

Use {meth}`~jupedsim.Simulation.add_target` to add a target to the
simulation. It accepts an {class}`~jupedsim.Exit` or a
{class}`~jupedsim.Waypoint`. Define each area for the targets as a polygon paired with
the region where it is located. You can pass the polygon as a Shapely
polygon or a sequence of vertices. In this example, both targets have
one area. Keep the returned {class}`~jupedsim.RouteTarget` handles to
use them when defining transitions.

```{code-cell} python
:tags: [hide-input]

import jupedsim as jps
import shapely

builder = jps.GeometryBuilder()
room = builder.add_region(polygon=shapely.box(0, 0, 20, 10), height=0.0)
geometry = builder.build()
waypoint_area = shapely.box(8, 6, 10, 8)


def new_simulation():
    return jps.Simulation(model=jps.CollisionFreeSpeedModel(), geometry=geometry)
```

```{code-cell} python
simulation = new_simulation()
east_exit_area = shapely.box(19, 4, 20, 6)
top_waypoint_area = shapely.box(8, 8, 10, 9.5)
east_exit = simulation.add_target(
    jps.Exit([(east_exit_area, room)]), name="east exit"
)
waypoint = simulation.add_target(
    jps.Waypoint([(top_waypoint_area, room)]), name="waypoint"
)
```

A target area must overlap with its region. JuPedSim uses the part inside the
walkable area.

```{important}
Make each area large enough for agents to enter, especially when it is located
next to a wall. If the area is too small or occupied by other agents,
agents heading toward it will keep trying to reach it and crowd around it.
```

Once you have defined the targets, connect them by transitions and add
those transitions to a route.
Pass the list of transitions to {meth}`~jupedsim.Simulation.add_route`.
The transition from {data}`~jupedsim.AGENT_LOCATION` sets the first target.
The route through the waypoint adds a second transition to the exit.


```{code-cell} python
to_exit = simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, east_exit)], name="direct"
)
via_waypoint = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint),
        jps.FixedTransition(waypoint, east_exit),
    ],
    name="via waypoint",
)
```

Now add each agent to the simulation with its assigned route.

```{code-cell} python
agent_a = simulation.add_agent(room.at(7, 1), route=to_exit, name="Agent A")
agent_b = simulation.add_agent(room.at(2, 7), route=via_waypoint, name="Agent B")
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Agent A starts near the bottom and takes the solid path to the east exit. Agent B starts on the left and takes the dashed path through the waypoint at the top. Labeled circles show both agents at their actual size."}, "figure": {"caption": "Two routes to one exit. Agent B visits the waypoint on its route."}}

def run_and_record_paths(
    simulation, *, max_iterations, sample_every=10, include_arrival_positions=True
):
    paths = {agent.id: [agent.location.xy] for agent in simulation.agents()}

    for step in range(0, max_iterations, sample_every):
        if simulation.agent_count() == 0:
            break
        simulation.iterate(count=min(sample_every, max_iterations - step))
        if include_arrival_positions:
            for record in simulation.reached_targets():
                paths[record.agent_id].append(record.location.xy)
        ids, positions, _ = simulation.agent_locations()
        for agent_id, (x, y, _) in zip(ids, positions, strict=True):
            paths[int(agent_id)].append((x, y))

    return paths


from io import BytesIO
from itertools import cycle

from IPython.display import Image, display
from matplotlib.figure import Figure
from matplotlib.patches import Circle

from jupedsim.internal.notebook_utils import plot_simulation


def plot_agent_circles(simulation):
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


def plot_route_setup(simulation):
    ax = plot_agent_circles(simulation)
    route_labels = {}
    for agent in simulation.agents():
        ax.annotate(
            agent.name, agent.location.xy, xytext=(0, 7), textcoords="offset points",
            ha="center", va="bottom",
        )
        route_labels[agent.id] = agent.route.name
    return ax, route_labels


def plot_agent_paths(ax, paths, *, route_labels=None, alpha=None):
    route_labels = route_labels or {}
    styles = dict(zip(dict.fromkeys(route_labels.values()), cycle(("-", "--"))))
    for agent_id, path in paths.items():
        label = route_labels.get(agent_id)
        ax.plot(
            *zip(*path), color="C2", linestyle=styles.get(label, "-"), label=label, alpha=alpha
        )
    ax.set(xlabel="x / m", ylabel="y / m")
    if route_labels:
        handles, labels = ax.get_legend_handles_labels()
        entries = dict(zip(labels, handles, strict=True))
        ax.legend(entries.values(), entries.keys(), loc="upper right", ncols=2)


def display_plot(ax):
    output = BytesIO()
    ax.figure.savefig(output, format="png", dpi="figure", bbox_inches="tight")
    display(Image(data=output.getvalue()))


ax, route_labels = plot_route_setup(simulation)
with simulation:
    paths = run_and_record_paths(simulation, max_iterations=3000)

plot_agent_paths(ax, paths, route_labels=route_labels)
display_plot(ax)
```

## Set an agent's first target

Agents can follow the same route and enter it at different targets.
We adapt the previous example so that both agents share one route.
Specify `first_target=` in {meth}`~jupedsim.Simulation.add_agent` to set
the target at which the agent enters the route.
Agent A joins the route at the exit target and heads straight there.
Agent B joins through the initial entry transition and visits the waypoint
first.

```{code-cell} python
:tags: [hide-input]

def new_waypoint_simulation():
    simulation = new_simulation()
    east_exit = simulation.add_target(
        jps.Exit([(east_exit_area, room)]), name="east exit"
    )
    waypoint = simulation.add_target(
        jps.Waypoint([(top_waypoint_area, room)]), name="waypoint"
    )
    route = simulation.add_route(
        [
            jps.FixedTransition(jps.AGENT_LOCATION, waypoint),
            jps.FixedTransition(waypoint, east_exit),
        ],
        name="via waypoint",
    )
    return simulation, route, east_exit


simulation, via_waypoint, east_exit = new_waypoint_simulation()
```

```{code-cell} python
agent_a = simulation.add_agent(
    room.at(7, 1), route=via_waypoint, first_target=east_exit, name="Agent A"
)
agent_b = simulation.add_agent(room.at(2, 7), route=via_waypoint, name="Agent B")
```

The agents take the same paths as before. They now follow the same route
and head to different first targets.

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Agent A heads directly to the east exit. Agent B reaches the waypoint near the top of the room before heading to the same exit. Both paths use the same route."}, "figure": {"caption": "One route with different first targets. Agent A joins the route at the exit target."}}

ax, route_labels = plot_route_setup(simulation)
with simulation:
    paths = run_and_record_paths(simulation, max_iterations=3000)

plot_agent_paths(ax, paths, route_labels=route_labels)
display_plot(ax)
```

Recipe: {ref}`Start an agent in the middle of a route`.

## Create transitions

A {class}`~jupedsim.FixedTransition` has a source and a target.
It sends every agent reaching its source to the same next target. A source
can be a target that is being left or `AGENT_LOCATION`. Use `AGENT_LOCATION`
as the source for the transition that picks the first target when the
agent enters the route.

- Each route has exactly one transition from `AGENT_LOCATION`.
- A waypoint can have at most one outgoing transition **per route**. A
  round-robin or least-targeted transition can choose among several
  targets. See {doc}`route_branching` for examples.
- A waypoint without an outgoing transition ends the route, and the
  agent stays in the simulation. An exit ends the route and removes the
  agent at the start of the next iteration.

### Reuse a target in transitions

Targets can be reused in several routes in the same simulation.
Each route defines its own outgoing transition from the target.

In this example, both agents head to the same waypoint from different
starting positions. After reaching it, Agent A continues to the west exit
and Agent B to the east exit, following different routes.

```{code-cell} python
:tags: [hide-input]
west_exit_area = shapely.box(0, 4, 1, 6)
simulation = new_simulation()
```

```{code-cell} python
shared = simulation.add_target(
    jps.Waypoint([(waypoint_area, room)]), name="shared waypoint"
)
west_exit = simulation.add_target(jps.Exit([(west_exit_area, room)]), name="west exit")
east_exit = simulation.add_target(jps.Exit([(east_exit_area, room)]), name="east exit")

entry = jps.FixedTransition(jps.AGENT_LOCATION, shared)
west_route = simulation.add_route(
    [entry, jps.FixedTransition(shared, west_exit)], name="west route"
)
east_route = simulation.add_route(
    [entry, jps.FixedTransition(shared, east_exit)], name="east route"
)

agent_a = simulation.add_agent(room.at(10, 2), route=west_route, name="Agent A")
agent_b = simulation.add_agent(room.at(15, 8), route=east_route, name="Agent B")
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Two paths approach the shared waypoint from different starting positions. Agent A follows the solid path from below the waypoint to the west exit. Agent B follows the dashed path from the upper right to the waypoint and then to the east exit."}, "figure": {"caption": "Two routes share one waypoint. Each route leads from the same waypoint to a different exit."}}

ax, route_labels = plot_route_setup(simulation)
with simulation:
    paths = run_and_record_paths(simulation, max_iterations=3000)

plot_agent_paths(ax, paths, route_labels=route_labels)
display_plot(ax)
```

### Create a loop

A route can return an agent to a waypoint it has already visited. In this
example, one agent follows a narrow corridor through four waypoints. The
transition from D back to A starts the next lap. The example stops after
40 seconds.

```{code-cell} python
:tags: [hide-input]

corridor = shapely.box(0, 0, 12, 7).difference(shapely.box(1, 1, 11, 6))
loop_builder = jps.GeometryBuilder()
loop_room = loop_builder.add_region(polygon=corridor, height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=loop_builder.build()
)
```

```{code-cell} python
waypoint_a = simulation.add_target(
    jps.Waypoint([(shapely.box(11.1, 0.1, 11.9, 0.9), loop_room)]), name="A"
)
waypoint_b = simulation.add_target(
    jps.Waypoint([(shapely.box(11.1, 6.1, 11.9, 6.9), loop_room)]), name="B"
)
waypoint_c = simulation.add_target(
    jps.Waypoint([(shapely.box(0.1, 6.1, 0.9, 6.9), loop_room)]), name="C"
)
waypoint_d = simulation.add_target(
    jps.Waypoint([(shapely.box(0.1, 0.1, 0.9, 0.9), loop_room)]), name="D"
)
loop = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint_a),
        jps.FixedTransition(waypoint_a, waypoint_b),
        jps.FixedTransition(waypoint_b, waypoint_c),
        jps.FixedTransition(waypoint_c, waypoint_d),
        jps.FixedTransition(waypoint_d, waypoint_a),
    ]
)
agent = simulation.add_agent(loop_room.at(3, 0.5), route=loop)
max_iterations = 4000  # 40 s at the default time step
```

```{code-cell} python
:tags: [hide-input]

ax = plot_agent_circles(simulation)
```

```{code-cell} python
with simulation:
    paths = run_and_record_paths(
        simulation, max_iterations=max_iterations, include_arrival_positions=False
    )
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "One circle marks the agent’s starting position in the lower corridor. Arrows show the route around the four corner waypoints, from A to B to C to D and back to A."}, "figure": {"caption": "The agent follows a loop through four waypoints. The circle shows the agent at its actual size at the start."}}

plot_agent_paths(ax, paths)
ax.text(paths[agent.id][0][0], 1.25, "Start", ha="center", va="bottom")
arrows = [
    ((5, 1.5), (7, 1.5)),
    ((10.5, 2.5), (10.5, 4.5)),
    ((7, 5.5), (5, 5.5)),
    ((1.5, 4.5), (1.5, 2.5)),
]
for start, end in arrows:
    ax.annotate("", xy=end, xytext=start, arrowprops={"arrowstyle": "->", "color": "C2"})
display_plot(ax)
```

```{important}
If you define a loop in your route graph, stop the simulation loop after a
specific time or send the agents to their next target with
{meth}`~jupedsim.Agent.update_navigation`.
Otherwise, the agents will keep following the loop.
```

## Create multi-area targets

Both waypoints and exits can contain several areas. Areas can be grouped
into one target when they are interchangeable for the route. Wayfinding
determines which area the agent reaches. The agent reaches the target as
soon as it reaches any of its areas. The floor field guides each agent
toward the area with the lowest estimated travel time from its current
location.

### Use multi-area exit target

In the following example, agents can leave the room through the west or
east exit. You can pass both `(area, region)` pairs to one
{class}`~jupedsim.Exit` and assign the same route to all 30 agents.

```{code-cell} python
simulation = new_simulation()
multi_area_exit = simulation.add_target(
    jps.Exit([(west_exit_area, room), (east_exit_area, room)]), name="exit"
)
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, multi_area_exit)])
positions = jps.distribute_by_number(
    polygon=shapely.box(0, 0, 20, 10),
    number_of_agents=30,
    distance_to_agents=0.8,
    distance_to_polygon=1.1,
    seed=10,
)
for x, y in positions:
    simulation.add_agent(room.at(x, y), route=route)
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Trajectories from 30 starting positions split between red door areas on the west and east walls."}, "figure": {"caption": "The 30 agents split between the west and east area of one exit target."}}

ax = plot_agent_circles(simulation)
with simulation:
    paths = run_and_record_paths(
        simulation, max_iterations=3000, sample_every=1, include_arrival_positions=False
    )

plot_agent_paths(ax, paths, alpha=0.7)
display_plot(ax)
```

Recipe: {ref}`Let agents take the nearest of several doors`.

### Use multi-area waypoint target

In this example, we place two areas halfway across the room, one near the
top and one near the bottom. Add both to one {class}`~jupedsim.Waypoint`.
Reaching either area triggers the same fixed transition to the east exit.

```{code-cell} python
simulation = new_simulation()
lower_area = shapely.box(9, 1, 11, 3)
upper_area = shapely.box(9, 7, 11, 9)
waypoint = simulation.add_target(
    jps.Waypoint([(lower_area, room), (upper_area, room)]), name="waypoint"
)
east_exit = simulation.add_target(jps.Exit([(east_exit_area, room)]), name="exit")
route = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint),
        jps.FixedTransition(waypoint, east_exit),
    ]
)
positions = jps.distribute_by_number(
    polygon=shapely.box(0, 0, 7.5, 10),
    number_of_agents=15,
    distance_to_agents=0.8,
    distance_to_polygon=0.5,
    seed=10,
)
for x, y in positions:
    simulation.add_agent(room.at(x, y), route=route)
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "15 trajectories start on the left, pass through either the upper or lower blue waypoint area, and converge at the red east exit."}, "figure": {"caption": "Agents pass through either area of the same waypoint and then continue to the east exit."}}

ax = plot_agent_circles(simulation)
with simulation:
    paths = run_and_record_paths(
        simulation, max_iterations=3000, sample_every=1, include_arrival_positions=False
    )

plot_agent_paths(ax, paths, alpha=0.7)
display_plot(ax)
```

### Identify which area an agent reached

In the waypoint example above, both areas produce arrival records for the
same target. Use the location reported by
{meth}`~jupedsim.Simulation.reached_targets` to tell the areas apart. In
the example, the lower area is located below `y = 5 m` and the upper area
lies above it.

```{code-cell} python
:tags: [hide-input]

simulation = new_simulation()
waypoint = simulation.add_target(
    jps.Waypoint([(lower_area, room), (upper_area, room)]), name="waypoint"
)
east_exit = simulation.add_target(jps.Exit([(east_exit_area, room)]), name="exit")
route = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint),
        jps.FixedTransition(waypoint, east_exit),
    ]
)
for x, y in positions:
    simulation.add_agent(room.at(x, y), route=route)
```

```{code-cell} python
def run_and_record_targets(simulation, *, max_iterations, record_removals=False):
    arrivals = list(simulation.reached_targets())
    removals = []

    for step in range(0, max_iterations, 10):
        if simulation.agent_count() == 0:
            break
        simulation.iterate(count=min(10, max_iterations - step))
        arrivals.extend(simulation.reached_targets())
        if record_removals:
            removals.extend(simulation.removed_agents())

    return arrivals, removals


with simulation:
    arrivals, _ = run_and_record_targets(simulation, max_iterations=3000)
```

```{code-cell} python
agents_by_area = {"upper": [], "lower": []}
for record in arrivals:
    if record.target == waypoint:
        area = "lower" if record.location.y < 5 else "upper"
        agents_by_area[area].append(record.agent_id)

for area, agent_ids in agents_by_area.items():
    ids = ", ".join(str(agent_id) for agent_id in sorted(agent_ids))
    print(f"Agents {ids} reached the {area} area.")
```

## Query targets and routes during a simulation

You can use {attr}`~jupedsim.Agent.route` and {attr}`~jupedsim.Agent.current_target`
to check an agent's route and where it is heading. Look up a registered
target by name or ID with {meth}`~jupedsim.Simulation.target`, or list all
targets with {meth}`~jupedsim.Simulation.targets`.

```{code-cell} python
:tags: [hide-input]

simulation, via_waypoint, east_exit = new_waypoint_simulation()
agent_a = simulation.add_agent(
    room.at(7, 1), route=via_waypoint, first_target=east_exit, name="Agent A"
)
agent_b = simulation.add_agent(room.at(2, 7), route=via_waypoint, name="Agent B")
```

```{code-cell} python
for agent in (agent_a, agent_b):
    print(
        f"{agent.name} follows {agent.route.name} "
        f"and heads to {agent.current_target.name}"
    )

target = simulation.target("east exit")
print(simulation.target(target.id) == east_exit)
print([target.name for target in simulation.targets()])
```

After each call to `iterate()`, {meth}`~jupedsim.Simulation.reached_targets`
reports arrivals with the agent ID, target, time, and location.
{meth}`~jupedsim.Simulation.removed_agents` reports when an agent was
removed and through which exit it left. An agent is removed at the start
of the iteration after it has reached the exit.

```{code-cell} python
agent_names = {agent.id: agent.name for agent in (agent_a, agent_b)}
target_names = {target: target.name for target in simulation.targets()}
# Reuse the helper from "Identify which area an agent reached".
with simulation:
    arrivals, removals = run_and_record_targets(
        simulation, max_iterations=3000, record_removals=True
    )
```

```{code-cell} python
for record in sorted(arrivals + removals, key=lambda record: record.time):
    if isinstance(record, jps.TargetReachedRecord):
        x, y = record.location.xy
        print(
            f"t = {record.time:.2f} s: {agent_names[record.agent_id]} "
            f"reached {target_names[record.target]} at ({x:.1f}, {y:.1f})"
        )
    else:
        print(
            f"t = {record.time:.2f} s: {agent_names[record.agent_id]} "
            f"left through {target_names[record.exit]}"
        )
```

When you advance several iterations in one call as above, the reports cover that
whole call. The next call replaces the records. An exit arrival and the
corresponding removal can have the same timestamp because the next
iteration starts where the previous one ended.
