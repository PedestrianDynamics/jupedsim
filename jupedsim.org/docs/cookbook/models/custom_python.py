# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shows: how to write your own operational model in Python.

Subclass ``CustomOperationalModel`` and implement ``compute_next_state``. It
gets an agent's state and what the agent perceives in this step, and returns
a new state and the movement ``(dx, dy)`` of the agent. Keep the state
immutable (a frozen dataclass) and return a new one with
``dataclasses.replace``.

This toy model walks towards the target at the desired speed and stops while
another agent stands close ahead. Python models are much slower than the
built-in ones. For a complete model see
``python_modules/jupedsim_examples/jupedsim_examples/models/pysocial_force.py``.

Run: python custom_python.py
"""

import dataclasses
import pathlib

import jupedsim as jps
import shapely


# [recipe-start]
@dataclasses.dataclass(frozen=True)
class StopAndGoState:
    desired_speed: float = 1.2  # m/s
    safety_distance: float = 0.6  # m
    stopped: bool = False


class StopAndGoModel(jps.CustomOperationalModel):
    def compute_next_state(self, state, step):
        dx, dy = step.route_orientation  # unit vector towards the target
        blocked = any(
            # relative_position points from this agent to the neighbor.
            n.relative_position[0] * dx + n.relative_position[1] * dy > 0
            for n in step.other_agents_in_range(state.safety_distance)
        )
        speed = 0.0 if blocked else state.desired_speed
        new_state = dataclasses.replace(state, stopped=blocked)
        return new_state, (dx * speed * step.dt, dy * speed * step.dt)


# [recipe-end]


geo_builder = jps.GeometryBuilder()
corridor = geo_builder.add_region(polygon=shapely.box(0, 0, 20, 2), height=0.0)
simulation = jps.Simulation(
    model=StopAndGoModel(),
    geometry=geo_builder.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path("custom_python.sqlite")
    ),
)
exit_ = simulation.add_target(jps.Exit([(shapely.box(19, 0, 20, 2), corridor)]))
route = simulation.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
# A slow agent in front of a fast one: the fast one has to wait.
simulation.add_agent(
    corridor.at(4, 1), route=route, state=StopAndGoState(desired_speed=0.5)
)
simulation.add_agent(
    corridor.at(1, 1), route=route, state=StopAndGoState(desired_speed=1.5)
)

with simulation:
    while simulation.agent_count() > 0 and simulation.iteration_count() < 10000:
        simulation.iterate()
        if simulation.iteration_count() % 500 == 0:
            stopped = sum(a.state.stopped for a in simulation.agents())
            print(f"t = {simulation.elapsed_time():4.1f} s: {stopped} stopped")
    print(
        f"t = {simulation.elapsed_time():.1f} s: "
        f"{simulation.agent_count()} agents still inside"
    )
