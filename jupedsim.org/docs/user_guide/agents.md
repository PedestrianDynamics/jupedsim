---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Agents

An {class}`~jupedsim.Agent` represents one pedestrian in a
{class}`~jupedsim.Simulation`. Each agent starts at a location, heads toward a
target, and has its own movement parameters.
The simulation's **movement model** determines how agents walk and respond to
neighbors and walls. All agents in a simulation use the same model. Each agent
has its own **model state**, which holds settings such as its desired speed and
radius.

This page shows how to add agents, set and change their state, and remove them
from the simulation.

```{note}
The following examples use {class}`~jupedsim.CollisionFreeSpeedModel` and its
matching {class}`~jupedsim.CollisionFreeSpeedModelState`. See
{doc}`/understanding/model_parameters` for how different models and settings
affect movement. In these examples, agents head to a single exit without
intermediate targets. See {doc}`routing` for how to set up routes and explore
other routing options.
```

## Adding agents to the simulation

This example uses a 12 m × 6 m hall. `agentA` and `agentB` start at different
positions and head for the exit at the east end.

```{code-cell} python
:tags: [hide-input]

import jupedsim as jps
import shapely

builder = jps.GeometryBuilder()
hall = builder.add_region(polygon=shapely.box(0, 0, 12, 6), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=builder.build()
)
```

```{code-cell} python
exit_area = shapely.box(11.6, 2.5, 12, 3.5)
exit_target = simulation.add_target(jps.Exit([(exit_area, hall)]), name="exit")
route_to_exit = simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, exit_target)]
)
```

To add an agent, call {meth}`~jupedsim.Simulation.add_agent` with a location
in the geometry, such as `hall.at(2, 2)`. {meth}`~jupedsim.Region.at` specifies
a point on a particular walkable surface. Pass `name=` to look up the agent
by that name later. When adding an agent, you need to specify its model state.
In this example, we define different desired speeds for the agents.

```{code-cell} python
simulation.add_agent(
    hall.at(2, 2),
    route=route_to_exit,
    state=jps.CollisionFreeSpeedModelState(desired_speed=0.8),
    name="agentA",
)
simulation.add_agent(
    hall.at(2, 4),
    route=route_to_exit,
    state=jps.CollisionFreeSpeedModelState(desired_speed=1.5),
    name="agentB",
)
```

```{code-cell} python
:tags: [hide-input]

from matplotlib.patches import Circle
from shapely.plotting import plot_polygon

from jupedsim.internal.notebook_utils import plot_geometry

ax = plot_geometry(simulation.geometry)
plot_polygon(exit_area, ax=ax, add_points=False, color="C1", alpha=0.35)
ax.annotate("exit", exit_area.centroid.coords[0], ha="center", va="center")
for agent in simulation.agents():
    radius = agent.state.radius
    ax.add_patch(Circle(agent.location.xy, radius, facecolor="C0", edgecolor="0.2"))
    ax.annotate(
        f"{agent.name}: {agent.state.desired_speed:g} m/s",
        (agent.location.x, agent.location.y + radius),
        xytext=(6, 6),
        textcoords="offset points",
    )
ax.set(xlabel="x (m)", ylabel="y (m)", title="Starting positions in the hall");
```

Every agent's starting position must be inside the walkable area of its region.
With the collision-free speed model, keep that position at least one agent radius
from walls and obstacle boundaries. If the model rejects a starting position
because it is too close to a wall or another agent, `add_agent()` raises
{class}`~jupedsim.InvalidValueError`. Common messages look like this:

**Too close to a wall**

```text
InvalidValueError: Model constraint violation: Agent at (0.1, 2) too close to geometry boundaries, distance < 0.155
```

**Too close to another agent**

```text
InvalidValueError: Model constraint violation: Agent (2.25, 2) too close to agent (2, 2): distance 0.25
```

## Understanding model state

The model state holds the values the model uses for one particular agent.
The built-in models provide default states that you can change for each agent.
The table lists the per-agent values for the collision-free speed model.

