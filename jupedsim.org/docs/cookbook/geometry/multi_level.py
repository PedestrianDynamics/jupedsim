# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to build a geometry with two floors joined by a stair.

Every floor is a region at its own ``height``. ``connect_regions`` joins
one edge of a region to one edge of another; the connector between them is
the stair. Here a U-shaped stair goes from the ground floor up to a landing
and on to the upper floor. Agents start upstairs and leave downstairs.

Run: python multi_level.py
"""

import pathlib

import jupedsim as jps


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# [recipe-start]
# The hole the stair passes through. (8, 9) splits its west side, so each
# flight of the stair has an edge of its own to attach to.
STAIRWELL = [(8, 6), (14, 6), (14, 12), (8, 12), (8, 9)]

geo_builder = jps.GeometryBuilder()
ground = geo_builder.add_region(
    boundary=rect(0, 0, 20, 20), holes=[STAIRWELL], height=0.0
)
upper = geo_builder.add_region(
    boundary=rect(0, 0, 20, 20), holes=[STAIRWELL], height=3.0
)
landing = geo_builder.add_region(
    boundary=[(13, 6), (14, 6), (14, 12), (13, 12), (13, 9)], height=1.5
)
# Lower flight: ground floor -> landing. Upper flight: landing -> upper floor.
geo_builder.connect_regions(
    from_region=ground,
    from_edge=((8, 6), (8, 9)),
    to_region=landing,
    to_edge=((13, 6), (13, 9)),
)
geo_builder.connect_regions(
    from_region=landing,
    from_edge=((13, 9), (13, 12)),
    to_region=upper,
    to_edge=((8, 9), (8, 12)),
)
# [recipe-end]

simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("multi_level.sqlite")
    ),
)
# Targets and agents name the region they are in.
exit_ = simulation.add_target(jps.Exit([(rect(0, 0, 1, 2), ground)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
for x, y in [(17, 15), (18, 16), (17, 17)]:
    simulation.add_agent(upper.at(x, y), route=route)

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 10000:
        simulation.iterate()
        if simulation.iteration_count() % 500 == 0:
            heights = sorted(
                {round(a.location.z, 1) for a in simulation.agents()}
            )
            print(f"t = {simulation.elapsed_time():4.1f} s, heights {heights}")
    print(
        f"t = {simulation.elapsed_time():.1f} s: "
        f"{simulation.agent_count()} agents still inside"
    )
