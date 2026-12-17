---
date: "2026-12-17"
author: "JuPedSim team"
description: "How to port a JuPedSim 1.x script to 2.0: geometry, routes, agents, models and output, with the old and the new code side by side."
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Migrating from JuPedSim 1.x to 2.0

Migration from version 1.x to 2.0 can be accomplished by mostly mechanical changes.
This guide goes through the required changes in the order in which they would usually
appear in a script.

```{important}
A ported script does not reproduce the numbers of 1.x. Agents find their way
differently, and the models and their defaults changed. Compare your results
again before you rely on them, see [What Changes in Your Results](#what-changes-in-your-results).
```

(migration-example)=
## Migration Example

This section shows how to convert a simple example simulation from version 1.4 to 2.0.
In this scenario twenty agents walk around a wall, through a waypoint and then head to an exit.

This is the 1.4 version:

```python
import pathlib

import jupedsim as jps
import shapely

area = shapely.box(0, 0, 20, 10).difference(shapely.box(9, 0, 10, 7))

simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModelV2(),
    geometry=area,
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("out.sqlite")
    ),
)

waypoint_id = simulation.add_waypoint_stage((9.5, 8.5), 1.0)
exit_id = simulation.add_exit_stage(shapely.box(19, 4, 20, 6))

journey = jps.JourneyDescription([waypoint_id, exit_id])
journey.set_transition_for_stage(
    waypoint_id, jps.Transition.create_fixed_transition(exit_id)
)
journey_id = simulation.add_journey(journey)

positions = jps.distribute_by_number(
    polygon=shapely.box(0, 0, 8, 10),
    number_of_agents=20,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    simulation.add_agent(
        jps.CollisionFreeSpeedModelV2AgentParameters(
            position=position,
            journey_id=journey_id,
            stage_id=waypoint_id,
            desired_speed=1.3,
        )
    )

while simulation.agent_count() > 0:
    simulation.iterate()
```

The same scenario in 2.0:

```python
import pathlib

import jupedsim as jps
import shapely

area = shapely.box(0, 0, 20, 10).difference(shapely.box(9, 0, 10, 7))

# The geometry is built from regions.
geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=area, height=0.0)

simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),  # was CollisionFreeSpeedModelV2
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("out.sqlite")
    ),
)

# Stages are now targets. A waypoint is an area, not a point with a distance.
waypoint = simulation.add_target(
    jps.Waypoint([(shapely.box(9, 7, 10, 10), room)])
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(19, 4, 20, 6), room)]))

# A route replaces the journey.
route = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint),
        jps.FixedTransition(waypoint, exit_),
    ]
)

positions = jps.distribute_by_number(
    polygon=shapely.box(0, 0, 8, 10),
    number_of_agents=20,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    simulation.add_agent(
        room.at(*position),
        route=route,
        state=jps.CollisionFreeSpeedModelState(desired_speed=1.3),
    )

# Leaving the with block closes the simulation and completes the output file.
with simulation:
    while simulation.agent_count() > 0:
        simulation.iterate()
```

Two things are different throughout the API. Methods return **handles** to
targets, routes and agents instead of numeric ids, and they expect handles. And
a position is a **location**: a point in a region, such as `room.at(2, 3)`,
because a point `(x, y)` is ambiguous in a building with several floors.

The documentation explains both concepts in detail:

- Handles: <a href="/docs/stable/user_guide/geometry/regions.html#region-handles">regions</a>,
  <a href="/docs/stable/user_guide/routing/targets_and_routes.html">targets and routes</a>,
  <a href="/docs/stable/user_guide/agents/changing_agents.html#agent-handles">agents</a>
- <a href="/docs/stable/user_guide/geometry/locations.html">Locations</a>

## Geometry

`Simulation` no longer accepts polygons, point lists or WKT. A `GeometryBuilder`
takes one region per floor:

| 1.x input | 2.0 |
|---|---|
| `shapely.Polygon` | `add_region(polygon=polygon, height=0.0)` |
| list of points, `excluded_areas=` | `add_region(boundary=points, holes=[...], height=0.0)` |
| WKT string | `add_region(polygon=shapely.from_wkt(wkt), height=0.0)` |
| `GeometryCollection`, `MultiPolygon` | join the parts first, see below |

1.x joined the parts of a collection for you. Now you do it with shapely. The
result has to be a single polygon:

```python
parts = shapely.get_parts(shapely.from_wkt(wkt))
area = shapely.union_all(parts)
```

The builder also checks more than 1.x did. The constraints are listed in the
documentation: the
<a href="/docs/stable/user_guide/geometry/regions.html#rules-for-a-region">rules for a region</a>, the
<a href="/docs/stable/user_guide/geometry/connecting_regions.html#rules-for-a-connector">rules for a connector</a>
and
<a href="/docs/stable/user_guide/geometry/connecting_regions.html#geometry-validation">geometry validation</a>.

