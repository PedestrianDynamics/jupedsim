# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to add agents during a run and remove them without an exit.

A source adds a new agent every second while there is space at the
entrance. Agents that reach the far end of the corridor are removed with
``mark_agent_for_removal``; ``removed_agents`` reports who left.

Run: python add_and_remove.py
"""

import pathlib

import jupedsim as jps
import shapely

SOURCE_POSITION = (1, 2)
END_OF_RUN = 20.0  # seconds

geo_builder = jps.GeometryBuilder()
corridor = geo_builder.add_region(polygon=shapely.box(0, 0, 20, 4), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("add_and_remove.sqlite")
    ),
)
# A waypoint at the far end: agents stop there instead of leaving.
end = simulation.add_target(
    jps.Waypoint([(shapely.box(18, 0, 20, 4), corridor)])
)
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, end)])
far_end = shapely.box(18, 0, 20, 4)


# [recipe-start]
def add_agent_at_source(simulation):
    """Add one agent per second if nobody stands at the source."""
    source = corridor.at(*SOURCE_POSITION)
    if simulation.iteration_count() % 100 != 0:
        return
    if not simulation.agents_in_range(source, 0.5):
        simulation.add_agent(source, route=route)


def remove_agents_at_far_end(simulation):
    for agent in simulation.agents_in_polygon(far_end, region=corridor):
        if not agent.leaving:
            simulation.mark_agent_for_removal(agent)


with simulation:
    while simulation.elapsed_time() < END_OF_RUN:
        add_agent_at_source(simulation)
        remove_agents_at_far_end(simulation)
        simulation.iterate()
        # [recipe-end]
        for record in simulation.removed_agents():
            print(f"t = {record.time:4.1f} s: removed agent {record.agent_id}")
    print(f"{simulation.agent_count()} agents still walking at the end")
