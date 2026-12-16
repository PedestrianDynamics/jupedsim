# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: the collision-free speed model of Tordeux et al. (2016).

This is the model kept as published, so results stay reproducible against
the paper; for new simulations use ``CollisionFreeSpeedModel``. Its
repulsion parameters are model-wide and go to
``CollisionFreeSpeedModelTordeux2016``; the parameters of every agent go to
``CollisionFreeSpeedModelTordeux2016State``. For all parameters with units
and defaults see ``help(jps.CollisionFreeSpeedModelTordeux2016State)`` or
the API reference.

Run: python examples/models_collision_free_speed_tordeux2016.py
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
    model=jps.CollisionFreeSpeedModelTordeux2016(
        strength_neighbor_repulsion=8.0,
        range_neighbor_repulsion=0.1,  # m
        strength_geometry_repulsion=5.0,
        range_geometry_repulsion=0.02,  # m
    ),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path(
            "models_collision_free_speed_tordeux2016.sqlite"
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
        state=jps.CollisionFreeSpeedModelTordeux2016State(
            desired_speed=1.2,  # m/s
            radius=0.2,  # m
            time_gap=1.0,  # s, how closely agents follow each other
        ),
    )

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 10000:
        simulation.iterate()
    print(
        f"t = {simulation.elapsed_time():.1f} s: "
        f"{simulation.agent_count()} agents still inside"
    )
