---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Strategies for route branching

JuPedSim offers two ways to choose the next target for agents leaving the
same source.

- A round-robin transition distributes choices in a fixed
  proportion.
- A least-targeted transition chooses based on how many agents are currently
  heading to each target.

```{note}
The following examples use a waypoint as the source of each branching
transition. You can also use {data}`~jupedsim.AGENT_LOCATION` as the source
to choose the first target when an agent enters a route.
```

## Round-robin transition

Use {class}`~jupedsim.RoundRobinTransition` to distribute agents using
smooth weighted round-robin. The ratio of the weights determines how
often each target is chosen. For example, weights of 60 and 40 produce
the same sequence as weights of 3 and 2.

```{note}
Each route keeps a separate round-robin sequence for each source.
If two routes use the same source and candidate targets, each route
advances its own sequence.
```

In this example, six agents start near the bottom of a room with two
exits and head to the same waypoint. The transition assigns each agent
an exit in the order the agents reach the waypoint. With weights of 2
for the east exit and 1 for the west exit, it chooses east, west, east,
and then repeats. Four agents continue to the east exit and two to the
west exit.

```{code-cell} python
:tags: [hide-input]

import jupedsim as jps
import shapely

builder = jps.GeometryBuilder()
room = builder.add_region(polygon=shapely.box(0, 0, 20, 10), height=0.0)
geometry = builder.build()


def new_simulation():
    simulation = jps.Simulation(model=jps.CollisionFreeSpeedModel(), geometry=geometry)
    east_exit = simulation.add_target(
        jps.Exit([(shapely.box(19, 6.5, 20, 8.5), room)]), name="east exit"
    )
    west_exit = simulation.add_target(
        jps.Exit([(shapely.box(0, 6.5, 1, 8.5), room)]), name="west exit"
    )
    waypoint = simulation.add_target(
        jps.Waypoint([(shapely.box(7, 4, 13, 5.5), room)]), name="waypoint"
    )
    return simulation, east_exit, west_exit, waypoint


positions = jps.distribute_by_number(
    polygon=shapely.box(7, 0, 13, 3.8),
    number_of_agents=6,
    distance_to_agents=0.75,
    distance_to_polygon=0.4,
    seed=10,
)
```

```{code-cell} python
simulation, east_exit, west_exit, waypoint = new_simulation()
route = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint),
        jps.RoundRobinTransition(waypoint, {east_exit: 2, west_exit: 1}),
    ]
)
for position in positions:
    simulation.add_agent(room.at(*position), route=route)
```

We run the simulation and save each agent’s trajectory, target arrivals, and
removals for plotting and terminal output. The loop samples positions every
ten iterations and collects the records from each batch before the next call
to `iterate()`.

```{code-cell} python
def run_and_record(simulation, *, max_iterations, sample_every=10):
    paths = {agent.id: [agent.location.xy] for agent in simulation.agents()}
    arrivals = list(simulation.reached_targets())
    removals = []

    for step in range(0, max_iterations, sample_every):
        if simulation.agent_count() == 0:
            break
        simulation.iterate(count=min(sample_every, max_iterations - step))
        removals.extend(simulation.removed_agents())
        for record in simulation.reached_targets():
            arrivals.append(record)
            paths[record.agent_id].append(record.location.xy)
        ids, positions, _ = simulation.agent_locations()
        for agent_id, (x, y, _) in zip(ids, positions, strict=True):
            paths[int(agent_id)].append((x, y))

    return paths, arrivals, removals
```

```{code-cell} python
:tags: [hide-input]

from io import BytesIO

import shapely.plotting
from IPython.display import Image, display
from matplotlib.figure import Figure
from matplotlib.patches import Circle

from jupedsim.internal.notebook_utils import plot_geometry


def plot_route_setup(simulation, exit_colors):
    ax = plot_geometry(simulation.geometry, ax=Figure().subplots())
    for target in simulation.targets():
        color = exit_colors.get(target.name, "C0")
        for area, _ in target.description.areas:
            polygon = shapely.Polygon(area)
            shapely.plotting.plot_polygon(
                polygon, ax=ax, add_points=False, color=color, alpha=0.35
            )
            point = polygon.representative_point()
            ax.annotate(target.name, (point.x, point.y), ha="center", va="center")
    return ax


def plot_exit_paths(
    ax, paths, agent_exits, exit_colors, *, legend_location="upper center", legend_columns=2
):
    radius = jps.CollisionFreeSpeedModelState().radius
    handles = {}
    for agent_id, path in paths.items():
        start = path[0]
        ax.add_patch(
            Circle(start, radius, facecolor="C0", edgecolor="0.2", zorder=4)
        )
        ax.annotate(
            str(agent_id),
            start,
            xytext=(0, -6),
            textcoords="offset points",
            ha="center",
            va="top",
            fontsize=9,
        )

        exit_name = agent_exits.get(agent_id)
        (line,) = ax.plot(
            *zip(*path), color=exit_colors.get(exit_name, "0.5"), linewidth=1.15, alpha=0.85
        )
        handles[exit_name or "Exit not reached"] = line
    ax.set(xlabel="x / m", ylabel="y / m")
    ax.legend(handles.values(), handles.keys(), loc=legend_location, ncols=legend_columns)


def display_plot(ax):
    output = BytesIO()
    ax.figure.savefig(output, format="png", bbox_inches="tight")
    display(Image(data=output.getvalue()))


exit_colors = {"east exit": "C2", "west exit": "C3"}
ax = plot_route_setup(simulation, exit_colors)
```

