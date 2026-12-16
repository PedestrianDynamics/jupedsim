# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: a speed field that only one target uses, and the floor field grid.

``set_custom_speed_field(target, region, values)`` changes the speeds for
one target only; other targets keep the default speed field. Here the
middle of the room is slow on the way to the exit, so agents leaving walk
around it, while agents going to the meeting point in the middle walk
straight in. ``clear_custom_speed_field`` goes back to the default.

``FloorfieldOptions`` sets the grid the floor fields are computed on: its
cell size and how far from walls agents are slowed down.

Run: python custom_speed_field.py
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
    floorfield_options=jps.FloorfieldOptions(
        cell_size=0.1,  # m
        wall_influence_radius=0.3,  # m
    ),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("custom_speed_field.sqlite")
    ),
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(19, 4, 20, 6), room)]))
meeting_point = simulation.add_target(
    jps.Waypoint([(jps.circle_to_polygon(center=(10, 5), radius=1), room)])
)
to_exit = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
to_meeting_point = simulation.add_route(
    [jps.FixedTransition(jps.AGENT_LOCATION, meeting_point)]
)

# Slow down the middle of the room, for the exit only.
# [recipe-start]
grid = simulation.default_speed_fields()[room]
x, y = grid.cell_centers
in_slow_area = (8 < x) & (x < 12) & (2 < y) & (y < 8)
simulation.set_custom_speed_field(
    exit_, room, np.where(in_slow_area, 0.1, 1.0) * grid.values
)
# [recipe-end]
print(f"Floor field cell size: {grid.cell_size} m")
print(
    f"exit has its own speeds: {simulation.has_custom_speed_field(exit_, room)}"
)

leaving = simulation.add_agent(room.at(2, 5), route=to_exit)
meeting = simulation.add_agent(room.at(2, 4), route=to_meeting_point)

largest_offset = {leaving.id: 0.0, meeting.id: 0.0}
with simulation:
    # The meeting agent stays at its waypoint; run until the other has left.
    while simulation.agent_count() > 1 and simulation.iteration_count() < 5000:
        simulation.iterate()
        for agent in simulation.agents():
            offset = abs(agent.location.y - 5)
            largest_offset[agent.id] = max(largest_offset[agent.id], offset)
    print(f"leaving agent: up to {largest_offset[leaving.id]:.1f} m off y = 5")
    print(f"meeting agent: up to {largest_offset[meeting.id]:.1f} m off y = 5")

    simulation.clear_custom_speed_field(exit_, room)
    print(
        f"exit has its own speeds: {simulation.has_custom_speed_field(exit_, room)}"
    )
