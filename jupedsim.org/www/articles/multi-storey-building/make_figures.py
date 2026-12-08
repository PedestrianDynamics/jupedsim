# SPDX-License-Identifier: LGPL-3.0-or-later
"""Figures of the article "A multi-storey building in JuPedSim 2.0".

Runs one evacuation of the building in building.py (50 occupants on each of
the ground floor and floors 1-5) and draws the floor plan of the stair core,
the trajectories in 3D and the height of every agent over time.

    python make_figures.py
"""

import pathlib

import matplotlib

matplotlib.use("Agg")
import building
import jupedsim as jps
import matplotlib.pyplot as plt
import numpy as np
import shapely
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, PathPatch
from matplotlib.path import Path as MplPath
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE = pathlib.Path(__file__).resolve().parent
plt.style.use(HERE.parents[2] / "theme" / "jupedsim.mplstyle")

OCCUPANTS = 50
SEED = 1
OCCUPIED = ["floor_0", "floor_1", "floor_2", "floor_3", "floor_4", "floor_5"]
LEVEL_NAMES = ["ground", "1st", "2nd", "3rd", "4th", "5th"]
# Horizontal free speed on the floors (mean, sd, clip) and downstairs
# (Burghardt, Seyfried and Klingsch 2013, doi:10.1016/j.trc.2013.05.002).
V_FLOOR = (1.34, 0.26, 0.8, 1.9)
V_STAIR = 0.70
# Office area inside the facade, and the assembly strip south of the core.
OFFICE_AREA = shapely.box(-18.6, -1.8, -2.1, 14.7)
ASSEMBLY = [(-16.5, -9.5), (-4.5, -9.5), (-4.5, -8.5), (-16.5, -8.5)]
SAMPLE_EVERY = 10  # iterations, i.e. 0.1 s


def start_positions():
    """Random positions in the office area of each occupied floor."""
    positions = []
    for k, name in enumerate(OCCUPIED):
        boundary, holes = building.REGIONS[name][1]
        area = shapely.Polygon(boundary, holes).intersection(OFFICE_AREA)
        points = jps.distribute_by_number(
            polygon=area,
            number_of_agents=OCCUPANTS,
            distance_to_agents=0.5,
            distance_to_polygon=0.3,
            seed=SEED * 100 + k,
        )
        positions += [(name, k, p) for p in points]
    return positions


def run():
    """One evacuation; returns samples (t, id, x, y, z), origins and exit times."""
    geometry, regions = building.build()
    sim = jps.Simulation(model=jps.CollisionFreeSpeedModel(), geometry=geometry)
    flights = {r.id for r in geometry.regions() if "_to_" in r.name}
    target = sim.add_target(jps.Exit([(ASSEMBLY, regions["floor_0"])]))
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, target)])
    rng = np.random.default_rng(SEED)
    mean, sd, low, high = V_FLOOR
    v_floor, origin = {}, {}
    for name, k, (x, y) in start_positions():
        v = float(np.clip(rng.normal(mean, sd), low, high))
        agent = sim.add_agent(
            regions[name].at(x, y),
            route=route,
            state=jps.CollisionFreeSpeedModelState(desired_speed=v),
        )
        v_floor[agent.id], origin[agent.id] = v, k
    samples = []
    # [speed-switch-start]
    on_flight = {}
    while sim.agent_count() and sim.elapsed_time() < 600:
        ids, xyz, region_ids = sim.agent_locations()
        for aid, rid in zip(ids.tolist(), region_ids.tolist()):
            if on_flight.get(aid) == (rid in flights):
                continue
            on_flight[aid] = rid in flights
            ratio = V_STAIR / V_FLOOR[0] if on_flight[aid] else 1.0
            sim.agent(aid).state.desired_speed = v_floor[aid] * ratio
        # [speed-switch-end]
        if sim.iteration_count() % SAMPLE_EVERY == 0:
            t = np.full(len(ids), sim.elapsed_time())
            samples.append(np.column_stack([t, ids, xyz]))
        sim.iterate()
    exit_time = {r.agent_id: r.time for r in sim.removed_agents()}
    print(
        f"{len(origin)} agents, {sim.agent_count()} left, "
        f"last out after {max(exit_time.values()):.1f} s"
    )
    print(jps.get_build_info())
    return geometry, np.concatenate(samples), origin, exit_time


def faces(geometry):
    """Vertices, triangles and region names per triangle."""
    vertices = np.array(geometry.vertices())
    triangles = np.array(geometry.triangles())
    names = {r.id: r.name for r in geometry.regions()}
    region = [names[i] for i in geometry.region_id_per_face()]
    return vertices, triangles, np.array(region)


