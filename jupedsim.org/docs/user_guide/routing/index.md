---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Routing

Routing answers two questions for each agent. Where should it go next, and
how should it get there? The agent's **route** defines how its next target is
chosen. **Wayfinding** guides it from its current position to that target.

## Route Planning

A route is a directed network of **targets** connected by **transitions**.
A route target is a destination consisting of one or more areas. An agent
reaches it by entering any one of those areas. *JuPedSim* defines two kinds
of route target:

- A **waypoint** marks a place to visit. Its outgoing transition chooses the
  next target. If there is no outgoing transition, the route ends at the
  waypoint and the agent stays in the simulation.
- An **exit** marks a place to leave the simulation. An agent that reaches
  an exit is removed at the start of the next simulation iteration.

If you want to branch the graph at a waypoint,
*JuPedSim* offers two strategies for distributing agents among the next targets.
Round-robin uses weights to split choices in a given proportion, while
least-targeted chooses the target with the fewest agents currently heading
toward it.

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Agents A and B head to different first waypoints. The route uses fixed, round-robin and least-targeted transitions and has three separate exits."}, "figure": {"caption": "Example route graph with fixed, round-robin, and least-targeted transitions."}}

import matplotlib.pyplot as plt

waypoint_color = "C0"
exit_color = "C1"
edge_styles = {
    "Fixed": {"color": "0.45", "linestyle": "-"},
    "Round-robin": {"color": "C2", "linestyle": "-"},
    "Least-targeted": {"color": "C3", "linestyle": "--"},
}
assigned_first_target = {"color": "0.35", "linestyle": ":"}


def draw_arrow(ax, source, target, style, *, start_padding=11, end_padding=11):
    ax.annotate(
        "",
        target,
        source,
        arrowprops={
            "arrowstyle": "-|>",
            "shrinkA": start_padding,
            "shrinkB": end_padding,
            "lw": 1.4,
            "mutation_scale": 12,
            **style,
        },
    )


def draw_agent(ax, location, label):
    ax.scatter(*location, s=90, marker="x", color="0.15", linewidths=1.6)
    ax.annotate(
        label, location, xytext=(0, -11), textcoords="offset points",
        ha="center", va="top",
    )


fig, branches = plt.subplots(figsize=(8, 3.8), layout="constrained")
branches.set_aspect("equal")
branches.set_axis_off()
branches.set_xlim(0, 7.7)
branches.set_ylim(-0.45, 3.05)
agent_a = (0.50, 1.65)
agent_b = (2.90, 0.18)
first = (2.05, 1.65)
upper = (3.85, 2.45)
lower = (3.85, 1.07)
exits = [(5.95, 2.70), (5.95, 1.60), (5.95, 0.50)]

draw_agent(branches, agent_a, "Agent A")
draw_agent(branches, agent_b, "Agent B")
draw_arrow(branches, agent_a, first, assigned_first_target, start_padding=8)
draw_arrow(branches, agent_b, lower, assigned_first_target, start_padding=17)
branches.scatter(*zip(first, upper, lower), s=220, color=waypoint_color, zorder=3)
branches.scatter(*zip(*exits), s=220, color=exit_color, zorder=3)

for target, weight in [(upper, 1), (lower, 2)]:
    draw_arrow(branches, first, target, edge_styles["Round-robin"])
    midpoint = ((first[0] + target[0]) / 2, (first[1] + target[1]) / 2)
    branches.annotate(
        str(weight), midpoint, xytext=(0, 5), textcoords="offset points",
        color="C2", ha="center", va="bottom",
    )
draw_arrow(branches, upper, exits[0], edge_styles["Fixed"])
for target in exits:
    draw_arrow(branches, lower, target, edge_styles["Least-targeted"])

for label, style in edge_styles.items():
    branches.plot([], [], label=label, lw=1.4, **style)
branches.plot([], [], label="Assigned first target", lw=1.4, **assigned_first_target)
branches.scatter([], [], s=55, color=waypoint_color, label="Waypoint")
branches.scatter([], [], s=55, color=exit_color, label="Exit")
branches.legend(loc="upper left", bbox_to_anchor=(0.825, 0.98))