| Parameter | What it controls |
|---|---|
| `desired_speed` | Unimpeded walking speed in free flow, in m/s. The agent slows down when space is limited. |
| `radius` | Radius of the agent's circular shape, in meters. |
| `time_gap` | Time constant, in seconds, that describes how fast a pedestrian closes gaps. |
| `orientation` | The direction the agent faces, represented by a unit vector. The model updates it as the agent moves. |
| `strength_neighbor_repulsion`, `range_neighbor_repulsion` | How strongly nearby agents affect walking direction and how quickly that influence fades with distance. |
| `strength_geometry_repulsion`, `range_geometry_repulsion` | How strongly walls and obstacle boundaries affect walking direction and how quickly that influence fades with distance. |
| `neighbor_repulsion_anisotropy` | How much the repulsion depends on the neighbor's direction. |

You typically specify an agent's desired speed when adding it. Change agent
size with care. Larger agents leave less free space between them at the same
starting positions, lower the maximum density you can place without overlap,
and can affect bottleneck capacity. The appropriate agent size depends on the
model. For example, the generalized centrifugal force model approximates an
agent with an ellipse. See {ref}`model-checks` for model-specific requirements.

## Inspecting, changing, and removing agents

{meth}`~jupedsim.Simulation.add_agent` returns an agent handle. Keep that
handle or retrieve it later with {meth}`~jupedsim.Simulation.agent`, using
the name or numeric ID. Non-empty names must be unique among the agents
currently in the simulation. A name becomes available again once the
corresponding agent is removed from the simulation. Use the handle to read
the agent's location or model state.

```{code-cell} python
agent_a = simulation.agent("agentA")
agent_b = simulation.agent("agentB")
print(agent_a.name, agent_a.location.xy, agent_a.state.desired_speed)
assert simulation.agent(agent_a.id) == agent_a
```

An agent handle stays usable across iterations as long as the agent is present.
A lookup for a missing ID or name raises {class}`~jupedsim.NotFoundError`.
To inspect several agents, use
{meth}`~jupedsim.Simulation.agents` or see {doc}`observe_and_react` for
bulk and spatial queries.

Recipe: {ref}`Find agents by position or name`.

To adjust an agent's movement properties during the simulation, change a model
parameter through {attr}`~jupedsim.Agent.state` between iterations. The model
uses the new value the next time it moves the agent.

```{code-cell} python
simulation.iterate(count=100)
agent_a.state.desired_speed = 1.2
print(agent_a.state.desired_speed)
```

```{note}
JuPedSim checks model requirements when adding an agent. After changing its
state directly, check that the new values still meet those requirements. For
example, a larger radius may leave too little space between the agent and a
wall or neighbor.
```

An agent that reaches an {class}`~jupedsim.Exit` leaves at the start of the
next iteration. To remove an agent yourself, pass its handle to
{meth}`~jupedsim.Simulation.mark_agent_for_removal`. The
{attr}`~jupedsim.Agent.leaving` flag is true while removal is pending.

```{code-cell} python
simulation.mark_agent_for_removal(agent_b)
print(agent_b.leaving)

simulation.iterate()
for record in simulation.removed_agents():
    print(f"Agent {record.agent_id} left at t = {record.time:.2f} s")
simulation.close()
```

{meth}`~jupedsim.Simulation.removed_agents` reports removals from the most
recent `iterate()` call. You can also add agents between iterations. Make sure
there is enough room for the new agent on the walkable surface.

Recipes: {ref}`Change an agent's parameters during the run`,
{ref}`Add agents during the run and remove them without an exit`.

## Distributing agents across areas and levels

You can use helper functions to calculate distributed start positions for a group of agents within an area.
Use {func}`~jupedsim.distribute_by_number` to calculate a fixed number of
starting positions or {func}`~jupedsim.distribute_by_density` to reach a target
density within a Shapely polygon. Both functions return a list of `(x, y)` points.
The distribution can fail with {class}`~jupedsim.AgentNumberError` if the
requested number of agents cannot be placed within the spacing constraints.

To control placement within the polygon, set `distance_to_agents` for the
minimum center-to-center distance between agents and `distance_to_polygon` for
the minimum distance from an agent's center position to the boundary of the
walkable surface, including hole boundaries.

Positions are calculated independently for each polygon.
When placing agents in nearby areas on the same level, check the spacing
between their positions and those of agents already in the simulation.