def fill(ax, triangles, color, alpha):
    """Draws the union of triangles (x, y) as filled polygons with holes."""
    union = shapely.union_all([shapely.Polygon(t[:, :2]) for t in triangles])
    for polygon in getattr(union, "geoms", [union]):
        rings = [polygon.exterior, *polygon.interiors]
        path = MplPath.make_compound_path(
            *[MplPath(np.asarray(r.coords)[:, :2], closed=True) for r in rings]
        )
        ax.add_patch(PathPatch(path, color=color, alpha=alpha, lw=0))


def plan(geometry):
    """Floor plan of the 1st floor around the stair core."""
    vertices, triangles, region = faces(geometry)
    fig, ax = plt.subplots(figsize=(8, 6))
    parts = [
        ("floor_1", "C0", "1st floor (region at 3.05 m)"),
        ("landing_1", "C2", "mid landing (region at 4.57 m)"),
    ]
    for name, color, _ in parts:
        fill(ax, vertices[triangles[region == name]], color, 0.35)
    flights = np.char.find(region.astype(str), "floor_1_to_") >= 0
    flights |= np.char.find(region.astype(str), "_to_floor_1_") >= 0
    fill(ax, vertices[triangles[flights]], "C1", 0.6)
    for name, (a, edge_a, b, edge_b) in building.CONNECTORS.items():
        if "floor_1" not in (a, b):
            continue
        for edge in (edge_a, edge_b):
            (x0, y0), (x1, y1) = edge
            ax.plot([x0, x1], [y0, y1], color="black", lw=2)
    ax.set_xlim(-19, -1)
    ax.set_ylim(-9, 4)
    ax.set_aspect("equal")
    ax.set_xlabel("x / m")
    ax.set_ylabel("y / m")
    handles = [Patch(color=c, alpha=0.5, label=label) for _, c, label in parts]
    handles += [
        Patch(color="C1", alpha=0.6, label="stair flights (connectors)"),
        Line2D([], [], color="black", lw=2, label="edges joined by a flight"),
    ]
    ax.legend(handles=handles, loc="lower left", fontsize=8)
    fig.savefig(HERE / "plan.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def trajectories(geometry, samples, origin):
    """All trajectories in 3D, coloured by the occupants' floor."""
    vertices, triangles, region = faces(geometry)
    flights = np.char.find(region.astype(str), "_to_") >= 0
    centre = vertices[triangles].mean(axis=1)
    keep = (centre[:, 0] > -21) & (centre[:, 0] < 0)
    keep &= (centre[:, 1] > -10) & (centre[:, 1] < 17)
    fig = plt.figure(figsize=(8, 8))
    ax = fig.add_subplot(projection="3d")
    for mask, color, alpha in (
        (~flights & keep, "0.85", 0.25),
        (flights, "0.2", 0.35),
    ):
        ax.add_collection3d(
            Poly3DCollection(
                vertices[triangles[mask]],
                facecolor=color,
                edgecolor="none",
                alpha=alpha,
            )
        )
    for aid in np.unique(samples[:, 1]):
        path = samples[samples[:, 1] == aid][::5]
        ax.plot(
            path[:, 2],
            path[:, 3],
            path[:, 4] + 0.05,
            color=f"C{origin[int(aid)]}",
            lw=0.5,
            alpha=0.7,
        )
    ax.set_xlim(-21, 0)
    ax.set_ylim(-10, 17)
    ax.set_zlim(0, 18.5)
    ax.set_box_aspect((21, 27, 26))
    ax.view_init(elev=22, azim=-62)
    ax.set_axis_off()
    handles = [Line2D([], [], color=f"C{k}", lw=2) for k in range(6)]
    ax.legend(
        handles,
        [f"{n} floor" for n in LEVEL_NAMES],
        title="occupants of the",
        loc="upper left",
    )
    fig.savefig(HERE / "trajectories.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def heights(samples, origin):
    """Height of every agent over time."""
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for aid in np.unique(samples[:, 1]):
        path = samples[samples[:, 1] == aid]
        ax.plot(path[:, 0], path[:, 4], color=f"C{origin[int(aid)]}", lw=0.5)
    for k, name in enumerate(LEVEL_NAMES):
        ax.text(1, 3.048 * k + 0.25, f"{name} floor", fontsize=8)
    ax.set_xlim(0, None)
    ax.set_xlabel("time / s")
    ax.set_ylabel("height z / m")
    fig.savefig(HERE / "heights.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def main():
    geometry, samples, origin, _ = run()
    plan(geometry)
    trajectories(geometry, samples, origin)
    heights(samples, origin)


if __name__ == "__main__":
    main()
