# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: the motivation collision-free speed model and its parameters.

A variant of the collision-free speed model with anisotropic neighbor
interaction (Üsten et al., 2026). It has no model-wide parameters; the
parameters of every agent go to ``MotivationCollisionFreeSpeedModelState``,
so agents can differ. For all parameters with units and defaults see
``help(jps.MotivationCollisionFreeSpeedModelState)`` or the API reference.

Run: python examples/models_motivation_collision_free_speed.py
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

simulation = jps.Simulation(
    model=jps.MotivationCollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path(
            "models_motivation_collision_free_speed.sqlite"
        )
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
        state=jps.MotivationCollisionFreeSpeedModelState(
            desired_speed=1.2,  # m/s
            radius=0.2,  # m
            time_gap=1.0,  # s
            strength_neighbor_repulsion=8.0,  # max. turning angle, rad
            range_neighbor_repulsion=0.1,  # m, base perception range
        ),
    )

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 10000:
        simulation.iterate()
    print(
        f"t = {simulation.elapsed_time():.1f} s: "
        f"{simulation.agent_count()} agents still inside"
    )
