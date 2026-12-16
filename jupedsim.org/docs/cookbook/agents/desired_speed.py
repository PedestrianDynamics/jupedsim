# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to give agents different desired speeds.

Every agent has its own model state. ``desired_speed`` (m/s) is the speed
an agent walks at when nothing is in its way. Two groups start side by side
in a corridor: the fast group arrives at the exit first.

Run: python desired_speed.py
"""

import pathlib

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
corridor = geo_builder.add_region(polygon=shapely.box(0, 0, 20, 4), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("desired_speed.sqlite")
    ),
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(19, 0, 20, 4), corridor)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])

# [recipe-start]
speed_of_agent = {}
for y, speed in [(0.5, 0.6), (1.5, 0.6), (2.5, 1.5), (3.5, 1.5)]:
    agent = simulation.add_agent(
        corridor.at(1, y),
        route=route,
        state=jps.CollisionFreeSpeedModelState(desired_speed=speed),
    )
    speed_of_agent[agent.id] = speed
# [recipe-end]

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 5000:
        simulation.iterate()
        for record in simulation.removed_agents():
            speed = speed_of_agent[record.agent_id]
            print(f"agent with {speed} m/s left at t = {record.time:.1f} s")
