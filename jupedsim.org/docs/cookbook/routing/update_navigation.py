# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to change an agent's route while the simulation runs.

All agents start on the route to the east exit. At t = 3 s the east exit is
declared blocked and ``agent.update_navigation()`` puts every agent on the
route to the west exit. ``update_navigation`` can also jump to another target
of the current route (``first_target=``) or steer the agent to a location
(``steer_to=``).

Run: python update_navigation.py
"""

import pathlib

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 20, 10), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.Hdf5TrajectoryWriter(
        output_file=pathlib.Path("update_navigation.h5")
    ),
)
east = simulation.add_target(
    jps.Exit([(shapely.box(19, 4, 20, 6), room)]), name="east"
)
west = simulation.add_target(
    jps.Exit([(shapely.box(0, 4, 1, 6), room)]), name="west"
)
to_east = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, east)])
to_west = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, west)])
for y in (3, 5, 7):
    simulation.add_agent(room.at(8, y), route=to_east)

with simulation:
    # [recipe-start]
    simulation.iterate(300)  # 3 s towards the east exit
    for agent in simulation.agents():
        agent.update_navigation(route=to_west)
    # [recipe-end]
    print(f"t = {simulation.elapsed_time():.1f} s: east blocked, go west")

    while simulation.agent_count() > 0 and simulation.iteration_count() < 5000:
        simulation.iterate()
        for record in simulation.removed_agents():
            print(
                f"t = {record.time:4.1f} s: agent left through {record.exit.name}"
            )
