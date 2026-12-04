---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

# Routing

Routing answers two questions for every agent: which target it heads for
next, and which path it takes to get there. In *JuPedSim*, **routes** decide the
first: networks of targets connected by transitions. **Way finding** decides
the second: agents on a route follow a floor field, steered agents the
shortest path.

This page explains both in one room. For short solutions to single tasks, see
the {doc}`routing recipes </cookbook/routing>`.

## The room

All examples on this page use a room of 20 m by 10 m with an obstacle in the
middle. `new_simulation()` builds a fresh simulation of it with the
collision-free speed model; the 30 start positions lie on the left.

```{code-cell} python
import jupedsim as jps
import shapely

room = shapely.box(0, 0, 20, 10).difference(shapely.box(8, 3, 12, 7))
start_positions = jps.distribute_by_number(
    polygon=shapely.box(0.5, 0.5, 5, 9.5),
    number_of_agents=30,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)


def new_simulation():
    geo_builder = jps.GeometryBuilder()
    region = geo_builder.add_region(polygon=room, height=0.0)
    simulation = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(), geometry=geo_builder.build()
    )
    return simulation, region
```

The drawings use two helpers: `run()` advances a simulation and records the
path of every agent and the exit it leaves through, `plot_paths()` draws the
paths, coloured by exit.

```{code-cell} python
:tags: [hide-input]

import collections

import matplotlib.pyplot as plt
import numpy as np
from jupedsim.internal.notebook_utils import plot_simulation


def run(simulation, seconds):
    paths = collections.defaultdict(list)
    exits = {}
    for _ in range(round(seconds / simulation.delta_time())):
        simulation.iterate()
        for record in simulation.removed_agents():
            exits[record.agent_id] = record.exit.name if record.exit else None
        if simulation.iteration_count() % 10 == 0:
            for agent in simulation.agents():
                paths[agent.id].append(agent.location.xy)
    return paths, exits


def plot_paths(simulation, paths, exits=None):
    ax = plot_simulation(simulation)
    names = sorted({name for name in (exits or {}).values() if name})
    colors = {name: f"C{i + 2}" for i, name in enumerate(names)}
    for agent_id, path in paths.items():
        color = colors.get((exits or {}).get(agent_id), "C5")
        ax.plot(*np.array(path).T, color=color, lw=0.8)
    for name, color in colors.items():
        ax.plot([], [], color=color, label=f"to {name}")
    if colors:
        ax.legend(loc="upper left", bbox_to_anchor=(1, 1))
    return ax
```

## Targets

A target is one or more areas, each in a region of the geometry. An agent
reaches a target when it stands in one of its areas; with several areas, it
heads for the one it reaches soonest. There are two kinds of targets:

- At a {class}`~jupedsim.Waypoint`, the agent moves on to the next target of
  its route.
- At an {class}`~jupedsim.Exit`, the agent leaves the simulation at the
  beginning of the next iteration.

```{code-cell} python
simulation, region = new_simulation()
waypoint = simulation.add_target(
    jps.Waypoint([(shapely.Point(10, 8.5).buffer(1), region)]), name="waypoint"
)
exit_ = simulation.add_target(
    jps.Exit([(shapely.box(19.5, 4, 20, 6), region)]), name="exit"
)
plot_simulation(simulation);
```

A target area must lie inside the walkable area, with enough room for agents
to step into it.

Recipe: {ref}`Let agents take the nearest of several doors`.

## Routes

A route is a directed network: the targets are its nodes, the **transitions**
its edges. A transition tells an agent that has reached a target which target
to head for next. The transition from {data}`~jupedsim.AGENT_LOCATION`
chooses the first target of an agent that joins the route. An agent leaves
the simulation at an exit, so exits are the last targets of a route.

A route with several targets. Agents join at the start; where arrows fork, a
transition chooses between several targets, and the numbers are the weights
of the round-robin transitions. A target can end more than one transition, like
the upper right exit:

