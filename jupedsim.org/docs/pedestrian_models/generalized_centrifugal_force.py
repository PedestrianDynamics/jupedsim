# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: the generalized centrifugal force model and its parameters.

Model-wide parameters go to ``GeneralizedCentrifugalForceModel``; the
parameters of every agent go to ``GeneralizedCentrifugalForceModelState``,
so agents can differ. Agents are ellipses, not circles. For all parameters
with units and defaults see
``help(jps.GeneralizedCentrifugalForceModelState)`` or the API reference.

Run: python generalized_centrifugal_force.py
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
    model=jps.GeneralizedCentrifugalForceModel(
        strength_neighbor_repulsion=0.3,
        strength_wall_repulsion=0.2,
        max_neighbor_interaction_distance=2,  # m
        max_geometry_interaction_distance=2,  # m
    ),
    geometry=geo_builder.build(),
    trajectory_writer=jps.Hdf5TrajectoryWriter(
        output_file=pathlib.Path("generalized_centrifugal_force.h5")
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
        state=jps.GeneralizedCentrifugalForceModelState(
            desired_speed=1.2,  # m/s
            tau=0.5,  # s, time to reach the desired speed
            a_v=1.0,  # how much the body stretches with speed
            a_min=0.2,  # m, semi-axis in walking direction at rest
            b_min=0.2,  # m, shoulder semi-axis when walking fast
            b_max=0.4,  # m, shoulder semi-axis at rest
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