```{code-cell} python
with simulation:
    paths, arrivals, removals = run_and_record(simulation, max_iterations=3000)
    agent_exits = {record.agent_id: record.exit.name for record in removals}
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Six agents labeled with their internal IDs start below a common waypoint. Four teal paths continue to the east exit and two orange paths to the west exit."}, "figure": {"caption": "Round-robin assigns four agents to the east exit and two to the west exit as they reach the waypoint. The labels show the agents’ IDs at their starting positions."}}

plot_exit_paths(ax, paths, agent_exits, exit_colors)
display_plot(ax)
```

We read the saved records after the simulation to list the agents in the
order they reached the waypoint. Each agent proceeds directly to its
assigned exit, so the recorded exit shows which branch in the route it took.

```{code-cell} python
for record in arrivals:
    if record.target == waypoint and record.agent_id in agent_exits:
        print(
            f"Agent {record.agent_id} reached the waypoint at {record.time:.2f} s "
            f"and chose the {agent_exits[record.agent_id]}."
        )
```

Recipe: {ref}`Split agents between exits in a fixed ratio`.

## Least-targeted transition

A least-targeted transition distributes agents among candidate targets
based on how many agents are already heading to each one. Agents may reach
the connected targets at different times because of differences in travel
distance, other pedestrian flows, or obstacles along the way.

Pass an ordered list of candidates to {class}`~jupedsim.LeastTargetedTransition`.
Each time an agent reaches the source, the transition chooses the target
with the fewest agents currently heading toward it. If several candidates
have the lowest count, the transition chooses the first of them in the list.

```{note}
A least-targeted transition counts all agents in the simulation that
are currently heading to each candidate target. If several routes share
a candidate target, agents heading to it on any of those routes count
toward the same total.
```

In the following example, ten agents start on the left side of the room
and head to a waypoint southwest of the north exit. The east exit is farther
away, near the lower-right corner. Agents sent north can leave sooner.
When they leave, the number of agents heading north drops, which can make
the north exit the least-targeted choice again for later arrivals at the
waypoint.

```{code-cell} python
:tags: [hide-input]

builder = jps.GeometryBuilder()
least_targeted_room = builder.add_region(
    polygon=shapely.box(0, 0, 20, 10), height=0.0
)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=builder.build()
)
east_exit = simulation.add_target(
    jps.Exit([(shapely.box(19, 1, 20, 3), least_targeted_room)]), name="east exit"
)
north_exit = simulation.add_target(
    jps.Exit([(shapely.box(14, 9, 16.5, 10), least_targeted_room)]), name="north exit"
)
waypoint = simulation.add_target(
    jps.Waypoint([(shapely.box(12, 5, 13, 7), least_targeted_room)]),
    name="waypoint",
)

start_area = shapely.box(1.2, 4, 6.3, 9)
start_positions = jps.distribute_by_number(
    polygon=start_area,
    number_of_agents=10,
    distance_to_agents=0.9,
    distance_to_polygon=0.35,
    seed=10,
)
```

```{code-cell} python
branching_route = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint),
        jps.LeastTargetedTransition(waypoint, [east_exit, north_exit]),
    ]
)

for position in start_positions:
    simulation.add_agent(least_targeted_room.at(*position), route=branching_route)
```

```{code-cell} python
:tags: [hide-input]

exit_colors = {"east exit": "C2", "north exit": "C3"}
ax = plot_route_setup(simulation, exit_colors)
```

```{code-cell} python
with simulation:
    paths, arrivals, removals = run_and_record(simulation, max_iterations=3000)
    agent_exits = {record.agent_id: record.exit.name for record in removals}
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Ten agents labeled with their internal IDs start on the left and head to a waypoint near the north exit. Six orange trajectories continue north, while four teal trajectories continue to the lower east exit."}, "figure": {"caption": "Six agents leave through the nearer north exit and four through the farther east exit."}}

plot_exit_paths(
    ax,
    paths,
    agent_exits,
    exit_colors,
    legend_location="upper left",
    legend_columns=1,
)
display_plot(ax)
```

Inspecting the arrivals and removals shows how the number of agents heading to
the different targets changed. When the first agent leaves through the
north exit, four agents are still heading east and two are heading north.
The last three agents to reach the waypoint choose the north exit. The
counts in parentheses show how many agents were heading to each exit just
before each choice.

```{code-cell} python
targeting = {"east exit": 0, "north exit": 0}
next_removal = 0

for arrival in arrivals:
    if arrival.target != waypoint or arrival.agent_id not in agent_exits:
        continue

    # Subtract agents who have already left before counting the new assignment.
    while next_removal < len(removals) and removals[next_removal].time <= arrival.time:
        removed_agent_id = removals[next_removal].agent_id
        targeting[agent_exits[removed_agent_id]] -= 1
        next_removal += 1

    exit_name = agent_exits[arrival.agent_id]
    print(
        f"Agent {arrival.agent_id} reached the waypoint at {arrival.time:.2f} s "
        f"and chose the {exit_name} "
        f"(targeting: east {targeting['east exit']}, north {targeting['north exit']})."
    )
    targeting[exit_name] += 1
```

Recipe: {ref}`Send each agent to the exit fewest agents head for`.
