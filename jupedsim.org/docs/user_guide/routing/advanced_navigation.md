---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Advanced navigation control

JuPedSim uses estimated travel times to guide agents toward their targets.
For each target, a floor field stores the estimated travel time from each
location. The estimates depend on the walkable geometry and on the speeds
specified in the speed field.

See {ref}`changing-wayfinding` for an example of updating a region’s default
speed field during a simulation. This page shows how to

- Inspect the travel-time field to understand how the current setup guides agents.
- Adjust the speed field for a specific target to influence wayfinding.
- Update the speed field in response to congestion.

## Inspecting travel times

During the simulation you can use {meth}`~jupedsim.Simulation.travel_time` to get the estimated travel
time in seconds from a location to a target in a region. For the full grid for each region use
{meth}`~jupedsim.Simulation.travel_times`. Both use the speeds from the target’s speed field. The estimate
describes the cost used for wayfinding, while the actual travel time also
depends on the agent’s movement model and interactions.

In this example, a wall forces agents to go around its upper end to
reach the east exit. Set {class}`~jupedsim.FloorfieldOptions` when creating
the simulation. `cell_size` sets the grid resolution in metres. Smaller
cells capture more detail and increase the number of cells to solve.
`wall_influence_radius` sets how far from a wall the initial speed field
reduces the assumed walking speed.

```{code-cell} python
:tags: [hide-input]

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import jupedsim as jps
import numpy as np
import shapely
from IPython.display import Image, display
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from jupedsim.internal.notebook_utils import plot_simulation

wall = shapely.box(8, 0, 10, 7)
walkable_area = shapely.box(0, 0, 20, 10).difference(wall)
builder = jps.GeometryBuilder()
room = builder.add_region(polygon=walkable_area, height=0.0)
geometry = builder.build()
exit_area = shapely.box(19, 0, 20, 2)


def display_plot(ax):
    ax.set(xlabel="x / m", ylabel="y / m")
    output = BytesIO()
    ax.figure.savefig(output, format="png", dpi="figure", bbox_inches="tight")
    display(Image(data=output.getvalue()))


def record_paths(simulation, paths, *, iterations):
    for step in range(0, iterations, 10):
        simulation.iterate(count=min(10, iterations - step))
        for record in simulation.reached_targets():
            if record.agent_id in paths:
                paths[record.agent_id].append(record.location.xy)
        for agent in simulation.agents():
            if agent.id in paths:
                paths[agent.id].append(agent.location.xy)
```

```{code-cell} python
options = jps.FloorfieldOptions(cell_size=0.2, wall_influence_radius=0.3)
with jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=geometry, floorfield_options=options
) as simulation:
    east_exit = simulation.add_target(jps.Exit([(exit_area, room)]), name="east exit")
    start = room.at(2, 2)
    estimate = simulation.travel_time(east_exit, start)
    travel_grid = simulation.travel_times(east_exit)[room]

print(f"Estimated travel time from (2, 2): {estimate:.1f} s")
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "A heatmap shows travel times across a room divided by a wall attached to its lower edge. The starting point is on the left and the exit is in the lower-right corner. The upper passage connects the two sides."}, "figure": {"caption": "Estimated travel time to the east exit. It increases as the distance from the target increases."}}

ax = Figure().subplots()
image = ax.imshow(
    np.ma.masked_invalid(travel_grid.values), origin="lower", extent=travel_grid.extent
)
ax.plot(*walkable_area.exterior.xy, color="0.35")
ax.scatter(*start.xy, color="C0", edgecolor="white", zorder=3)
ax.annotate("Start", start.xy, xytext=(0, 8), textcoords="offset points", ha="center")
ax.text(19.5, 1, "exit", color="white", ha="center", va="center")
ax.figure.colorbar(image, ax=ax, label="Estimated travel time / s")
display_plot(ax)
```

### Save travel-time fields with a trajectory

Set `write_travel_times=True` on the
{class}`~jupedsim.SqliteTrajectoryWriter` to save a snapshot for each target
and record changes to its field. After closing the simulation, open the
file with {class}`~jupedsim.SqliteTrajectoryLoader` and use
{meth}`~jupedsim.SqliteTrajectoryLoader.load_travel_times` to read a snapshot
by target ID. This example uses a temporary file.