plt.show()
```
Several agents can share a route and enter it at different targets. In the
example above, Agents A and B start at different positions.
Agent A heads to the leftmost waypoint, where the round-robin transition
sends twice as many agents toward the lower waypoint as toward the upper
one. Agent B heads straight to the lower waypoint. The upper waypoint
has a fixed transition to one exit, and the lower waypoint's
least-targeted transition chooses among three exits.

You can define a target with one or more areas. If a target has several
areas, wayfinding guides each agent toward the area with the lowest
estimated travel time. In the following plot, reaching either light blue
area counts as reaching the same waypoint, and the same transition leads
onward. Reaching any of the three red areas counts as reaching the exit.

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "Two arrows converge on a tall blue waypoint box. The route continues through a single-area waypoint to a red rectangular box with three exit areas in a vertical line."}, "figure": {"caption": "Example route graph with multi-area waypoint and exit targets."}}

from matplotlib.colors import to_rgb
from matplotlib.patches import Polygon


def draw_target_group(ax, boundary, areas, color, target_type, label_at):
    ax.add_patch(
        Polygon(
            boundary,
            fill=False,
            edgecolor=color,
            linestyle="--",
            linewidth=1.5,
        )
    )
    area_color = tuple(0.6 * channel + 0.4 for channel in to_rgb(color))
    ax.scatter(*zip(*areas), s=220, color=area_color, zorder=3, label=f"{target_type} area")
    ax.annotate(
        f"One {target_type.lower()} target",
        label_at,
        xytext=(0, -8),
        textcoords="offset points",
        ha="center",
        va="top",
    )


fig, grouped = plt.subplots(figsize=(8, 3.8), layout="constrained")
grouped.set_aspect("equal")
grouped.set_axis_off()
grouped.set_xlim(0, 8.65)
grouped.set_ylim(-0.30, 3.30)
grouped.plot([], [], label="Fixed", lw=1.4, **edge_styles["Fixed"])
grouped.plot([], [], label="Assigned first target", lw=1.4, **assigned_first_target)
agent_a = (0.50, 2.55)
agent_b = (0.50, 0.68)
first = (1.65, 2.55)
last = (4.70, 1.65)
draw_agent(grouped, agent_a, "Agent A")
draw_agent(grouped, agent_b, "Agent B")
grouped.scatter(
    *zip(first, last), s=220, color=waypoint_color, zorder=3,
    label="Single-area waypoint",
)
draw_target_group(
    grouped,
    [(2.75, 0.40), (3.55, 0.40), (3.55, 2.85), (2.75, 2.85)],
    [(3.15, 0.80), (3.15, 2.45)],
    waypoint_color,
    "Waypoint",
    label_at=(3.15, 0.40),
)
draw_target_group(
    grouped,
    [(6.05, 0.25), (6.95, 0.25), (6.95, 3.05), (6.05, 3.05)],
    [(6.50, 0.60), (6.50, 1.65), (6.50, 2.70)],
    exit_color,
    "Exit",
    label_at=(6.50, 0.25),
)
draw_arrow(grouped, agent_a, first, assigned_first_target, start_padding=8)
draw_arrow(grouped, first, (2.75, 1.76), edge_styles["Fixed"], end_padding=0)
draw_arrow(
    grouped, agent_b, (2.75, 1.49), assigned_first_target,
    start_padding=17, end_padding=0,
)
draw_arrow(
    grouped, (3.55, 1.65), last, edge_styles["Fixed"], start_padding=0,
)
draw_arrow(grouped, last, (6.05, 1.65), edge_styles["Fixed"], end_padding=0)
grouped.legend(loc="upper left", bbox_to_anchor=(0.825, 0.98), markerscale=0.65)
plt.show()
```

Both single-area and multi-area targets can be part of a route. Agent A first
visits a single-area waypoint, while Agent B heads straight to the
two-area waypoint. From there, both agents follow the same transitions
through another single-area waypoint to the three-area exit.

## Wayfinding to the Next Target

