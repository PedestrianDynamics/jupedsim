# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: the time step, how often trajectories are written, and a time limit.

``dt`` is the length of one iteration in seconds; leave it at its default
unless you have a reason. ``every_nth_frame`` writes only every n-th
iteration, which keeps trajectory files small. The loop stops after a fixed
simulated time instead of waiting for all agents to leave.

Run: python examples/basics_time_and_output.py
"""

import pathlib

import jupedsim as jps
import shapely

MAX_TIME = 5.0  # seconds of simulated time

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 20, 5), height=0.0)

simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    dt=0.01,  # the default
    trajectory_writer=jps.Hdf5TrajectoryWriter(
        output_file=pathlib.Path("basics_time_and_output.h5"),
        every_nth_frame=10,  # write 10 frames per simulated second
    ),
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(19, 0, 20, 5), room)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
for y in (1, 2, 3, 4):
    simulation.add_agent(room.at(1, y), route=route)

with simulation:
    while simulation.elapsed_time() < MAX_TIME:
        simulation.iterate()
    print(
        f"Stopped at t = {simulation.elapsed_time():.2f} s after "
        f"{simulation.iteration_count()} iterations of "
        f"{simulation.delta_time()} s; {simulation.agent_count()} agents left"
    )