```{code-cell} python
with TemporaryDirectory() as directory:
    output_file = Path(directory) / "travel_times.sqlite"
    writer = jps.SqliteTrajectoryWriter(output_file=output_file, write_travel_times=True)
    with jps.Simulation(
        model=jps.CollisionFreeSpeedModel(), geometry=geometry,
        floorfield_options=options, trajectory_writer=writer,
    ) as simulation:
        east_exit = simulation.add_target(jps.Exit([(exit_area, room)]))
        route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, east_exit)])
        simulation.add_agent(start, route=route)
        target_id = east_exit.id
        simulation.iterate(count=100)

    with jps.SqliteTrajectoryLoader(output_file) as loader:
        saved_grid = loader.load_travel_times(target_id)[room.id]

print(f"Saved grid matches the live grid: {np.allclose(saved_grid.values, travel_grid.values, equal_nan=True)}")
```

Recipe: {ref}`Plot travel times`.

## Making an area costly for one target

You can use {meth}`~jupedsim.Simulation.set_custom_speed_field` to define a specific speed field for one target in a region. Other targets continue to use their
existing fields. Use {meth}`~jupedsim.Simulation.clear_custom_speed_field`
to make that target use the region’s default again.

Here one agent heads for the east exit and another heads for a meeting
point beyond the slow area. Only the east exit uses the reduced routing
speeds. The agent heading for the meeting point can take a direct path
through the area.

```{code-cell} python
:tags: [hide-input]

builder = jps.GeometryBuilder()
room = builder.add_region(polygon=shapely.box(0, 0, 20, 10), height=0.0)
simulation = jps.Simulation(model=jps.CollisionFreeSpeedModel(), geometry=builder.build())
east_exit = simulation.add_target(
    jps.Exit([(shapely.box(19, 4, 20, 6), room)]), name="east exit"
)
meeting_point = simulation.add_target(
    jps.Waypoint([(shapely.box(13, 4, 14, 6), room)]),
    name="meeting point",
)
to_exit = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, east_exit)])
to_meeting = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, meeting_point)])
leaving = simulation.add_agent(room.at(2, 5), route=to_exit)
meeting = simulation.add_agent(room.at(2, 4), route=to_meeting)
ax = plot_simulation(simulation, ax=Figure().subplots())
paths = {agent.id: [agent.location.xy] for agent in simulation.agents()}
```

```{code-cell} python
with simulation:
    grid = simulation.default_speed_fields()[room]
    x, y = grid.cell_centers
    in_slow_area = (8 < x) & (x < 12) & (2 < y) & (y < 8)
    speeds = np.where(in_slow_area, 0.1, 1.0) * grid.values
    simulation.set_custom_speed_field(east_exit, room, speeds)
    exit_uses_custom = simulation.has_custom_speed_field(east_exit, room)
    meeting_uses_custom = simulation.has_custom_speed_field(meeting_point, room)

    record_paths(simulation, paths, iterations=2400)

    simulation.clear_custom_speed_field(east_exit, room)
    exit_uses_default = not simulation.has_custom_speed_field(east_exit, room)
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "One trajectory detours around the shaded area on its way to the east exit. A second trajectory crosses the shaded area to reach a meeting point beyond it."}, "figure": {"caption": "The custom speed field changes the path to the east exit. The meeting point still uses the default speed field."}}

ax.add_patch(Rectangle((8, 2), 4, 6, facecolor="C3", edgecolor="C3", alpha=0.25))
ax.plot(*zip(*paths[leaving.id]), color="C3", label="Toward east exit")
ax.plot(*zip(*paths[meeting.id]), color="C2", label="Toward meeting point")
ax.legend(loc="upper left")
display_plot(ax)
```

```{code-cell} python
print(f"East exit uses custom speeds during the run: {exit_uses_custom}")
print(f"Meeting point uses custom speeds during the run: {meeting_uses_custom}")
print(f"East exit uses default speeds after clearing: {exit_uses_default}")
```

Recipe: {ref}`Use a speed field for one target only`.

## Updating a speed field based on congestion

To consider congestions in wayfinding, you can estimate it from the current
agent positions and update the speed field between batches of iterations.
An update invalidates affected floor fields, which are recomputed when
next needed. Checking less often gives agents fewer opportunities to
respond to changes in density. Setting a field only when its values
change avoids unnecessary recomputations.

