<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Targets and transitions

## Create and assign a route

- Add a single-area exit and a single-area waypoint with `simulation.add_target()`. Explain the `(area, region)` pair and the returned target handle.
- Create two simple routes with `simulation.add_route()`. One leads straight to the exit, and the other leads first to the waypoint.
- Add an agent to each route with `simulation.add_agent(..., route=...)`.

## Create transitions

- Explain the source and destination of `FixedTransition(source, target)`.
- Explain `AGENT_LOCATION` and the requirement for exactly one transition from it. Each waypoint can have at most one outgoing transition per route. Exits end the route.
- Mention that a round-robin or least-targeted transition can choose among several destinations. Link to {doc}`route_branching` for the worked examples.
- Reuse the same waypoint in two routes and give it a different onward transition in each route.
- Show a loop between two waypoints. Set an explicit time or iteration limit so the example stops.

## Create multi-area targets

- Group two exit areas into one exit target and show how to pass both `(area, region)` pairs when adding it.
- Show how wayfinding affects which exit area agents reach from different starting positions.
- Use both the target and the arrival location to identify the shared exit and the area reached.

## Define an agent's first target

- Give two agents the same route and assign one a different first target with `first_target=`.
- Explain how this overrides the route's entry transition for that agent and how the agent follows the route from the assigned target onward.

## Query targets and routes during a simulation

- Inspect `agent.route` and `agent.current_target`.
- Look up targets by name or ID with `simulation.target()` or list them with `simulation.targets()`.
- Use `simulation.reached_targets()` to inspect the agent ID, target, time, and location of each arrival.
- Use `simulation.removed_agents()` to confirm when and through which exit an agent left.