```{code-cell} python
:tags: [hide-input]

nodes = {
    "start": ((0.4, 0.5), "start"),
    "w1": ((1.4, 2.3), "waypoint"),
    "w2": ((3.2, 3.0), "waypoint"),
    "w3": ((3.2, 1.7), "waypoint"),
    "w4": ((4.6, 0.6), "waypoint"),
    "e1": ((5.6, 2.7), "exit"),
    "e2": ((5.6, 1.7), "exit"),
    "e3": ((3.6, 0.0), "exit"),
    "e4": ((5.6, 0.0), "exit"),
}
# (from, to, kind, label)
edges = [
    ("start", "w1", "fixed", ""),
    ("w1", "w2", "round-robin", "1"),
    ("w1", "w3", "round-robin", "2"),
    ("w2", "e1", "fixed", ""),
    ("w3", "e1", "least-targeted", ""),
    ("w3", "e2", "least-targeted", ""),
    ("w3", "w4", "least-targeted", ""),
    ("w4", "e3", "round-robin", "1"),
    ("w4", "e4", "round-robin", "1"),
]
node_style = {"start": ("0.15", "start"), "waypoint": ("C0", "waypoint"), "exit": ("C1", "exit")}
edge_style = {
    "fixed": dict(color="0.45", linestyle="-"),
    "round-robin": dict(color="C2", linestyle="-"),
    "least-targeted": dict(color="C3", linestyle="--"),
}

fig, ax = plt.subplots(figsize=(7, 3.6))
ax.set_aspect("equal")
ax.set_axis_off()
for start, end, kind, label in edges:
    (x0, y0), (x1, y1) = nodes[start][0], nodes[end][0]
    ax.annotate(
        "", (x1, y1), (x0, y0),
        arrowprops=dict(arrowstyle="-|>", shrinkA=11, shrinkB=11, lw=1.4,
                        mutation_scale=12, **edge_style[kind]),
    )
    if label:
        ax.annotate(label, ((x0 + x1) / 2, (y0 + y1) / 2), xytext=(-7, 5),
                    textcoords="offset points", color="C2", fontsize=9)
for name, ((x, y), kind) in nodes.items():
    ax.scatter(x, y, s=260, color=node_style[kind][0], zorder=3)
for kind, style in edge_style.items():
    ax.plot([], [], label=kind, lw=1.4, **style)
for kind, (color, label) in node_style.items():
    ax.scatter([], [], s=60, color=color, label=label)
ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0))
ax.margins(0.08);
```

This route leads over the waypoint to the exit. A
{class}`~jupedsim.FixedTransition` always leads to the same target:

```{code-cell} python
route = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint),
        jps.FixedTransition(waypoint, exit_),
    ]
)
for position in start_positions:
    simulation.add_agent(region.at(*position), route=route)
```

Every agent walks to the waypoint above the obstacle first, then to the exit:

```{code-cell} python
:tags: [hide-input]

paths, exits = run(simulation, 40)
plot_paths(simulation, paths, exits);
```

## Transitions

Besides the fixed transition, two transitions split the agents between
several targets.

### Round-robin transition

A {class}`~jupedsim.RoundRobinTransition` sends the agents in turn to its
targets, in proportion to their weights, as evenly as the weights allow. With
weights 3, 2 and 1, out of every six agents three go to the first target, two
to the second and one to the third, in the order first, second, first, third,
second, first; then the cycle repeats. Only the ratio counts: 60, 40 and 20
split the same way.

```{code-cell} python
simulation, region = new_simulation()
first = simulation.add_target(
    jps.Exit([(shapely.box(14, 9.5, 16, 10), region)]), name="first"
)
second = simulation.add_target(
    jps.Exit([(shapely.box(19.5, 4, 20, 6), region)]), name="second"
)
third = simulation.add_target(
    jps.Exit([(shapely.box(14, 0, 16, 0.5), region)]), name="third"
)
route = simulation.add_route(
    [
        jps.RoundRobinTransition(
            jps.AGENT_LOCATION, {first: 3, second: 2, third: 1}
        )
    ]
)
for position in start_positions:
    simulation.add_agent(region.at(*position), route=route)
```

```{code-cell} python
:tags: [hide-input]

paths, exits = run(simulation, 40)
counts = collections.Counter(exits.values())
print("Agents per exit:", {name: counts[name] for name in sorted(counts)})
plot_paths(simulation, paths, exits);
```

Recipe: {ref}`Split agents between exits in a fixed ratio`.

### Least-targeted transition

A {class}`~jupedsim.LeastTargetedTransition` sends an agent to the target
that the fewest agents head for at that moment; on a tie, to the one listed
first. It reacts to the load the simulation is in. Here ten agents are sent
to the first exit, and the other twenty choose with a least-targeted
transition:

