# SPDX-License-Identifier: LGPL-3.0-or-later

"""Shows: how to write trajectories to SQLite and read them back.

Runs a short simulation, writes the trajectory to a SQLite file, then reads
the file back with ``SqliteTrajectoryLoader`` and plots the trajectories on top
of the walkable area.

Extra dependencies for this example (beyond JuPedSim itself):

    pip install matplotlib

The script writes ``sqlite_write_and_load.sqlite`` and ``.png`` to the
current working directory.

Run: python sqlite_write_and_load.py
"""

import pathlib

import jupedsim as jps
import matplotlib.pyplot as plt
import shapely
from shapely import Polygon


def main() -> None:
    room1 = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
    room2 = Polygon([(15, 0), (25, 0), (25, 10), (15, 10)])
    corridor = Polygon([(10, 4.5), (28, 4.5), (28, 5.5), (10, 5.5)])

    geo_builder = jps.GeometryBuilder()
    region = geo_builder.add_region(
        polygon=corridor.union(room1.union(room2)), height=0.0
    )
    out = pathlib.Path("sqlite_write_and_load.sqlite")
    with jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=4
    ) as writer:
        sim = jps.Simulation(
            model=jps.CollisionFreeSpeedModel(),
            geometry=geo_builder.build(),
            trajectory_writer=writer,
            dt=0.01,
        )
        exit_area = Polygon([(27, 4.5), (28, 4.5), (28, 5.5), (27, 5.5)])
        exit_ = sim.add_target(jps.Exit([(exit_area, region)]))
        route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
        spawning_area = Polygon([(0, 0), (5, 0), (5, 10), (0, 10)])
        num_agents = 150
        pos_in_spawning_area = jps.distributions.distribute_by_number(
            polygon=spawning_area,
            number_of_agents=num_agents,
            distance_to_agents=0.4,
            distance_to_polygon=0.2,
            seed=1,
        )
        for position in pos_in_spawning_area:
            sim.add_agent(
                region.at(*position),
                route=route,
                state=jps.CollisionFreeSpeedModelState(),
            )

        while sim.agent_count() > 0 and sim.iteration_count() < 2000:
            sim.iterate()
    print(
        f"Wrote {out.resolve()} ({sim.iteration_count()} iterations, "
        f"every_nth_frame=4)"
    )

    with jps.SqliteTrajectoryLoader(out) as loader:
        region_trajectories = [
            loader.load_region_trajectory(int(region_id))
            for region_id in loader.load_region_ids()
        ]

    fig, ax = plt.subplots(figsize=(8, 6))
    for res in region_trajectories:
        traj = res["frame"]["data"]
        print(
            f"Loaded {len(traj)} rows, {len(set(traj['id']))} agents, "
            f"{traj['frame'].max() + 1} frames at {res['fps']:.1f} fps"
        )
        polygon = shapely.from_wkt(res["wkt"])
        for ring in [polygon.exterior, *polygon.interiors]:
            ax.plot(*ring.xy, color="black", linewidth=1)
        for agent_id in sorted(set(traj["id"])):
            rows = traj[traj["id"] == agent_id]
            ax.plot(rows["x"], rows["y"], linewidth=0.5)
    ax.set_aspect("equal")
    ax.set_title("SqliteTrajectoryWriter output")
    png = out.with_suffix(".png")
    fig.savefig(png, dpi=120, bbox_inches="tight")
    print(f"Saved plot to {png.resolve()}")


if __name__ == "__main__":
    main()
