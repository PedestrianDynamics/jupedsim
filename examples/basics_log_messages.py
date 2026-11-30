# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to receive JuPedSim's log messages.

The C++ core reports debug, info, warning and error messages through
callbacks. Here they go to Python's ``logging`` module, so they appear
with the rest of your program's output and can be filtered by level.

Run: python examples/basics_log_messages.py
"""

import logging

import jupedsim as jps
import shapely

logging.basicConfig(level=logging.DEBUG, format="%(levelname)s %(message)s")
log = logging.getLogger("jupedsim")

jps.set_debug_callback(log.debug)
jps.set_info_callback(log.info)
jps.set_warning_callback(log.warning)
jps.set_error_callback(log.error)

geo_builder = jps.GeometryBuilder()
room = geo_builder.add_region(polygon=shapely.box(0, 0, 10, 10), height=0.0)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=geo_builder.build()
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(9, 4, 10, 6), room)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
simulation.add_agent(room.at(2, 5), route=route)

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 2000:
        simulation.iterate()
    log.info(
        "simulation done after %d iterations", simulation.iteration_count()
    )
