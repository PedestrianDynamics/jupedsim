# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: the functions that compute start positions for agents.

Each function returns a list of ``(x, y)`` points inside a polygon that keep
a minimum distance to each other and to the polygon's boundary. Pass a
``seed`` to get the same positions on every run. No simulation is run here;
the positions are plotted.

Run: python examples/agents_distribute.py
(needs matplotlib; writes agents_distribute.png)
"""

import jupedsim as jps
import matplotlib.pyplot as plt
import shapely

area = shapely.box(0, 0, 8, 8)
spacing = {"distance_to_agents": 0.4, "distance_to_polygon": 0.2, "seed": 1}
circles = {"center_point": (4, 4), "circle_segment_radii": [(0, 2), (3, 4)]}

positions = {
    "distribute_by_number(40)": jps.distribute_by_number(
        polygon=area, number_of_agents=40, **spacing
    ),
    "distribute_by_density(1 /m²)": jps.distribute_by_density(
        polygon=area, density=1.0, **spacing
    ),
    "distribute_by_percentage(30 %)": jps.distribute_by_percentage(
        polygon=area, percent=30, **spacing
    ),
    "distribute_until_filled": jps.distribute_until_filled(
        polygon=area, **spacing
    ),
    "distribute_in_circles_by_number": jps.distribute_in_circles_by_number(
        polygon=area, numbers_of_agents=[10, 20], **circles, **spacing
    ),
    "distribute_in_circles_by_density": jps.distribute_in_circles_by_density(
        polygon=area, densities=[1.5, 0.5], **circles, **spacing
    ),
}

fig, axes = plt.subplots(2, 3, figsize=(12, 8))
for ax, (title, points) in zip(axes.flat, positions.items()):
    ax.plot(*area.exterior.xy, color="black")
    ax.scatter(*zip(*points), s=10)
    ax.set_title(f"{title}\n{len(points)} agents", fontsize=9)
    ax.set_aspect("equal")
    ax.set_axis_off()
fig.savefig("agents_distribute.png", dpi=100, bbox_inches="tight")
print("Wrote agents_distribute.png")
