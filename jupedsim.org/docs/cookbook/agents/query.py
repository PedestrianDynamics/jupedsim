# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to ask the simulation where agents are.

- ``agent_locations()``: ids, positions and regions of all agents as numpy
  arrays, the fast way to read everyone at once.
- ``agents_in_range()`` / ``agents_in_polygon()``: the agents near a point
  or inside an area.
- ``agent(name)``: one agent by the name given in ``add_agent``.

Run: python query.py
"""

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 10, 10), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=geo_builder.build()
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(9, 4, 10, 6), room)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
positions = jps.distribute_by_number(
    polygon=shapely.box(0, 0, 4, 10),
    number_of_agents=20,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    simulation.add_agent(room.at(*position), route=route)
simulation.add_agent(room.at(2, 5.2), route=route, name="anna")

with simulation:
    simulation.iterate(300)  # 3 s

    # [recipe-start]
    ids, xyz, region_ids = simulation.agent_locations()
    print(f"{len(ids)} agents, mean x = {xyz[:, 0].mean():.2f} m")

    near_exit = simulation.agents_in_range(room.at(9, 5), 3.0)
    print(f"{len(near_exit)} agents within 3 m of the exit")

    lower_half = simulation.agents_in_polygon(
        shapely.box(0, 0, 10, 5), region=room
    )
    print(f"{len(lower_half)} agents in the lower half of the room")

    anna = simulation.agent("anna")
    print(f"anna (id {anna.id}) is at {anna.location.xy}")
    # [recipe-end]
