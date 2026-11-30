# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: the errors JuPedSim raises and how to catch them.

Invalid input raises ``jps.SimulationError`` with a message that says what
is wrong: an agent too close to a wall, a location outside its region, a
parameter out of range. The ``distribute_*`` functions raise their own
errors, e.g. ``jps.AgentNumberError`` when not all agents fit.

Run: python examples/basics_errors.py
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

try:
    simulation.add_agent(room.at(0.05, 5), route=route)
except jps.SimulationError as error:
    print(f"Too close to a wall: {error}")

try:
    simulation.add_agent(room.at(15, 5), route=route)
except jps.SimulationError as error:
    print(f"Outside the region: {error}")

try:
    simulation.add_agent(
        room.at(5, 5),
        route=route,
        state=jps.CollisionFreeSpeedModelState(radius=-1),
    )
except jps.SimulationError as error:
    print(f"Invalid parameter: {error}")

try:
    jps.distribute_by_number(
        polygon=shapely.box(0, 0, 1, 1),
        number_of_agents=100,
        distance_to_agents=0.4,
        distance_to_polygon=0.2,
        seed=1,
    )
except jps.AgentNumberError as error:
    print(f"Not enough space: {error}")

# A failed add_agent leaves the simulation unchanged.
print(f"{simulation.agent_count()} agents in the simulation")
simulation.close()
