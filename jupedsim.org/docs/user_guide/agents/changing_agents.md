---
file_format: mystnb
kernelspec:
  name: python3
  display_name: Python 3
  language: python
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Changing and Removing Agents

The examples on this page use the hall from {doc}`adding_agents`: `agentA` and
`agentB` head for the exit at the east end.

```{code-cell} python
:tags: [hide-input]

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
hall = geo_builder.add_region(polygon=shapely.box(0, 0, 12, 6), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=geo_builder.build()
)
exit_area = shapely.box(11.6, 2.5, 12, 3.5)
exit_target = simulation.add_target(jps.Exit([(exit_area, hall)]), name="exit")
route_to_exit = simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, exit_target)]
)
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
);
```

## Agent Handles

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
To inspect several agents, use {meth}`~jupedsim.Simulation.agents`, or
{meth}`~jupedsim.Simulation.agents_in_range` and
{meth}`~jupedsim.Simulation.agents_in_polygon` for the agents in an area.

Recipe: {ref}`Find Agents by Position or Name`.

## Changing the Model State

To adjust an agent's movement properties during the simulation, change a model
parameter through {attr}`~jupedsim.Agent.state` between iterations. The model
uses the new value the next time it moves the agent.

```{code-cell} python
simulation.iterate(count=100)
agent_a.state.desired_speed = 1.2
print(agent_a.state.desired_speed)
```

```{note}
*JuPedSim* checks model requirements when adding an agent. After changing its
state directly, check that the new values still meet those requirements. For
example, a larger radius may leave too little space between the agent and a
wall or neighbor.
```

## Removing Agents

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

Recipes: {ref}`Change an Agent's Parameters during the Run`,
{ref}`Add Agents during the Run and Remove Them without an Exit`.