For an agent following a route, *JuPedSim* uses a **floor field** for the
current target. Think of estimated travel time spreading outward from the
target, where it is zero. It increases as it spreads through the walkable
area, around obstacles and across connections such as stairs. The
calculation uses a **speed field**, so it takes longer to spread through
areas where the assumed walking speed is lower.

At each step, the floor field points the agent toward lower travel times.
In the room below, the pedestrian starts to the left of the obstacle.
The red line shows the path it takes to the exit. If the target has several
areas, travel times spread from all of them. The resulting field leads the
agent toward the area it can reach soonest at the assumed speeds. The
movement model uses the routing direction along with nearby walls and
agents to determine how the agent moves.

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "A red line shows a pedestrian's simulated path from the left side of the room, around the central obstacle, to the exit on the right. The background shows estimated travel times and white direction arrows."}}

import jupedsim as jps
import matplotlib.patheffects as path_effects
import matplotlib.pyplot as plt
import numpy as np
import shapely

obstacle = shapely.box(7, 2, 9, 6)
walkable_area = shapely.box(0, 0, 16, 8).difference(obstacle)
exit_area = shapely.box(15, 3, 16, 5)
builder = jps.GeometryBuilder()
room = builder.add_region(polygon=walkable_area, height=0.0)

with jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=builder.build()
) as simulation:
    exit_ = simulation.add_target(jps.Exit([(exit_area, room)]))
    route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
    start = room.at(2.5, 3.0)
    pedestrian = simulation.add_agent(start, route=route)
    field = simulation.travel_times(exit_)[room]
    x, y = simulation.default_speed_fields()[room].cell_centers
    positions = [start.xy]
    while simulation.elapsed_time() < 30:
        simulation.iterate(count=5)
        reached = simulation.reached_targets()
        if reached:
            positions.append(reached[0].location.xy)
            break
        positions.append(pedestrian.location.xy)
    else:
        raise RuntimeError("The pedestrian did not reach the exit within 30 s.")

fig, ax = plt.subplots(figsize=(7, 3.6))
image = ax.imshow(
    np.ma.masked_invalid(field.values), origin="lower", extent=field.extent
)
sample = (slice(3, None, 5), slice(3, None, 5))
dx, dy = field.directions[sample].transpose(2, 0, 1)
ax.quiver(x[sample], y[sample], dx, dy, color="white", alpha=0.85)
ax.plot(*walkable_area.exterior.xy, color="0.35", linewidth=1)
ax.plot(*obstacle.exterior.xy, color="0.35", linewidth=1)
ax.plot(*exit_area.exterior.xy, color="white", linewidth=1.5)
ax.text(14.8, 4, "exit", color="white", ha="right", va="center")
ax.plot(
    *zip(*positions),
    color="C1",
    linewidth=2,
    path_effects=[path_effects.withStroke(linewidth=4, foreground="white")],
    label="Pedestrian path",
    zorder=4,
)
ax.scatter(
    *positions[0],
    color="C1",
    edgecolors="white",
    linewidths=1.5,
    s=55,
    label="Starting position",
    zorder=5,
)
ax.set(xlabel="x (m)", ylabel="y (m)")
ax.legend(loc="upper left")
fig.colorbar(image, ax=ax, label="Estimated travel time (s)", shrink=0.8);
```

With **direct steering**, you give an agent a specific location on the
walkable surface. *JuPedSim* guides the agent along a shortest path to
that location.

A simulation can have agents following routes with floor fields and agents
using direct steering at the same time. Each agent uses one mode at a time
and can switch between iterations.

## Pages in This Section

| Page | What it covers | Read it if |
|---|---|---|
| {doc}`targets_and_routes` | Exits, waypoints, fixed transitions and starting targets | you want to send agents to one or more destinations |
| {doc}`route_branching` | Round-robin and least-targeted transitions | you want to send agents from the same waypoint to different targets |
| {doc}`change_navigation` | Route changes, direct steering and speed field updates | you need to change how agents navigate during the run |
| {doc}`advanced_navigation` | Travel-time grids, target-specific speed fields and congestion | you want to inspect floor fields or customize wayfinding for selected targets or areas |

```{toctree}
:hidden:
:maxdepth: 1

targets_and_routes
route_branching
change_navigation
advanced_navigation
```
