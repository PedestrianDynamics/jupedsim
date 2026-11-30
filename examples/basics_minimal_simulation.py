# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: the smallest complete simulation.

A room, an exit, a route to the exit and some agents. The simulation runs
until every agent has left and writes the trajectories to an HDF5 file.

Run: python examples/basics_minimal_simulation.py
"""

import pathlib

import jupedsim as jps
import shapely

# 1. The walkable area: one flat region, a 10 m x 10 m room.
geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 10, 10), height=0.0)

# 2. The simulation: a model, the geometry and where to write trajectories.
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.Hdf5TrajectoryWriter(
        output_file=pathlib.Path("basics_minimal_simulation.h5")
    ),
)

# 3. Where agents go: an exit and a route that leads there.
exit_ = simulation.add_target(jps.Exit([(shapely.box(9, 4, 10, 6), room)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])

# 4. The agents: positions in the left part of the room.
positions = jps.distribute_by_number(
    polygon=shapely.box(0, 0, 4, 10),
    number_of_agents=20,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    simulation.add_agent(room.at(*position), route=route)

# 5. Run until everyone has left. `with` closes the trajectory file.
with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 5000:
        simulation.iterate()
    print(
        f"t = {simulation.elapsed_time():.1f} s: "
        f"{simulation.agent_count()} agents still inside"
    )
