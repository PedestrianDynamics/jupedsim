# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to make agents route around a slow area with a speed field.

Agents follow a floor field: the travel time to their target, computed from
a grid of walking speeds. Lowering the speeds in an area, for example where
there is smoke, makes the way through it look longer, so agents choose to
walk around it. The speed field changes only the route, not how fast the
agents walk.

``set_default_speed_field`` applies to every target in a region;
``set_custom_speed_field`` applies to one target only.

Run: python speed_fields.py
"""

import pathlib

import jupedsim as jps
import numpy as np
import shapely

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 20, 10), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("speed_fields.sqlite")
    ),
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(19, 4, 20, 6), room)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])

# Slow down an area in the middle of the room to 10 % of the walking speed.
# It reaches further up than down, so the way around below is shorter.
# [recipe-start]
grid = simulation.default_speed_fields()[room]
x, y = grid.cell_centers
in_slow_area = (8 < x) & (x < 12) & (3 < y) & (y < 9)
simulation.set_default_speed_field(
    room, np.where(in_slow_area, 0.1, 1.0) * grid.values
)
# [recipe-end]

for y_start in (4.5, 5.0, 5.5):
    simulation.add_agent(room.at(2, y_start), route=route)

max_detour = 0.0
with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 5000:
        simulation.iterate()
        _, xyz, _ = simulation.agent_locations()
        if len(xyz):
            max_detour = max(max_detour, np.abs(xyz[:, 1] - 5).max())
    print(f"Agents walked up to {max_detour:.1f} m off the straight line")
    print(
        f"t = {simulation.elapsed_time():.1f} s: "
        f"{simulation.agent_count()} agents still inside"
    )