In this example, 20 agents wait in the lower passage while another agent
heads for the east exit. Once per simulated second, we count the agents
inside the passage and divide by its area to estimate density. At the first
check, the density is about 1.19 agents per square metre. This exceeds the
example threshold of 1 agent per square metre, so the assumed speed in
the passage drops to 20% of its original value. Each update starts from the
original speeds so repeated checks do not compound the reduction.

```{code-cell} python
def update_passage_speeds(simulation, room, grid, passage, previous_factor):
    left, bottom, right, top = passage.bounds
    _, xyz, _ = simulation.agent_locations()
    x, y = xyz[:, :2].T
    in_passage = (left <= x) & (x <= right) & (bottom <= y) & (y <= top)
    density = np.count_nonzero(in_passage) / passage.area
    factor = 0.2 if density >= 1.0 else 1.0

    if factor != previous_factor:
        x, y = grid.cell_centers
        cells_in_passage = (left <= x) & (x <= right) & (bottom <= y) & (y <= top)
        slowed = np.maximum(0.01, factor * grid.values)
        speeds = np.where(cells_in_passage, slowed, grid.values)
        simulation.set_default_speed_field(room, speeds)

    return factor, density
```

```{code-cell} python
:tags: [hide-input]

obstacle = shapely.box(8, 2.8, 12, 6.6)
passage = shapely.box(7, 0, 13, 2.8)
builder = jps.GeometryBuilder()
room = builder.add_region(
    polygon=shapely.box(0, 0, 20, 10).difference(obstacle), height=0.0
)
geometry = builder.build()
waiting_area = shapely.box(7, 0, 13, 1.95)
waiting_positions = jps.distribute_by_number(
    polygon=waiting_area,
    number_of_agents=20,
    distance_to_agents=0.45,
    distance_to_polygon=0.2,
    seed=10,
)


def new_passage_simulation():
    simulation = jps.Simulation(model=jps.CollisionFreeSpeedModel(), geometry=geometry)
    east_exit = simulation.add_target(
        jps.Exit([(shapely.box(19, 3, 20, 5), room)]), name="east exit"
    )
    to_exit = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, east_exit)])
    for x, y in waiting_positions:
        location = room.at(x, y)
        simulation.add_agent(location, steer_to=location)
    agent = simulation.add_agent(room.at(2, 3.8), route=to_exit)
    return simulation, agent


baseline, baseline_agent = new_passage_simulation()
baseline_paths = {baseline_agent.id: [baseline_agent.location.xy]}
with baseline:
    record_paths(baseline, baseline_paths, iterations=3000)

simulation, agent = new_passage_simulation()
paths = {agent.id: [agent.location.xy]}
ax = plot_simulation(simulation, ax=Figure().subplots())
```

```{code-cell} python
updates = []
with simulation:
    grid = simulation.default_speed_fields()[room]
    factor = 1.0
    for _ in range(30):
        record_paths(simulation, paths, iterations=100)
        if simulation.agent_count() == len(waiting_positions):
            break
        new_factor, density = update_passage_speeds(simulation, room, grid, passage, factor)
        if new_factor != factor:
            updates.append((simulation.elapsed_time(), density, new_factor))
        factor = new_factor
```

```{code-cell} python
:tags: [hide-input]
:mystnb: {"image": {"alt": "In a room with a central obstacle, a dotted path uses the lower passage past a group of waiting agents. A solid path uses the upper passage after the lower passage’s speed field is updated. Both paths lead to the east exit."}, "figure": {"caption": "With the original speed field the agent takes the lower passage. With the density-based update it takes the upper passage to the same exit."}}

left, bottom, right, top = passage.bounds
ax.add_patch(Rectangle((left, bottom), right - left, top - bottom, facecolor="C3", alpha=0.25))
ax.plot(*zip(*baseline_paths[baseline_agent.id]), color="0.35", linestyle=":", label="Original field")
ax.plot(*zip(*paths[agent.id]), color="C2", label="Density-based update")
ax.legend(loc="upper left")
display_plot(ax)
```

```{code-cell} python
for time, density, factor in updates:
    print(f"At {time:.1f} s, density is {density:.2f} agents/m² and routing speeds are {factor:.0%} of the original values.")
```
