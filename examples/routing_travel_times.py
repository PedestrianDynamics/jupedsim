# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: the travel times agents are routed with, live and from a file.

Every target has a floor field: for each cell of a grid, the time it takes
to walk to the target. Agents walk down this field. ``travel_times(target)``
returns the grid of every region and ``travel_time(target, location)`` one
value. Travel times are computed at the speeds of the speed field (up to
1 m/s), not at the agents' desired speeds.
``Hdf5TrajectoryWriter(write_travel_times=True)`` stores the fields
in the trajectory file, where ``Hdf5TrajectoryLoader`` reads them back.

Run: python examples/routing_travel_times.py
(needs matplotlib; writes routing_travel_times.h5 and .png)
"""

import pathlib

import jupedsim as jps
import matplotlib.pyplot as plt
import numpy as np
import shapely

output_file = pathlib.Path("routing_travel_times.h5")

walkable_area = shapely.box(0, 0, 20, 10).difference(shapely.box(8, 0, 10, 7))
geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=walkable_area, height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.Hdf5TrajectoryWriter(
        output_file=output_file, write_travel_times=True
    ),
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(19, 0, 20, 2), room)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
simulation.add_agent(room.at(2, 2), route=route)

print(f"From (2, 2): {simulation.travel_time(exit_, room.at(2, 2)):.1f} s")
grid = simulation.travel_times(exit_)[room]
room_id = room.id

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 5000:
        simulation.iterate()
    print(f"The agent took {simulation.elapsed_time():.1f} s")

with jps.Hdf5TrajectoryLoader(output_file) as loader:
    target_ids = loader.load_travel_time_target_ids()
    from_file = loader.load_travel_times(target_ids[0])[room_id]
same = np.allclose(from_file.values, grid.values, rtol=1e-6, equal_nan=True)
print(f"File holds travel times for targets {target_ids}")
print(f"Same as the live grid: {same}")

fig, ax = plt.subplots(figsize=(8, 4))
image = ax.imshow(
    np.ma.masked_invalid(grid.values), origin="lower", extent=grid.extent
)
ax.plot(*walkable_area.exterior.xy, color="black")
fig.colorbar(image, label="travel time to the exit / s")
fig.savefig("routing_travel_times.png", dpi=100, bbox_inches="tight")
print("Wrote routing_travel_times.png")
