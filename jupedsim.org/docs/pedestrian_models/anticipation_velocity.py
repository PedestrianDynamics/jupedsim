# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: the anticipation velocity model and its parameters.

Model-wide parameters go to ``AnticipationVelocityModel``; the parameters of
every agent go to ``AnticipationVelocityModelState``, so agents can differ.
For all parameters with units and defaults see
``help(jps.AnticipationVelocityModelState)`` or the API reference.

Run: python anticipation_velocity.py
"""

import pathlib

import jupedsim as jps
import shapely

# A room with a 2 m wide door that leads into a short corridor.
walkable_area = shapely.union(
    shapely.box(0, 0, 10, 10), shapely.box(10, 4, 14, 6)
)
geo_builder = jps.GeometryBuilder()
region = geo_builder.add_region(polygon=walkable_area, height=0.0)

# [recipe-start]
simulation = jps.Simulation(
    model=jps.AnticipationVelocityModel(
        pushout_strength=0.3,
        rng_seed=42,  # agents draw random numbers from this seed
    ),
    geometry=geo_builder.build(),
    trajectory_writer=jps.Hdf5TrajectoryWriter(
        output_file=pathlib.Path("anticipation_velocity.h5")
    ),
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(13, 4, 14, 6), region)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])

positions = jps.distribute_by_number(
    polygon=shapely.box(0, 0, 6, 10),
    number_of_agents=20,
    distance_to_agents=0.5,
    distance_to_polygon=0.3,
    seed=1,
)
for position in positions:
    simulation.add_agent(
        region.at(*position),
        route=route,
        state=jps.AnticipationVelocityModelState(
            desired_speed=1.2,  # m/s
            radius=0.2,  # m
            anticipation_time=1.0,  # s, how far ahead agents look
            reaction_time=0.3,  # s
            time_gap=1.06,  # s
        ),
    )
# [recipe-end]

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 10000:
        simulation.iterate()
    print(
        f"t = {simulation.elapsed_time():.1f} s: "
        f"{simulation.agent_count()} agents still inside"
    )
