# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "backports.zstd; python_version < '3.14'",
#     "matplotlib",
#     "numpy",
#     "shapely",
# ]
# ///
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Figure and numbers of the article collision-free-speed-model-defaults.md.

Runs the bottleneck of Xu et al. (2019) with four parameter sets and the
bottleneck of the getting-started notebook with the defaults, prints the
numbers the article quotes and writes
  bottlenecks.png   flow against width in the Xu bottleneck, and agents
                    through the getting-started bottleneck over time
The Xu runs take about half an hour on ten cores; their results are kept in
xu_sweep.csv next to this script and reused unless --sweep is given.
jupedsim is not on PyPI in this version; put a build on the path, e.g.
    PYTHONPATH=build/stage uv run jupedsim.org/www/articles/collision-free-speed-model-defaults/make_figures.py
"""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import jupedsim as jps
import matplotlib.pyplot as plt
import numpy as np
import shapely

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
XU_CSV = HERE / "xu_sweep.csv"
GETTING_STARTED_DATA = ROOT / "notebooks/demo-data/bottleneck/040_c_56_h-.txt"

# Xu et al. (2019), Fig. 11: width [m] and measured flow [1/s].
XU_EXPERIMENT = [
    (1.0, 1.832),
    (1.1, 1.988),
    (1.2, 2.312),
    (1.4, 2.706),
    (1.6, 2.842),
    (1.8, 3.551),
    (2.0, 3.549),
    (2.2, 4.063),
    (2.5, 5.116),
]
XU_AGENTS = 178
XU_SEEDS = range(10)
XU_LINE = 1.0  # y of the measurement line in the gap
XU_MAX_TIME = 400.0
XU_MAX_PAUSE = 60.0  # a run in which nobody crosses for this long is stuck

# Parameter sets; every agent walks at the default desired speed of 1.2 m/s.
# The defaults are what CollisionFreeSpeedModelState() gives.
SETS = {
    "1.4 values": dict(
        radius=0.2,
        time_gap=1.0,
        strength_neighbor_repulsion=8.0,
        range_neighbor_repulsion=0.1,
        strength_geometry_repulsion=5.0,
        range_geometry_repulsion=0.02,
        neighbor_repulsion_anisotropy=0.0,
    ),
    "first 2.0 calibration": dict(
        radius=0.155,
        time_gap=0.956,
        strength_neighbor_repulsion=2.83,
        range_neighbor_repulsion=0.15,
        strength_geometry_repulsion=5.95,
        range_geometry_repulsion=0.021,
        neighbor_repulsion_anisotropy=0.5,
    ),
    "defaults": {},
    "defaults, no vision factor": dict(neighbor_repulsion_anisotropy=0.0),
}
STYLE = {
    "1.4 values": dict(color="C1", marker="s", ls="--"),
    "first 2.0 calibration": dict(color="C2", marker="D", ls=":"),
    "defaults": dict(color="C0", marker="o", ls="-"),
    "defaults, no vision factor": dict(color="C3", marker="v", ls="-."),
}


# --- Xu et al. (2019) bottleneck -----------------------------------------------


def xu_geometry(width):
    return shapely.unary_union(
        [
            shapely.box(-3.5, -12, 3.5, 0),
            shapely.box(-width / 2, 0, width / 2, 2),
            shapely.box(-3.5, 2, 3.5, 4),
        ]
    )


def xu_run(case):
    """Flow through the gap; a run counts as stuck after XU_MAX_PAUSE."""
    name, width, seed = case
    builder = jps.GeometryBuilder()
    region = builder.add_region(polygon=xu_geometry(width), height=0.0)
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(), geometry=builder.build(), dt=0.01
    )
    exit_area = shapely.box(-3.5, 3.5, 3.5, 4)
    exit_id = sim.add_target(jps.Exit([(exit_area, region)]))
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_id)])
    positions = jps.distribute_by_number(
        polygon=shapely.box(-3.5, -12, 3.5, -2),
        number_of_agents=XU_AGENTS,
        distance_to_agents=0.4,
        distance_to_polygon=0.2,
        seed=seed,
    )
    for position in positions:
        state = jps.CollisionFreeSpeedModelState(**SETS[name])
        sim.add_agent(region.at(*position), route=route, state=state)
    previous, crossed = {}, {}
    last_crossing = 0.0
    while sim.agent_count() > 0 and sim.elapsed_time() < XU_MAX_TIME:
        sim.iterate(4)
        time = sim.elapsed_time()
        if time - last_crossing > XU_MAX_PAUSE:
            break
        for agent in sim.agents():
            y = agent.location.xy[1]
            before = previous.get(agent.id)
            previous[agent.id] = (time, y)
            if (
                before is None
                or agent.id in crossed
                or not before[1] < XU_LINE <= y
            ):
                continue
            fraction = (XU_LINE - before[1]) / (y - before[1])
            crossed[agent.id] = before[0] + fraction * (time - before[0])
            last_crossing = time
    times = np.sort(list(crossed.values()))
    flow = (
        (len(times) - 1) / (times[-1] - times[0]) if len(times) > 1 else np.nan
    )
    return dict(
        set=name,
        width=width,
        seed=seed,
        flow=flow,
        crossed=len(times),
        stuck=int(len(times) < XU_AGENTS),
    )


def xu_sweep():
    cases = [
        (name, width, seed)
        for name in SETS
        for width, _ in XU_EXPERIMENT
        for seed in XU_SEEDS
    ]
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(xu_run, cases))
    with XU_CSV.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def xu_load():
    with XU_CSV.open() as f:
        return [
            dict(
                set=row["set"],
                width=float(row["width"]),
                flow=float(row["flow"]),
                stuck=int(row["stuck"]),
            )
            for row in csv.DictReader(f)
        ]


def xu_curve(rows, name):
    """Mean flow of the runs that emptied the room, and stuck runs, per width."""
    widths, flows, stuck = [], [], []
    for width, _ in XU_EXPERIMENT:
        runs = [r for r in rows if r["set"] == name and r["width"] == width]
        done = [r["flow"] for r in runs if not r["stuck"]]
        widths.append(width)
        flows.append(np.mean(done) if done else np.nan)
        stuck.append(sum(r["stuck"] for r in runs))
    return np.array(widths), np.array(flows), stuck


def xu_numbers(rows):
    measured = np.array([flow for _, flow in XU_EXPERIMENT])
    print("Xu bottleneck, 10 seeds per width, desired speed 1.2 m/s:")
    for name in SETS:
        _, flows, stuck = xu_curve(rows, name)
        deviation = 100 * (flows / measured - 1)
        print(
            f"  {name:28s} stuck runs {sum(stuck):2d}/90 "
            f"(per width {stuck}), flow {np.nanmin(deviation):+.0f} % "
            f"to {np.nanmax(deviation):+.0f} % of the experiment"
        )


# --- Getting-started bottleneck ------------------------------------------------


def getting_started_geometry():
    left = [
        (-0.7, -1.1),
        (-0.25, -1.1),
        (-0.25, -0.15),
        (-0.4, 0.0),
        (-2.8, 0.0),
        (-2.8, 6.7),
        (-3.05, 6.7),
        (-3.05, -0.3),
        (-0.7, -0.3),
        (-0.7, -1.0),
    ]
    right = [
        (0.25, -1.1),
        (0.7, -1.1),
        (0.7, -0.3),
        (3.05, -0.3),
        (3.05, 6.7),
        (2.8, 6.7),
        (2.8, 0.0),
        (0.4, 0.0),
        (0.25, -0.15),
        (0.25, -1.1),
    ]
    area = [(3.5, -2), (3.5, 8), (-3.5, 8), (-3.5, -2)]
    return shapely.Polygon(area, holes=[left, right])


def first_crossings(tracks):
    """Times at which each track first crosses y = 0 downwards, |x| <= 0.35."""
    times = []
    for points in tracks.values():
        for (_, x0, y0), (t1, x1, y1) in zip(points, points[1:]):
            if y0 >= 0.0 > y1 and abs(0.5 * (x0 + x1)) <= 0.35:
                times.append(t1)
                break
    return np.sort(times)


def flow_10_90(times):
    """Flow between the 10th and the 90th percent of the crossings."""
    i, j = int(0.1 * len(times)), int(0.9 * len(times)) - 1
    return (j - i) / (times[j] - times[i])


def getting_started():
    """Crossing times of the experiment and of the defaults."""
    data = np.loadtxt(GETTING_STARTED_DATA, comments="#")
    tracks = {}
    for agent, frame, x, y, _ in data[np.lexsort((data[:, 1], data[:, 0]))]:
        tracks.setdefault(agent, []).append((frame / 25.0, x, y))
    experiment = first_crossings(tracks)

    builder = jps.GeometryBuilder()
    region = builder.add_region(polygon=getting_started_geometry(), height=0.0)
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(), geometry=builder.build()
    )
    exit_area = shapely.box(-0.2, -1.9, 0.2, -1.7)
    exit_id = sim.add_target(jps.Exit([(exit_area, region)]))
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_id)])
    for _, _, x, y, _ in data[data[:, 1] == 0]:
        sim.add_agent(
            region.at(x, y),
            route=route,
            state=jps.CollisionFreeSpeedModelState(),
        )
    tracks = {}
    while sim.agent_count() > 0 and sim.elapsed_time() < 150:
        if sim.iteration_count() % 4 == 0:
            for agent in sim.agents():
                tracks.setdefault(agent.id, []).append(
                    (sim.elapsed_time(), *agent.location.xy)
                )
        sim.iterate()
    simulated = first_crossings(tracks)
    print("Getting-started bottleneck (CrowdQueue run 040_c_56_h-):")
    for name, times in (("experiment", experiment), ("defaults", simulated)):
        print(
            f"  {name:10s} {len(times)} crossings, last at {times[-1]:.1f} s, "
            f"flow {flow_10_90(times):.2f} /s"
        )
    print(
        f"  agents left after {sim.elapsed_time():.0f} s: {sim.agent_count()}"
    )
    return experiment, simulated


# --- Figure --------------------------------------------------------------------


def style_axis(ax, title):
    ax.set_title(title, loc="left")
    ax.tick_params(axis="both", which="both", length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)


def figure(rows, experiment, simulated):
    fig, (ax_xu, ax_gs) = plt.subplots(
        1, 2, figsize=(12, 4.8), gridspec_kw=dict(wspace=0.25)
    )
    widths, measured = zip(*XU_EXPERIMENT)
    ax_xu.plot(
        widths, measured, "k^", ms=7, label="experiment (Xu et al. 2019)"
    )
    for name in SETS:
        w, flow, stuck = xu_curve(rows, name)
        ax_xu.plot(w, flow, lw=1.6, ms=5, label=name, **STYLE[name])
        for wi, fi, si in zip(w, flow, stuck):
            if si:
                ax_xu.annotate(
                    f"{si}/10 stuck",
                    (wi, fi if np.isfinite(fi) else 0.5),
                    xytext=(6, -12),
                    textcoords="offset points",
                    fontsize=8,
                    color=STYLE[name]["color"],
                )
    ax_xu.set_xlabel("bottleneck width w [m]")
    ax_xu.set_ylabel("flow J [1/s] (runs that emptied the room)")
    ax_xu.set_ylim(bottom=0)
    ax_xu.legend(loc="upper left", fontsize=8.5)
    style_axis(ax_xu, "(a) Xu bottleneck, 178 agents, 10 seeds per width")

    for name, times, kwargs in (
        ("experiment 040_c_56_h-", experiment, dict(color="k", ls="--")),
        ("defaults", simulated, dict(color=STYLE["defaults"]["color"])),
    ):
        ax_gs.step(
            times,
            np.arange(1, len(times) + 1),
            where="post",
            lw=1.6,
            label=f"{name}: {flow_10_90(times):.2f} /s",
            **kwargs,
        )
    ax_gs.set_xlabel("t [s]")
    ax_gs.set_ylabel("agents through the bottleneck entrance")
    ax_gs.legend(loc="lower right", fontsize=8.5)
    style_axis(ax_gs, "(b) getting-started bottleneck, 0.5 m, 75 agents")

    fig.savefig(HERE / "bottlenecks.png", dpi=150, bbox_inches="tight")


def main():
    plt.style.use(ROOT / "jupedsim.org/theme/jupedsim.mplstyle")
    if "--sweep" in sys.argv or not XU_CSV.exists():
        xu_sweep()
    rows = xu_load()
    xu_numbers(rows)
    experiment, simulated = getting_started()
    figure(rows, experiment, simulated)


if __name__ == "__main__":
    main()