`simulation.get_geometry()` is now the property `simulation.geometry`. Its
`boundary()`, `holes()` and `as_wkt()` are replaced by the polygon of each
region: `shapely.from_wkt(region.polygon().as_wkt())`.

:::{admonition} New in 2.0: Buildings with Several Floors
:class: tip

If you simulated floors separately or placed them side by side in one plane,
you can now connect them with stairs, see
[A Multi-Storey Building in JuPedSim 2.0](multi-storey-building.md).
:::

## Journeys Are Now Routes

| 1.x | 2.0 |
|---|---|
| `add_waypoint_stage(position, distance)` | `add_target(jps.Waypoint([(area, region)]))` |
| `add_exit_stage(polygon)` | `add_target(jps.Exit([(area, region)]))` |
| `JourneyDescription`, `add_journey` | `add_route([transitions])` |
| `create_fixed_transition(b)` | `FixedTransition(a, b)` |
| `create_round_robin_transition(` `[(b, 2), (c, 1)])` | `RoundRobinTransition(a, {b: 2, c: 1})` |
| `create_least_targeted_transition(` `[b, c])` | `LeastTargetedTransition(a, [b, c])` |
| `stage_id=` of the agent parameters | transition from `AGENT_LOCATION`, or `first_target=` |
| `switch_agent_journey(agent_id, journey_id, stage_id)` | `agent.reroute(route=route, first_target=target)` |
| `add_direct_steering_stage()`, `agent.target = (x, y)` | `agent.reroute(steer_to=location)` |
| `add_queue_stage`, `add_waiting_set_stage` | removed, see [Queues and Waiting Sets](#queues-and-waiting-sets) |
| `get_stage(stage_id).count_targeting()` | count agents by `current_target` |

A transition now names its source. The one that leaves `jps.AGENT_LOCATION`
chooses the first target, so you can also distribute agents over several exits
at the start, without a waypoint in between:

```python
route = simulation.add_route(
    [jps.RoundRobinTransition(jps.AGENT_LOCATION, {exit_a: 2, exit_b: 1})]
)
```

Some details behave differently:

- **Waypoints are areas.** To keep the old definition, convert it with
  `jps.circle_to_polygon(center=(9.5, 8.5), radius=1.0)`. An area across the
  whole passage is usually better, since agents do not have to converge on
  one point.
- **Exits are used over their full width.** In 1.x, agents headed for the
  centre of an exit. Now they head for the part they reach soonest. If you
  split a wide exit into several small ones to work around this, use a single
  exit again.
- **One target can have several areas.** With
  `jps.Exit([(west_door, room), (east_door, room)])`, each agent takes the
  door with the shorter travel time.
- **Round robin alternates.** With weights 2 and 1, 1.x sent two agents to the
  first target and then one to the second. 2.0 uses the same ratio but mixes
  the order as evenly as possible.

To count the agents heading for a target:

```python
count = sum(agent.current_target == exit_ for agent in simulation.agents())
```

(queues-and-waiting-sets)=
### Queues and Waiting Sets

Both stage types, Queues and WaitingSets, have been removed without an equivalent replacement due to conceptual shortcomings.
This means if your script was using those stages you will need to implement this logic in user code now.

The following example shows how to replace the logic in your code:
Agents walk to a waypoint that ends their route, your code steers them to their waiting point, and
later gives them a new route. `reached_targets()` tells you who has arrived.

This replaces a queue stage. `pop` has the same meaning as in 1.x:

```python
waiting_area = simulation.add_target(
    jps.Waypoint([(shapely.box(11, 3, 12, 7), room)])
)
to_queue = simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, waiting_area)]
)
to_exit = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])

# Add the agents with route=to_queue.

slots = [room.at(x, 5) for x in (16, 15, 14, 13, 12)]  # head first
queue = []


def iterate():
    simulation.iterate()
    for record in simulation.reached_targets():
        if record.target == waiting_area:
            agent = simulation.agent(record.agent_id)
            agent.reroute(steer_to=slots[min(len(queue), len(slots) - 1)])
            queue.append(agent)


def pop(count):
    for _ in range(min(count, len(queue))):
        queue.pop(0).reroute(route=to_exit)
    for agent, slot in zip(queue, slots):
        agent.reroute(steer_to=slot)
```

For a waiting set, release everyone at once with `pop(len(queue))` instead of
setting the state to `INACTIVE`. Agents that arrive later are still queued, so
if they should walk on directly, give them `route=to_exit` on arrival.

## Agents

The `...AgentParameters` classes are gone. The position and the route are
arguments of `add_agent`, and the model parameters move to the state class of
the model, e.g. `CollisionFreeSpeedModelState`. `add_agent` returns the agent.
You can keep it and use it as long as the agent is in the simulation.

| 1.x | 2.0 |
|---|---|
| `agent.position` | `agent.location.xy`, also `.x`, `.y`, `.z`, `.region` |
| `agent.model.desired_speed` | `agent.state.desired_speed` |
| `agent.orientation` | `agent.state.orientation` |
| `agent.journey_id` | `agent.route` |
| `agent.stage_id`, `agent.target` | `agent.current_target` |
| `mark_agent_for_removal(agent_id)` | `mark_agent_for_removal(agent)` |
| `removed_agents()` returns ids | returns records with `agent_id`, `exit` and `time` |
| `agents_in_range((x, y), distance)` returns ids | `agents_in_range(region.at(x, y), distance)` returns agents |
| `agents_in_polygon(polygon)` returns ids | `agents_in_polygon(polygon, region=region)` returns agents |

If you read the positions of all agents in every step, use
`simulation.agent_locations()`. It returns numpy arrays and is much faster than
a loop over the agents.

(models-2-0)=
## Models

```{warning}
`CollisionFreeSpeedModel` exists in both versions, but it is **not the same
model**. The name now belongs to the former `CollisionFreeSpeedModelV2`.
```

| 1.x | 2.0 |
|---|---|
| `CollisionFreeSpeedModel` | `CollisionFreeSpeedModelTordeux2016` |
| `CollisionFreeSpeedModelV2` | `CollisionFreeSpeedModel` |
| `CollisionFreeSpeedModelV3` | `MotivationCollisionFreeSpeedModel` |

The other models keep their names. Further changes:

- **New defaults** for `CollisionFreeSpeedModel`. Every parameter except the
  desired speed changed, e.g. the radius from 0.2 m to 0.119 m. The reasons
  are given in
  [How the Defaults Were Calibrated](collision-free-speed-model-defaults.md).
  To run with the parameters of 1.4, set them explicitly:

  ```python
  state = jps.CollisionFreeSpeedModelState(
      radius=0.2,
      time_gap=1.0,
      strength_neighbor_repulsion=8.0,
      range_neighbor_repulsion=0.1,
      strength_geometry_repulsion=5.0,
      range_geometry_repulsion=0.02,
      neighbor_repulsion_anisotropy=0.0,
  )
  ```

- **Deprecated names were removed**: `v0` and `e0` are `desired_speed` and
  `desired_direction`, and the camelCase names of the social force model such
  as `desiredSpeed` and `bodyForce` are `desired_speed` and `body_force`.
- `strength_geometry_repulsion` of the `GeneralizedCentrifugalForceModel` is
  now `strength_wall_repulsion`.
- `AnticipationVelocityModel` uses the fixed seed 42 by default, where 1.x
  drew a random one in every process. If you average over several runs, pass a
  different `rng_seed` to each, otherwise they are all the same.
- A model object can be used for one simulation only. In a loop over several
  simulations, create it inside the loop.

## Output

`SqliteTrajectoryWriter` keeps its name and still records every fourth
iteration by default, but the layout of the file is new. The option
`commit_every_nth_write` no longer exists.

```{important}
Close the simulation at the end, best with a `with` block. The writer works in
blocks, and the last one is only written on closing.
```

`Recording` is replaced by `SqliteTrajectoryLoader`. [PedPy](https://pedpy.readthedocs.io)'s
`load_trajectory_from_jupedsim_sqlite` reads files written by 1.x only. Pass
the data of a region to [PedPy](https://pedpy.readthedocs.io) yourself:

```python
import pandas
import pedpy

with jps.SqliteTrajectoryLoader(pathlib.Path("out.sqlite")) as loader:
    result = loader.load_region_trajectory(room.id)

trajectories = pedpy.TrajectoryData(
    data=pandas.DataFrame(**result["frame"]), frame_rate=result["fps"]
)
walkable_area = pedpy.WalkableArea(result["wkt"])
```

JuPedSim 2.0 cannot read files written by 1.x, so keep a 1.x environment if you
need `Recording` for old results. [PedPy](https://pedpy.readthedocs.io) continues to read them. The
`jupedsim-visualizer` is no longer part of the package.

If you wrote your own `TrajectoryWriter`, move the cleanup into its new
`close()` method, which the simulation calls for you. `TrajectoryWriter.Exception`
is now `TrajectoryWriter.Error`.

## Errors and Other Changes

| 1.x | 2.0 |
|---|---|
| `RuntimeError` from the simulation | `SimulationError` |
| `AgentNumberError`, `NegativeValueError`, `OverlappingCirclesError` | `ValueError` |
| `IncorrectParameterError` | `TypeError` |
| `get_last_trace()` | `print(simulation.timer)` |

`SimulationError` is not a `RuntimeError`, so an `except RuntimeError` around
`add_agent` or `iterate` no longer catches anything.

The timer prints the total time of each part of the simulation. The duration
of a single iteration is no longer available.

`RoutingEngine` is now `SurfaceMeshShortestPathRoutingEngine`. Its
`get_shortest_path` replaces `compute_waypoints` and takes two locations
instead of points, for example from `region.at(x, y)`. `is_routable` has no
replacement: `region.at(x, y)` raises a `ValueError` if the point is not in
the region.

### Changing the Geometry During a Run

`switch_geometry` was removed without a direct replacement: the geometry is
fixed once the simulation is created. If your simulation relied on `switch_geometry` you will need to work with different simulation instances each with a distinct geometry.

(what-changes-in-your-results)=
## What Changes in Your Results

Expect different trajectories and travel times, even with the old
parameters:

- **Wayfinding.** Agents follow a floor field, i.e. the way with the shortest
  travel time, where 1.x used shortest paths on a triangulation. They keep
  some distance from walls and move along the shortest travel time towards the target instead of its centroid. Only
  steered agents still follow the shortest path.
- **Narrow passages.** The floor field is computed on a grid with 0.2 m cells.
  A passage narrower than about 0.4 m, or 0.6 m if it is slanted, can be
  closed for agents on a route. See
  <a href="/docs/stable/understanding/floor_field_pitfalls.html">Floor Fields: What to Watch For</a>.
- **Walls.** In all models, only walls ahead of or beside an agent act on it,
  no longer those behind.
- **Social force model.** In 1.x, the friction at walls had the wrong sign and
  accelerated agents along the wall. It now slows them down.
- **Defaults** of the `CollisionFreeSpeedModel`, see [Models](#models-2-0).

We suggest porting a script in two steps. First port the code and keep the
parameters of 1.4, so that differences to your reference results come from the
items above. Then switch to the new defaults, unless you calibrated your own
parameters. In that case, repeat the calibration with 2.0.

## Where to Go Next

- The <a href="/docs/stable/cookbook/">cookbook</a> has one complete script per
  task, the <a href="/docs/stable/user_guide/">user guide</a> explains the
  concepts.
- The [release note](../notes/2026-12-04-jupedsim-2-0.md) lists what is new.
- If a 1.x feature you rely on is missing here, ask in the
  [discussions](https://github.com/PedestrianDynamics/jupedsim/discussions).

## Fully Converted Example

This is the script from the [Migration Example](#migration-example) again, with
the 1.4 code commented out above the 2.0 code that replaces it:

```python
import pathlib

import jupedsim as jps
import shapely

area = shapely.box(0, 0, 20, 10).difference(shapely.box(9, 0, 10, 7))

# simulation = jps.Simulation(
#     model=jps.CollisionFreeSpeedModelV2(),
#     geometry=area,
#     trajectory_writer=jps.SqliteTrajectoryWriter(
#         output_file=pathlib.Path("out.sqlite")
#     ),
# )
geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=area, height=0.0)

simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("out.sqlite")
    ),
)

# waypoint_id = simulation.add_waypoint_stage((9.5, 8.5), 1.0)
waypoint = simulation.add_target(
    jps.Waypoint([(shapely.box(9, 7, 10, 10), room)])
)

# exit_id = simulation.add_exit_stage(shapely.box(19, 4, 20, 6))
exit_ = simulation.add_target(jps.Exit([(shapely.box(19, 4, 20, 6), room)]))

# journey = jps.JourneyDescription([waypoint_id, exit_id])
# journey.set_transition_for_stage(
#     waypoint_id, jps.Transition.create_fixed_transition(exit_id)
# )
# journey_id = simulation.add_journey(journey)
route = simulation.add_route(
    [
        jps.FixedTransition(jps.AGENT_LOCATION, waypoint),
        jps.FixedTransition(waypoint, exit_),
    ]
)

positions = jps.distribute_by_number(
    polygon=shapely.box(0, 0, 8, 10),
    number_of_agents=20,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    # simulation.add_agent(
    #     jps.CollisionFreeSpeedModelV2AgentParameters(
    #         position=position,
    #         journey_id=journey_id,
    #         stage_id=waypoint_id,
    #         desired_speed=1.3,
    #     )
    # )
    simulation.add_agent(
        room.at(*position),
        route=route,
        state=jps.CollisionFreeSpeedModelState(desired_speed=1.3),
    )

# while simulation.agent_count() > 0:
#     simulation.iterate()
with simulation:
    while simulation.agent_count() > 0:
        simulation.iterate()
```
