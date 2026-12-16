# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to change an agent's parameters while the simulation runs.

``agent.state`` gives read and write access to the model state of a running
agent. Here all agents walk slowly until t = 5 s; then, as if an alarm
went off, they speed up.

Run: python change_state.py
"""

import pathlib

import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
corridor = geo_builder.add_region(polygon=shapely.box(0, 0, 30, 4), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("change_state.sqlite")
    ),
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(29, 0, 30, 4), corridor)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
for y in (1, 2, 3):
    simulation.add_agent(
        corridor.at(1, y),
        route=route,
        state=jps.CollisionFreeSpeedModelState(desired_speed=0.5),
    )

with simulation:
    simulation.iterate(500)  # 5 s at the slow speed
    # [recipe-start]
    for agent in simulation.agents():
        agent.state.desired_speed = 1.5
    # [recipe-end]
    print(f"t = {simulation.elapsed_time():.1f} s: speed up to 1.5 m/s")

    while simulation.agent_count() > 0 and simulation.iteration_count() < 5000:
        simulation.iterate()
    print(
        f"t = {simulation.elapsed_time():.1f} s: "
        f"{simulation.agent_count()} agents still inside"
    )
