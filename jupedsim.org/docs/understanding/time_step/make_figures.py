# /// script
# requires-python = ">=3.11"
# dependencies = ["h5py", "hdf5plugin", "matplotlib", "numpy", "shapely"]
# ///
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Figures and numbers of the page time_step.rst.

Writes the figures next to this script and prints the numbers the page
quotes:
  dt_sweep.png           flow, run time, smallest clearance to walls and
                         agents, and share of overlapping positions against
                         dt for the built-in models
  orbit.png              social force agent steered to a point
  skipped_waypoint.png   an agent stepping over a thin waypoint
The sweep (6 models, 7 time steps, 5 seeds) takes a few minutes; its
results are kept in dt_sweep.csv and reused unless --sweep is given.
jupedsim is not on PyPI in this version; put a build on the path, e.g.
    PYTHONPATH=build/stage uv run jupedsim.org/docs/understanding/time_step/make_figures.py
"""

import csv
import math
import sys
import time
from pathlib import Path

import jupedsim as jps
import matplotlib.pyplot as plt
import numpy as np
import shapely
from shapely import box, unary_union

HERE = Path(__file__).parent
SWEEP_CSV = HERE / "dt_sweep.csv"
INK = "#2b2b2b"
GREY = "#8c96a3"
ALERT = "#d7301f"
PATH = "#3f6fb5"

DTS = [0.0025, 0.005, 0.01, 0.02, 0.05, 0.075, 0.1]
SEEDS = [1, 2, 3, 4, 5]
ROOM = unary_union([box(0, 0, 8, 8), box(8, 3.4, 10, 4.6), box(10, 0, 14, 8)])
# The exit keeps clear of the far wall: the wall repulsion of the social
# force model stops an agent about 0.5 m in front of a wall.
EXIT = [(12.6, 0), (14, 0), (14, 8), (12.6, 8)]

# Model, state, and the radius used to measure overlaps.
MODELS = {
    "CollisionFreeSpeedModel": (
        jps.CollisionFreeSpeedModel,
        jps.CollisionFreeSpeedModelState,
        0.155,
    ),
    "CollisionFreeSpeedModelTordeux2016": (
        jps.CollisionFreeSpeedModelTordeux2016,
        jps.CollisionFreeSpeedModelTordeux2016State,
        0.2,
    ),
    "AnticipationVelocityModel": (
        jps.AnticipationVelocityModel,
        jps.AnticipationVelocityModelState,
        0.2,
    ),
    "WarpDriverModel": (jps.WarpDriverModel, jps.WarpDriverModelState, 0.15),
    "SocialForceModel": (jps.SocialForceModel, jps.SocialForceModelState, 0.3),
    "GeneralizedCentrifugalForceModel": (
        jps.GeneralizedCentrifugalForceModel,
        jps.GeneralizedCentrifugalForceModelState,
        None,  # elliptical agents: no circle to measure overlaps with
    ),
}


# --- dt sweep ------------------------------------------------------------------


def bottleneck_run(name, dt, seed, agents=40, max_time=120.0):
    """40 agents through a 1.2 m bottleneck; aggregates of one run.

    Agents start 0.85 m apart, so that no model starts with agents in
    contact (the ellipses of the generalized centrifugal force model are up
    to 0.8 m wide).
    """
    model, state, radius = MODELS[name]
    builder = jps.GeometryBuilder()
    region = builder.add_region(polygon=ROOM, height=0.0)
    sim = jps.Simulation(model=model(), geometry=builder.build(), dt=dt)
    exit_ = sim.add_target(jps.Exit([(EXIT, region)]))
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
    positions = jps.distribute_by_number(
        polygon=box(0.4, 0.4, 7.4, 7.6),
        number_of_agents=agents,
        distance_to_agents=0.85,
        distance_to_polygon=0.35,
        seed=seed,
    )
    for position in positions:
        sim.add_agent(region.at(*position), route=route, state=state())

    sample_every = max(1, round(0.1 / dt))  # the same simulated times
    min_gap = min_wall = math.inf
    samples = gap_overlaps = wall_overlaps = 0
    passed = {}
    error = ""
    start = time.perf_counter()
    while sim.agent_count() > 0 and sim.elapsed_time() < max_time:
        try:
            sim.iterate()
        except jps.SimulationError as exception:
            error = str(exception)
            break
        ids, xyz, _ = sim.agent_locations()
        for agent_id, x in zip(ids, xyz[:, 0]):
            if x >= 9.0 and agent_id not in passed:
                passed[agent_id] = sim.elapsed_time()
        if sim.iteration_count() % sample_every or len(ids) == 0:
            continue
        if radius is None:
            continue
        gap, wall = clearances(xyz[:, :2], radius)
        min_gap = min(min_gap, gap.min())
        min_wall = min(min_wall, wall.min())
        samples += len(ids)
        gap_overlaps += int((gap < 0).sum())
        wall_overlaps += int((wall < 0).sum())
    wall_clock = time.perf_counter() - start
    times = sorted(passed.values())
    flow = (len(times) - 1) / (times[-1] - times[0]) if len(times) > 2 else ""
    return {
        "model": name,
        "dt": dt,
        "seed": seed,
        "through": len(times),
        "flow": flow,
        "min_gap": "" if math.isinf(min_gap) else min_gap,
        "min_wall": "" if math.isinf(min_wall) else min_wall,
        "samples": samples,
        "gap_overlaps": gap_overlaps,
        "wall_overlaps": wall_overlaps,
        "wall_clock": wall_clock,
        "error": error,
    }


def clearances(xy, radius):
    """Gap of each agent to its nearest neighbour and to the nearest wall.

    Agents are circles of the given radius; a negative value is an overlap.
    """
    distance = np.linalg.norm(xy[:, None] - xy[None], axis=-1)
    distance[np.diag_indices(len(xy))] = np.inf
    gap = distance.min(axis=1) - 2 * radius
    wall = shapely.distance(ROOM.boundary, shapely.points(xy))
    inside = shapely.contains_xy(ROOM, xy[:, 0], xy[:, 1])
    return gap, np.where(inside, wall, -wall) - radius


def sweep():
    with open(SWEEP_CSV, "w", newline="") as f:
        writer = None
        for name in MODELS:
            for dt in DTS:
                for seed in SEEDS:
                    row = bottleneck_run(name, dt, seed)
                    if writer is None:
                        writer = csv.DictWriter(f, fieldnames=row.keys())
                        writer.writeheader()
                    writer.writerow(row)
                    f.flush()
                print(f"  {name} dt {dt}: done", flush=True)


def load_sweep():
    """Rows of dt_sweep.csv grouped as {model: {dt: [rows]}}."""
    grouped = {}
    with open(SWEEP_CSV) as f:
        for row in csv.DictReader(f):
            grouped.setdefault(row["model"], {}).setdefault(
                float(row["dt"]), []
            ).append(row)
    return grouped


def values(rows, key):
    """Values of one column; flow and run time only of runs without error."""
    if key in ("flow", "wall_clock"):
        rows = [r for r in rows if r["error"] == ""]
    return np.array([float(r[key]) for r in rows if r[key] != ""])


def overlap_share(rows, key):
    """Share (%) of the sampled agent positions that overlap, over all seeds."""
    samples = values(rows, "samples").sum()
    return 100 * values(rows, key).sum() / samples if samples else None


def panel_value(key, rows, reference):
    """Point and error bar of one panel for the runs of one model and dt."""
    if key in ("wall_overlaps", "gap_overlaps"):
        share = overlap_share(rows, key)
        return None if share is None else (share, 0)
    v = values(rows, key)
    if not len(v):
        return None
    if key == "flow":
        v = 100 * (v / reference - 1)
        return v.mean(), v.std()
    if key in ("min_wall", "min_gap"):
        return 100 * v.min(), 0
    return v.mean(), 0


def sweep_numbers(grouped):
    print("Bottleneck sweep, mean over seeds (flow relative to dt = 0.0025 s)")
    for name, by_dt in grouped.items():
        reference = values(by_dt[DTS[0]], "flow").mean()
        print(f"  {name}")
        for dt, rows in by_dt.items():
            flow = values(rows, "flow")
            gap = values(rows, "min_gap")
            wall = values(rows, "min_wall")
            errors = sum(r["error"] != "" for r in rows)
            through = values(rows, "through").mean()
            print(
                f"    dt {dt:<6}: flow {flow.mean():.2f} ± {flow.std():.2f} /s "
                f"({100 * (flow.mean() / reference - 1):+.0f} %), "
                f"through {through:.0f}/40, "
                f"min gap {gap.min() * 100 if len(gap) else float('nan'):+.1f} cm, "
                f"min wall {wall.min() * 100 if len(wall) else float('nan'):+.1f} cm, "
                f"overlapping: walls {overlap_share(rows, 'wall_overlaps') or 0:.3f} %"
                f", agents {overlap_share(rows, 'gap_overlaps') or 0:.3f} %, "
                f"run {values(rows, 'wall_clock').mean():.2f} s, errors {errors}"
            )


# --- Single-agent pitfalls -----------------------------------------------------


def orbit(dt, desired_speed=1.34, duration=30.0):
    """A social force agent steered to the point (0, 0)."""
    builder = jps.GeometryBuilder()
    region = builder.add_region(polygon=box(-10, -10, 10, 10), height=0.0)
    sim = jps.Simulation(
        model=jps.SocialForceModel(), geometry=builder.build(), dt=dt
    )
    agent = sim.add_agent(
        region.at(1.0, 0.0),
        steer_to=region.at(0.0, 0.0),
        state=jps.SocialForceModelState(
            desired_speed=desired_speed, velocity=(0.0, 1.0)
        ),
    )
    path, reached = [(0.0, 1.0, 0.0)], None
    while sim.elapsed_time() < duration:
        sim.iterate()
        if reached is None and sim.reached_targets():
            reached = sim.elapsed_time()
        path.append((sim.elapsed_time(), agent.location.x, agent.location.y))
    path = np.array(path)
    late = path[path[:, 0] > 20]
    distance = np.hypot(late[:, 1], late[:, 2])
    speed = float(np.hypot(*agent.state.velocity))
    return path, reached, distance.mean(), speed


def orbit_numbers():
    print("Social force agent steered to a point, desired speed 1.34 m/s")
    for dt in (0.01, 0.1, 0.5):
        _, reached, distance, speed = orbit(dt)
        arrival = (
            f"reached after {reached:.1f} s" if reached else "never reached"
        )
        print(
            f"  dt {dt}: {arrival}, after 20 s {100 * distance:.1f} cm from "
            f"the point at {speed:.2f} m/s"
        )


def thin_waypoint(dt, duration=60.0):
    """An agent heading through a 0.2 m wide waypoint to an exit."""
    builder = jps.GeometryBuilder()
    region = builder.add_region(polygon=box(0, 0, 20, 4), height=0.0)
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(), geometry=builder.build(), dt=dt
    )
    waypoint = sim.add_target(
        jps.Waypoint([([(10, 0), (10.2, 0), (10.2, 4), (10, 4)], region)])
    )
    exit_ = sim.add_target(
        jps.Exit([([(19.6, 0), (20, 0), (20, 4), (19.6, 4)], region)])
    )
    route = sim.add_route(
        [
            jps.FixedTransition(jps.AGENT_LOCATION, waypoint),
            jps.FixedTransition(waypoint, exit_),
        ]
    )
    agent = sim.add_agent(region.at(2, 2), route=route)
    path = []
    while sim.elapsed_time() < duration and sim.agent_count() > 0:
        sim.iterate()
        if sim.agent_count() > 0:
            path.append((sim.elapsed_time(), agent.location.x))
    left = sim.agent_count() == 0
    return np.array(path), left, sim.elapsed_time()


def waypoint_numbers():
    print("Agent at 1.2 m/s through a 0.2 m wide waypoint")
    for dt in (0.01, 0.1, 0.2, 0.3, 0.5):
        path, left, t = thin_waypoint(dt)
        result = (
            f"left at {t:.1f} s" if left else f"still there after {t:.0f} s"
        )
        print(f"  dt {dt} (step {120 * dt:.1f} cm): {result}")


def parameter_bounds():
    """Largest dt from the model parameters, for the defaults."""
    for name in (
        "CollisionFreeSpeedModel",
        "CollisionFreeSpeedModelTordeux2016",
    ):
        state = MODELS[name][1]()
        length = 2 * state.radius
        bound = min(
            state.time_gap / 2,
            length * (math.sqrt(2) - 1) / (state.desired_speed * math.sqrt(2)),
        )
        print(
            f"{name} defaults: l = {length:.2f} m, "
            f"v0 = {state.desired_speed} m/s, T = {state.time_gap} s, "
            f"dt <= {bound:.3f} s"
        )
    mass = jps.SocialForceModelState().mass
    body_force = 120_000  # default of jps.SocialForceModel
    print(
        f"SocialForceModel defaults: m = {mass} kg, k = {body_force} kg/s², "
        f"dt < 2 sqrt(m/k) = {2 * math.sqrt(mass / body_force):.3f} s"
    )


# --- Drawing -------------------------------------------------------------------


def style_axis(ax, title):
    ax.set_title(title, loc="left", fontsize=10, color=INK)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("0.75")
    ax.tick_params(length=0, labelcolor="dimgrey")
    ax.grid(axis="y", color="0.92", lw=0.8)


def caption(fig, text):
    fig.supxlabel(text, x=0.01, ha="left", fontsize=8.5, color="dimgrey")


def clip_low_points(ax, low):
    """Limit the y axis at low and label the points below it."""
    for line in ax.get_lines():
        x, y = line.get_data()
        for xi, yi in zip(x, y):
            if yi < low:
                ax.annotate(
                    f"{yi:.0f} cm",
                    (xi, low),
                    xytext=(-4, 6),
                    textcoords="offset points",
                    ha="right",
                    fontsize=8,
                    color=line.get_color(),
                    arrowprops={"arrowstyle": "->", "color": line.get_color()},
                )
    ax.set_ylim(bottom=low)


def figure_sweep(grouped):
    colours = {
        "CollisionFreeSpeedModel": "#3f6fb5",
        "CollisionFreeSpeedModelTordeux2016": "#7aa6d6",
        "AnticipationVelocityModel": "#2a9d8f",
        "WarpDriverModel": "#8c96a3",
        "SocialForceModel": "#d7301f",
        "GeneralizedCentrifugalForceModel": "#f08c4a",
    }
    markers = {
        "CollisionFreeSpeedModel": "o",
        "CollisionFreeSpeedModelTordeux2016": "s",
        "AnticipationVelocityModel": "D",
        "WarpDriverModel": "v",
        "SocialForceModel": "^",
        "GeneralizedCentrifugalForceModel": "P",
    }
    fig, axes = plt.subplots(3, 2, figsize=(9.5, 10), layout="constrained")
    panels = [
        ("flow", "Flow through the bottleneck, relative to dt = 0.0025 s (%)"),
        ("wall_clock", "Run time of one simulation (s)"),
        ("min_wall", "Smallest clearance to a wall (cm), below 0: overlap"),
        ("wall_overlaps", "Agent positions overlapping a wall (%)"),
        ("min_gap", "Smallest gap between agents (cm), below 0: overlap"),
        ("gap_overlaps", "Agent positions overlapping another agent (%)"),
    ]
    for ax, (key, title) in zip(axes.flat, panels):
        for name, by_dt in grouped.items():
            reference = values(by_dt[DTS[0]], "flow").mean()
            points = [
                (dt, panel_value(key, rows, reference))
                for dt, rows in sorted(by_dt.items())
            ]
            points = [(dt, p) for dt, p in points if p is not None]
            if not points:
                continue
            dts = [dt for dt, _ in points]
            means = [value[0] for _, value in points]
            spreads = [value[1] for _, value in points]
            ax.errorbar(
                dts,
                means,
                yerr=spreads if key == "flow" else None,
                color=colours[name],
                marker=markers[name],
                ms=4.5,
                lw=1.4,
                capsize=2,
                label=name.replace("Model", ""),
            )
        ax.set_xscale("log")
        ax.set_xticks(DTS)
        ax.set_xticklabels([f"{dt:g}" for dt in DTS], fontsize=8)
        ax.axvline(0.01, color="0.6", lw=0.8, ls=":")
        if key in ("min_wall", "min_gap", "flow"):
            ax.axhline(0, color="0.6", lw=0.8)
        if key == "wall_clock":
            ax.set_yscale("log")
        if key == "min_gap":
            clip_low_points(ax, -8)
        ax.set_xlabel("dt (s)", fontsize=9, color="dimgrey")
        style_axis(ax, title)
    axes[0, 0].text(
        0.0105,
        axes[0, 0].get_ylim()[1],
        " default",
        color="dimgrey",
        fontsize=8,
        va="top",
    )
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        ncol=6,
        loc="outside lower center",
        handlelength=1.5,
        columnspacing=1.0,
        frameon=True,
        facecolor="white",
        framealpha=0.8,
        edgecolor="lightgrey",
        labelcolor="dimgrey",
        fontsize=8,
    )
    fig.suptitle(
        "40 agents through a 1.2 m bottleneck, 5 seeds per point: results "
        "drift and overlaps appear as dt grows",
        x=0.01,
        ha="left",
        color=INK,
    )
    fig.savefig(HERE / "dt_sweep.png", dpi=150)
    plt.close(fig)


def figure_orbit():
    fig, axes = plt.subplots(1, 3, figsize=(9.5, 2.7), layout="constrained")
    for ax, dt in zip(axes, (0.01, 0.1, 0.5)):
        path, reached, distance, speed = orbit(dt)
        ax.plot(path[:, 1], path[:, 2], color=PATH, lw=1.2)
        ax.plot(1.0, 0.0, "o", color=INK, ms=4)
        ax.plot(0.0, 0.0, "x", color=ALERT, ms=8, mew=2)
        ax.set_xlim(-0.5, 1.15)
        ax.set_ylim(-0.3, 0.5)
        ax.set_aspect("equal")
        arrival = (
            f"reached after {reached:.1f} s" if reached else "never reached"
        )
        style_axis(ax, f"dt = {dt} s: {arrival}")
        ax.text(
            0.02,
            0.02,
            f"after 20 s: {100 * distance:.0f} cm off, {speed:.2f} m/s",
            transform=ax.transAxes,
            fontsize=8.5,
            color="dimgrey",
        )
        ax.grid(color="0.94", lw=0.8)
    fig.suptitle(
        "Social force model, agent steered to a point (x) at 1.34 m/s: "
        "with a large dt it jumps across the point",
        x=0.01,
        ha="left",
        color=INK,
    )
    caption(fig, "blue: path over 30 s     dot: start, moving upwards")
    fig.savefig(HERE / "orbit.png", dpi=150)
    plt.close(fig)


def figure_skipped_waypoint():
    fig, ax = plt.subplots(figsize=(8.5, 3.6), layout="constrained")
    ax.axhspan(10, 10.2, color="#f4c7c3", zorder=0)
    ax.text(5.1, 10.25, "waypoint, 0.2 m", color="dimgrey", fontsize=8.5)
    for dt, colour, marker in ((0.1, PATH, "o"), (0.3, ALERT, "s")):
        path, left, t = thin_waypoint(dt, duration=20.0)
        label = f"dt = {dt} s, step {1.2 * dt:.2f} m: " + (
            "passes" if left or path[-1, 1] > 11 else "stuck"
        )
        ax.plot(path[:, 0], path[:, 1], color=colour, lw=0.7, alpha=0.4)
        ax.plot(
            path[:, 0],
            path[:, 1],
            ls="none",
            marker=marker,
            ms=5,
            color=colour,
            mec="white",
            mew=0.6,
            label=label,
        )
    ax.set_ylim(8.8, 11.6)
    ax.set_xlim(5, 12)
    ax.set_xlabel("time (s)", fontsize=9, color="dimgrey")
    ax.set_ylabel("position x (m)", fontsize=9, color="dimgrey")
    style_axis(ax, "")
    ax.legend(
        frameon=True,
        facecolor="white",
        framealpha=0.8,
        edgecolor="lightgrey",
        labelcolor="dimgrey",
        fontsize=8.5,
        loc="lower right",
    )
    fig.suptitle(
        "A step longer than the waypoint is wide jumps over it: "
        "the agent never reaches it",
        x=0.01,
        ha="left",
        color=INK,
    )
    fig.savefig(HERE / "skipped_waypoint.png", dpi=150)
    plt.close(fig)


def main():
    plt.rcParams["font.family"] = "DejaVu Sans"
    if "--sweep" in sys.argv or not SWEEP_CSV.exists():
        print("Running the dt sweep")
        sweep()
    grouped = load_sweep()
    sweep_numbers(grouped)
    figure_sweep(grouped)
    parameter_bounds()
    orbit_numbers()
    figure_orbit()
    waypoint_numbers()
    figure_skipped_waypoint()


if __name__ == "__main__":
    main()
