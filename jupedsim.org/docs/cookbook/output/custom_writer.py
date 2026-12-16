#! /usr/bin/env python3

# SPDX-License-Identifier: LGPL-3.0-or-later

"""Shows: how to write trajectories in your own format, here CSV.

Implement a custom TrajectoryWriter that outputs
agent trajectory data to a CSV file instead of the built-in SQLite format.
Each row holds z and the region besides (x, y): on floors stacked above
each other, (x, y) alone does not say where an agent is. The writer reads
all agents at once with ``Simulation.agent_locations()``.

Run: python custom_writer.py
"""

import csv
import pathlib

import jupedsim as jps
from jupedsim.serialization import TrajectoryWriter
from jupedsim.simulation import Simulation
from shapely import Polygon


# [recipe-start]
class CsvTrajectoryWriter(TrajectoryWriter):
    """Write trajectory data to a CSV file."""

    def __init__(
        self,
        output_file: pathlib.Path,
        every_nth_frame: int = 1,
    ) -> None:
        if every_nth_frame < 1:
            raise TrajectoryWriter.Error("'every_nth_frame' must be > 0")

        self._output_file = output_file
        self._every_nth_frame = every_nth_frame
        self._file = None
        self._csv_writer = None

    def begin_writing(self, simulation: Simulation) -> None:
        self._file = open(self._output_file, "w", newline="")
        self._csv_writer = csv.writer(self._file)
        self._csv_writer.writerow(["frame", "id", "x", "y", "z", "region_id"])

    def write_iteration_state(self, simulation: Simulation) -> None:
        iteration = simulation.iteration_count()
        if iteration % self._every_nth_frame != 0:
            return

        frame = iteration // self._every_nth_frame
        # Batch read: all agent locations as numpy arrays.
        ids, xyz, region_ids = simulation.agent_locations()
        self._csv_writer.writerows(
            [frame, agent_id, x, y, z, region_id]
            for agent_id, (x, y, z), region_id in zip(
                ids.tolist(), xyz.tolist(), region_ids.tolist()
            )
        )

    def every_nth_frame(self) -> int:
        return self._every_nth_frame

    def close(self) -> None:
        """Flush and close the CSV file."""
        if self._file:
            self._file.close()
            self._file = None


# [recipe-end]


def main():
    p1 = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
    p2 = Polygon([(10, 4), (20, 4), (20, 6), (10, 6)])
    geo_builder = jps.GeometryBuilder()
    region = geo_builder.add_region(polygon=p1.union(p2), height=0.0)

    output_file = pathlib.Path("custom_writer.csv")

    simulation = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=geo_builder.build(),
        trajectory_writer=CsvTrajectoryWriter(
            output_file=output_file,
            every_nth_frame=5,
        ),
    )

    exit_ = simulation.add_target(
        jps.Exit([([(18, 4), (20, 4), (20, 6), (18, 6)], region)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )

    for pos in [(1, 2), (3, 8), (5, 5)]:
        simulation.add_agent(
            region.at(*pos),
            route=route,
            state=jps.CollisionFreeSpeedModelState(radius=0.3),
        )

    with simulation:
        while (
            simulation.agent_count() > 0 and simulation.iteration_count() < 5000
        ):
            simulation.iterate()
        print(
            f"Simulation completed after {simulation.iteration_count()} iterations"
        )

    with open(output_file) as csv_file:
        lines = csv_file.readlines()
    print(f"Wrote {len(lines) - 1} rows to {output_file}, the first ones:")
    print("".join(lines[:4]), end="")


if __name__ == "__main__":
    main()