```{code-cell} python
simulation, region = new_simulation()
first = simulation.add_target(
    jps.Exit([(shapely.box(14, 9.5, 16, 10), region)]), name="first"
)
second = simulation.add_target(
    jps.Exit([(shapely.box(19.5, 4, 20, 6), region)]), name="second"
)
third = simulation.add_target(
    jps.Exit([(shapely.box(14, 0, 16, 0.5), region)]), name="third"
)
to_first = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, first)])
least_targeted = simulation.add_route(
    [jps.LeastTargetedTransition(jps.AGENT_LOCATION, [first, second, third])]
)
for position in start_positions[:10]:
    simulation.add_agent(region.at(*position), route=to_first)
for position in start_positions[10:]:
    simulation.add_agent(region.at(*position), route=least_targeted)
```

The twenty agents avoid the first exit, which ten agents already head for,
and split between the other two:

```{code-cell} python
:tags: [hide-input]

paths, exits = run(simulation, 40)
counts = collections.Counter(exits.values())
print("Agents per exit:", {name: counts[name] for name in sorted(counts)})
plot_paths(simulation, paths, exits);
```

Recipe: {ref}`Send each agent to the exit fewest agents head for`.

## Rerouting during a run

{meth}`Agent.reroute() <jupedsim.Agent.reroute>` changes where an agent goes
while the simulation runs; the change takes effect in the next iteration. It
puts the agent on another route, lets it jump to another target of its route,
or steers it directly to a location.

Recipes: {ref}`Change an agent's route during the run`,
{ref}`Start an agent in the middle of a route`.

### Direct steering

A steered agent has no route. It walks the shortest path to a location and
stays there; {meth}`~jupedsim.Simulation.reached_targets` reports its arrival
once. A steered agent never leaves on its own: remove it with
{meth}`~jupedsim.Simulation.mark_agent_for_removal` or put it on a route
with an exit. Direct steering suits behaviour that your own code decides, for
example a leader that others follow.

Here one agent is steered to a location behind the obstacle; the cross marks
it:

```{code-cell} python
simulation, region = new_simulation()
agent = simulation.add_agent(region.at(2, 5), steer_to=region.at(15, 5))
plot_simulation(simulation);
```

The agent walks around the obstacle and stops at the location. Then
`reroute()` puts it on a route to the exit, where it leaves:

```{code-cell} python
exit_ = simulation.add_target(
    jps.Exit([(shapely.box(19.5, 4, 20, 6), region)]), name="exit"
)
to_exit = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])

paths, _ = run(simulation, 20)
agent.reroute(route=to_exit)
more_paths, exits = run(simulation, 10)
paths[agent.id] += more_paths[agent.id]
plot_paths(simulation, paths, exits);
```

Recipe: {ref}`Steer an agent to a location without a route`. The example
{doc}`/notebooks/direct_steering` steers a leader and its followers.

## Way finding

### Floor fields

Agents on a route follow a **floor field**. For every target, *JuPedSim*
computes the travel time to it from every point of the walkable area, around
obstacles, through the openings between regions and across stairs. An agent
walks towards decreasing travel time. This is the floor field of the exit:

```{code-cell} python
:tags: [hide-input]

grid = simulation.travel_times(exit_)[region]
fig, ax = plt.subplots()
ax.set_aspect("equal")
image = ax.imshow(
    np.ma.masked_invalid(grid.values), origin="lower", extent=grid.extent
)
fig.colorbar(image, label="travel time to the exit / s", shrink=0.6);
```

The floor field is computed on a grid, so a narrow passage can be closed on
the grid although it is open in the geometry; see
{doc}`/understanding/floor_field_pitfalls`. Speed fields lower the speed in
parts of the grid, which makes agents take another path; see
{ref}`Make agents walk around a slow area` and
{ref}`Use a speed field for one target only`. {ref}`Plot travel times` reads
the floor fields of a simulation.

### Shortest path

A steered agent walks the shortest path instead. *JuPedSim* triangulates the
walkable area and finds the path through the triangulation, keeping a
distance from the walls.
{class}`~jupedsim.SurfaceMeshShortestPathRoutingEngine` computes such paths
without a simulation:

```{code-cell} python
engine = jps.SurfaceMeshShortestPathRoutingEngine(simulation.geometry)
path = np.array(engine.get_shortest_path((2, 2, 0), (18, 8, 0)))
```

```{code-cell} python
:tags: [hide-input]

ax = plot_simulation(simulation)
ax.plot(path[:, 0], path[:, 1], color="C3");
```

Recipe: {ref}`Find the shortest path between two points`.