In this scenario, two floors are joined by a stair.
We distribute agents in a 24 m² area on each floor. The ground-floor polygon
is 7.5 m × 3.2 m, and the upper-floor polygon is 8 m × 3 m. The initial
densities differ, with 0.5 agents/m² downstairs and 1.0 agents/m² upstairs.

```{code-cell} python
:tags: [hide-input]

builder = jps.GeometryBuilder()
rooms = shapely.box(0, 0, 16, 8)
wall = shapely.box(7.9, 0, 8.1, 3.5).union(shapely.box(7.9, 4.5, 8.1, 8))
pillar = shapely.box(3.6, 3.6, 4.4, 4.4)
stairwell = shapely.box(9, 6.5, 14, 8)

ground = builder.add_region(
    polygon=rooms.difference(wall).difference(pillar).difference(stairwell),
    height=0.0,
    name="ground floor",
)
upper = builder.add_region(
    polygon=rooms.difference(stairwell), height=3.0, name="upper floor"
)
stair = builder.connect_regions(
    from_region=ground,
    from_edge=((9, 6.5), (9, 8)),
    to_region=upper,
    to_edge=((14, 6.5), (14, 8)),
    name="stair",
)
geometry = builder.build()
simulation = jps.Simulation(model=jps.CollisionFreeSpeedModel(), geometry=geometry)
exit_area = shapely.box(15.5, 3, 16, 5)
exit_target = simulation.add_target(jps.Exit([(exit_area, ground)]))
route_to_exit = simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, exit_target)]
)
```

```{code-cell} python
ground_area = shapely.Polygon([(0, 0), (7.5, 0), (7.5, 3.2), (0, 3.2)])
upper_area = shapely.Polygon([(8, 0), (16, 0), (16, 3), (8, 3)])
spacing = {"distance_to_agents": 0.55, "distance_to_polygon": 0.25}
ground_points = jps.distribute_by_density(
    polygon=ground_area, density=0.5, seed=10, **spacing
)
upper_points = jps.distribute_by_density(
    polygon=upper_area, density=1.0, seed=20, **spacing
)
```

Add an agent at each sampled position on the corresponding floor.

```{code-cell} python
ground_agents = [
    simulation.add_agent(ground.at(x, y), route=route_to_exit)
    for x, y in ground_points
]
upper_agents = [
    simulation.add_agent(upper.at(x, y), route=route_to_exit)
    for x, y in upper_points
]
```

The 3D overview shows the agents' starting positions colored by placement area.
The stair is shaded dark gray, and the ground-floor exit is outlined in green.

```{code-cell} python
:tags: [hide-input]

from collections import Counter

import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

vertices = np.asarray(geometry.vertices())
triangles = np.asarray(geometry.triangles())
region_ids = np.asarray(geometry.region_id_per_face())
fig, ax = plt.subplots(figsize=(8, 5), subplot_kw={"projection": "3d"})
fig.subplots_adjust(right=0.82)

for region in geometry.regions():
    faces = triangles[region_ids == region.id]
    ax.add_collection3d(
        Poly3DCollection(
            vertices[faces],
            facecolors="0.45" if region == stair else "0.85",
            alpha=0.65 if region == stair else 0.18,
            edgecolors="none",
        )
    )
    # Edges shared by two faces are internal to the region.
    edges = Counter(
        tuple(sorted(edge))
        for a, b, c in faces
        for edge in ((a, b), (b, c), (c, a))
    )
    outline = [vertices[list(edge)] for edge, count in edges.items() if count == 1]
    ax.add_collection3d(Line3DCollection(outline, colors="0.35", linewidths=0.8))

for region, agents, color in [
    (ground, ground_agents, "tab:purple"),
    (upper, upper_agents, "tab:orange"),
]:
    locations = [agent.location for agent in agents]
    xyz = np.array([(loc.x, loc.y, loc.z) for loc in locations])
    ax.scatter(*xyz.T, color=color, label=region.name.capitalize(), depthshade=False)

x, y = exit_area.exterior.xy
ax.plot(x, y, np.zeros(len(x)), color="tab:green", linewidth=2, label="Exit")
ax.set(
    xlim=(0, 16),
    ylim=(0, 8),
    zlim=(0, 3.5),
    xlabel="x (m)",
    ylabel="y (m)",
)
ax.set_box_aspect((16, 8, 4))
ax.view_init(elev=27, azim=-63)
ax.grid(False)
for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
    axis.pane.set_visible(False)
# A figure label stays visible when the notebook crops the 3D plot.
fig.text(0.84, 0.50, "z (m)", rotation=90, ha="center", va="center")
ax.legend(loc="upper left")
plt.show()
```

