# SPDX-License-Identifier: LGPL-3.0-or-later
"""Internal: 1.4 exit stages on the current API. No API guarantees.

The movement-disability study and the RiMEA 8 builder drove jupedsim 1.4
directly: ``add_exit_stage(polygon)`` plus a one-stage journey. A 1.4
agent walked the shortest path to the exit polygon's centroid and was
flagged by the exit stage in the iteration after its centre entered the
polygon (it still moved in that iteration) and removed at the beginning
of the one after that. :class:`ExitSteeringSimulation` keeps exactly that
on the current API: agents are steered (``steer_to``, the
walkable-surface shortest path) to the centroid; an agent whose centre is
inside its exit polygon before iteration K + 1 is marked for removal
before iteration K + 2, whose first step removes it.

Models go through ``MODEL_CLASSES`` (Decision 4): the 1.4 name
``CollisionFreeSpeedModel`` is ``CollisionFreeSpeedModelTordeux2016`` now.
"""

from __future__ import annotations

from collections.abc import Sequence

import jupedsim as jps
import shapely
from jupedsim.internal.scenarios.simulation_init import (
    MODEL_CLASSES,
    state_class,
)
from shapely.geometry import Polygon


def collision_free_speed_model(**params):
    """The 1.4 ``CollisionFreeSpeedModel`` with the given parameters."""
    return MODEL_CLASSES["CollisionFreeSpeedModel"](**params)


def collision_free_speed_state(**fields):
    """Per-agent state of the 1.4 ``CollisionFreeSpeedModel``."""
    return state_class("CollisionFreeSpeedModel")(**fields)


class ExitSteeringSimulation:
    """A ``jupedsim.Simulation`` on one region with 1.4-style exit stages.

    Attributes not defined here (``agents``, ``agent``, ``agent_count``,
    ``elapsed_time``, ``agent_locations`` …) are those of the wrapped
    simulation.
    """

    def __init__(self, *, model, walkable: Polygon, dt: float = 0.01):
        builder = jps.GeometryBuilder()
        self.region = builder.add_region(polygon=walkable, height=0.0)
        self.simulation = jps.Simulation(
            model=model, geometry=builder.build(), dt=dt
        )
        self._exits: list[Polygon] = []
        self._exit_of: dict[int, int] = {}
        self._flagged: list[int] = []

    def __getattr__(self, name):
        if name == "simulation":
            raise AttributeError(name)
        return getattr(self.simulation, name)

    def add_exit_stage(self, polygon: Sequence[tuple[float, float]]) -> int:
        """Add an exit polygon; return its id (index)."""
        self._exits.append(Polygon(polygon))
        return len(self._exits) - 1

    def add_agent(self, *, exit_id: int, position, state) -> int:
        """Add an agent at ``position`` walking to exit ``exit_id``."""
        target = self._exits[exit_id].centroid
        agent = self.simulation.add_agent(
            self.region.at(float(position[0]), float(position[1])),
            steer_to=self.region.at(target.x, target.y),
            state=state,
        )
        self._exit_of[agent.id] = exit_id
        return agent.id

    def agent_positions(self) -> dict[int, tuple[float, float]]:
        """``(x, y)`` of every agent by id, in id order."""
        ids, xyz, _ = self.simulation.agent_locations()
        return {
            int(i): (float(p[0]), float(p[1]))
            for i, p in sorted(zip(ids, xyz, strict=True), key=lambda e: e[0])
        }

    def iterate(self, count: int = 1) -> None:
        """Advance ``count`` iterations, removing agents that left.

        As in 1.4: an agent whose centre is inside its exit after
        iteration K is flagged during K + 1 (it still moves and counts as
        a neighbour) and removed at the beginning of K + 2.
        """
        for _ in range(count):
            flagged = self._collect_exited()
            for agent_id in self._flagged:
                self.simulation.mark_agent_for_removal(
                    self.simulation.agent(agent_id)
                )
            self.simulation.iterate()
            self._flagged = flagged

    def _collect_exited(self) -> list[int]:
        ids, xyz, _ = self.simulation.agent_locations()
        exited: list[int] = []
        if len(ids) == 0:
            return exited
        for exit_id, polygon in enumerate(self._exits):
            inside = shapely.contains_xy(polygon, xyz[:, 0], xyz[:, 1])
            for agent_id in ids[inside]:
                agent_id = int(agent_id)
                if self._exit_of.get(agent_id) == exit_id:
                    exited.append(agent_id)
                    del self._exit_of[agent_id]
        return exited