See {doc}`geometry/connecting_regions` and the recipe {ref}`Join two floors with a stair`
for multi-level geometry. The recipe {ref}`Place agents in an area` shows
the other placement functions.

## Assigning desired speed profiles

A typical use case is to configure agents' desired speeds using a normal
distribution. If the simulation includes other groups whose expected desired
speeds differ, assign a desired speed to each agent.

The following example assigns speed profiles to the agents added above. For
each profile, you calculate and assign desired speeds drawn from a normal
distribution.

```{code-cell} python
rng = np.random.default_rng(42)
profiles = {"Slow": (0.8, 0.1), "Weidmann": (1.34, 0.26)}
agents_by_profile = {"Slow": ground_agents, "Weidmann": upper_agents}


def assign_speed_profile(agents, profile):
    mean, std_dev = profiles[profile]
    speeds = rng.normal(loc=mean, scale=std_dev, size=len(agents))
    for agent, speed in zip(agents, speeds):
        agent.state.desired_speed = speed


assign_speed_profile(ground_agents, "Slow")
assign_speed_profile(upper_agents, "Weidmann")
```
Agents starting on the ground floor use an illustrative slower profile with a
mean of **0.8 m/s** and standard deviation of **0.1 m/s**. Agents starting
upstairs use a normal distribution with Weidmann's free-flow mean of
**1.34 m/s** and standard deviation of **0.26 m/s**.

The two top views show the starting positions used for the speed-profile run.
Dashed rectangles mark the placement areas. Blue marks the slower profile
and red marks the Weidmann profile. The histogram counts agents in 0.1 m/s
intervals.

```{code-cell} python
:tags: [hide-input]

from matplotlib.ticker import MaxNLocator
from shapely.plotting import plot_polygon

colors = {"Slow": "tab:blue", "Weidmann": "tab:red"}
fig, axes = plt.subplots(1, 2, sharex=True, sharey=True, figsize=(9, 3.5))
floors = [(ground, ground_area, 0, "Slow"), (upper, upper_area, 3, "Weidmann")]
for ax, (region, area, height, profile) in zip(axes, floors, strict=True):
    polygon = shapely.from_wkt(region.polygon().as_wkt())
    plot_polygon(polygon, ax=ax, add_points=False, facecolor="0.95", edgecolor="0.4")
    ax.plot(*area.exterior.xy, color="0.45", linestyle="--")
    if region == ground:
        ax.plot(*exit_area.exterior.xy, color="tab:green")
    xy = [agent.location.xy for agent in agents_by_profile[profile]]
    ax.scatter(*zip(*xy), color=colors[profile], label=profile)
    ax.set(aspect="equal", xlabel="x (m)", title=f"{region.name.title()} ({height} m)")
    ax.legend(loc="upper left")
axes[0].set_ylabel("y (m)")
fig.tight_layout()
plt.show()

fig, ax = plt.subplots()
speed_samples = {
    profile: [agent.state.desired_speed for agent in agents]
    for profile, agents in agents_by_profile.items()
}
bin_width = 0.1
lower_limit = min(min(speeds) for speeds in speed_samples.values())
upper_limit = max(max(speeds) for speeds in speed_samples.values())
bins = bin_width * np.arange(
    int(np.floor(lower_limit / bin_width)), int(np.ceil(upper_limit / bin_width)) + 1
)
for profile, speeds in speed_samples.items():
    ax.hist(speeds, bins=bins, color=colors[profile], alpha=0.35, label=profile)
ax.set(xlabel="Desired speed (m/s)", ylabel="Number of agents")
ax.yaxis.set_major_locator(MaxNLocator(integer=True))
ax.legend()
plt.show()
```