# /// script
# requires-python = ">=3.11"
# dependencies = ["backports.zstd; python_version < '3.14'", "matplotlib", "numpy", "shapely"]
# ///
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Figures and numbers of the page model_parameters.rst.

Writes the figures next to this script and prints the numbers the page
quotes:
  neighbour_repulsion.png  overlaps, backward steps, flow and failed runs
                           against the strength of the neighbour repulsion
  wall_repulsion.png       wall overlaps, flow and failed runs against the
                           strength of the wall repulsion
  clogging.png             agents through a door over time, and where the
                           anticipation velocity model gets stuck
  ../../_static/model_parameters/*.mp4
                           short clips of the same effects (see CLIPS)
The sweeps take a few minutes on eight cores; their results are kept
in sweeps.csv and reused unless --sweep is given. The clips are written
when missing or with --clips; they need the ffmpeg program with libx264.
The scenario, the overlap measure and the stall definition follow the
script of the page time_step.rst. Each script keeps its own copy of these
helpers, so that it runs on its own with `uv run`.
jupedsim is not on PyPI in this version; put a build on the path, e.g.
    PYTHONPATH=build/stage uv run jupedsim.org/docs/understanding/model_parameters/make_figures.py
"""

import bisect
import csv
import json
import math
import sys
import textwrap
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import jupedsim as jps
import matplotlib.pyplot as plt
import numpy as np
import shapely
from matplotlib.animation import FFMpegWriter, FuncAnimation
from matplotlib.collections import LineCollection, PolyCollection
from shapely import affinity, box, unary_union

HERE = Path(__file__).parent
plt.style.use(
    Path(__file__).resolve().parents[3] / "theme" / "jupedsim.mplstyle"
)
SWEEPS_CSV = HERE / "sweeps.csv"
CLIP_DIR = HERE.parent.parent / "_static" / "model_parameters"
INK = "#2b2b2b"
ALERT = "C1"
PATH = "C0"
COLOURS = {
    "SocialForceModel": "C1",
    "GeneralizedCentrifugalForceModel": "C3",
    "CollisionFreeSpeedModel": "C0",
    "AnticipationVelocityModel": "C2",
}
MARKERS = {
    "SocialForceModel": "^",
    "GeneralizedCentrifugalForceModel": "P",
    "CollisionFreeSpeedModel": "o",
    "AnticipationVelocityModel": "D",
}
FACTORS = [0.1, 0.3, 1, 3, 10, 30]
WALL_FACTORS = [0, 0.1, 0.3, 1, 3, 10]
SEEDS = [1, 2, 3, 4, 5]
CLOG_SEEDS = list(range(1, 11))
STALL = 30.0  # no passage for this long, with agents left: the flow stopped


def room(width):
    """A 8 x 8 m room, a 2 m long door of the given width, a second room."""
    half = width / 2
    return unary_union(
        [box(0, 0, 8, 8), box(8, 4 - half, 10, 4 + half), box(10, 0, 14, 8)]
    )


# --- Models and the parameter that is varied ----------------------------------

# Defaults of the varied parameters, read from the model and its state.
SFM_STATE = jps.SocialForceModelState()
CFSM_STATE = jps.CollisionFreeSpeedModelState()
GCFM_NEIGHBOUR = 0.3  # default of GeneralizedCentrifugalForceModel
GCFM_WALL = 0.2  # default of GeneralizedCentrifugalForceModel


STATES = {
    "SocialForceModel": jps.SocialForceModelState,
    "GeneralizedCentrifugalForceModel": jps.GeneralizedCentrifugalForceModelState,
    "CollisionFreeSpeedModel": jps.CollisionFreeSpeedModelState,
    "AnticipationVelocityModel": jps.AnticipationVelocityModelState,
}
VARIED = {
    ("SocialForceModel", "neighbour"): "agent_scale",
    ("SocialForceModel", "wall"): "obstacle_scale",
    ("CollisionFreeSpeedModel", "neighbour"): "strength_neighbor_repulsion",
    ("CollisionFreeSpeedModel", "wall"): "strength_geometry_repulsion",
}


def setup(case):
    """Model object, state factory and agent radius (None: ellipses)."""
    name, parameter = case["model"], case.get("parameter", "")
    factor = case.get("factor", 1)
    state_class = STATES[name]
    overrides = dict(case.get("state", {}))
    key = VARIED.get((name, parameter))
    if key:
        overrides[key] = getattr(state_class(), key) * factor
    if name == "GeneralizedCentrifugalForceModel":
        strength = {
            "neighbour": {
                "strength_neighbor_repulsion": GCFM_NEIGHBOUR * factor
            },
            "wall": {"strength_wall_repulsion": GCFM_WALL * factor},
        }.get(parameter, {})
        model = jps.GeneralizedCentrifugalForceModel(**strength)
        return model, lambda: state_class(**overrides), None
    model = getattr(jps, name)()
    state = state_class(**overrides)
    return model, lambda: state_class(**overrides), state.radius


def build(case):
    """Simulation of the case: geometry, exit, route and agents."""
    model, state, radius = setup(case)
    geometry = room(case["width"])
    builder = jps.GeometryBuilder()
    region = builder.add_region(polygon=geometry, height=0.0)
    sim = jps.Simulation(
        model=model,
        geometry=builder.build(),
        dt=case.get("dt", 0.01),
        floorfield_options=jps.FloorfieldOptions(
            cell_size=case.get("cell_size", 0.2)
        ),
    )
    # The exit keeps clear of the far wall: the wall repulsion of the social
    # force model stops an agent about 0.5 m in front of a wall.
    exit_area = [(12.6, 0), (14, 0), (14, 8), (12.6, 8)]
    exit_ = sim.add_target(jps.Exit([(exit_area, region)]))
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
    starts = case.get("starts") or jps.distribute_by_number(
        polygon=box(0.4, 0.4, 7.4, 7.6),
        number_of_agents=case["agents"],
        distance_to_agents=case["spacing"],
        distance_to_polygon=0.45,
        seed=case["seed"],
    )
    for position in starts:
        sim.add_agent(region.at(*position), route=route, state=state())
    return sim, geometry, exit_, radius


# --- One run -------------------------------------------------------------------


def bodies(sim, radius):
    """Body outlines; for the generalized centrifugal force model an ellipse
    with the semi-axes a_min along and b(v) across the walking direction.
    b(v) is computed as in the model, without bounds: it falls below b_min
    for agents faster than their desired speed."""
    shapes = []
    for agent in sim.agents():
        x, y = agent.location.x, agent.location.y
        if radius is not None:
            shapes.append(shapely.Point(x, y).buffer(radius, 16))
            continue
        s = agent.state
        b = s.b_max - (s.b_max - s.b_min) * s.speed / s.desired_speed
        ellipse = affinity.scale(shapely.Point(0, 0).buffer(1, 16), s.a_min, b)
        angle = math.atan2(s.orientation[1], s.orientation[0])
        ellipse = affinity.rotate(ellipse, angle, use_radians=True)
        shapes.append(affinity.translate(ellipse, x, y))
    return shapes


def overlap_flags(shapes, geometry):
    """Per agent: does it overlap another agent, does it overlap a wall."""
    tree = shapely.STRtree(shapes)
    with_agent = []
    for i, shape in enumerate(shapes):
        others = (
            j for j in tree.query(shape, predicate="intersects") if j != i
        )
        with_agent.append(
            any(shape.intersection(shapes[j]).area > 1e-6 for j in others)
        )
    with_wall = [not geometry.contains(shape) for shape in shapes]
    return with_agent, with_wall


def count_overlaps(shapes, geometry):
    """Agents overlapping another agent, and agents overlapping a wall."""
    with_agent, with_wall = overlap_flags(shapes, geometry)
    return sum(with_agent), sum(with_wall)


def walking_direction(grid, directions, x, y):
    row = int((y - grid.origin[1]) // grid.cell_size)
    col = int((x - grid.origin[0]) // grid.cell_size)
    cell = directions[row, col]
    return cell if np.all(np.isfinite(cell)) and np.any(cell) else None


def bottleneck_run(case):
    """Agents leave a room through a door; aggregates of one run."""
    sim, geometry, exit_, radius = build(case)
    dt = sim.delta_time()

    grid = next(iter(sim.travel_times(exit_).values()))
    directions = np.asarray(grid.directions)
    sample_every = round(0.1 / dt)
    previous, passages = {}, {}
    steps = backward = samples = with_agent = with_wall = 0
    error, error_time = "", ""
    while sim.agent_count() > 0 and sim.elapsed_time() < case["max_time"]:
        try:
            sim.iterate()
        except jps.SimulationError as exception:
            error, error_time = str(exception), sim.elapsed_time()
            break
        ids, xyz, _ = sim.agent_locations()
        for agent_id, (x, y) in zip(ids, xyz[:, :2]):
            if x >= 9.0 and agent_id not in passages:
                passages[agent_id] = sim.elapsed_time()
            direction = None
            if agent_id in previous:
                direction = walking_direction(
                    grid, directions, *previous[agent_id]
                )
            if direction is not None:
                steps += 1
                along = np.dot((x, y) - previous[agent_id], direction) / dt
                backward += along < -0.1
            previous[agent_id] = np.array((x, y))
        if sim.iteration_count() % sample_every or not len(ids):
            continue
        shapes = bodies(sim, radius)
        hits = count_overlaps(shapes, geometry)
        with_agent += hits[0]
        with_wall += hits[1]
        samples += len(shapes)
    times = sorted(passages.values())
    stalled = (
        sim.agent_count() > 0
        and not error
        and sim.elapsed_time() - (times[-1] if times else 0) >= STALL
    )
    flow = (len(times) - 1) / (times[-1] - times[0]) if len(times) > 2 else ""
    result = {k: v for k, v in case.items()}
    result.update(
        through=len(times),
        flow=flow,
        backward=100 * backward / steps if steps else "",
        agent_overlap=100 * with_agent / samples if samples else "",
        wall_overlap=100 * with_wall / samples if samples else "",
        stalled=int(stalled),
        error=error,
        error_time=error_time,
        passages=json.dumps([round(t, 2) for t in times]),
    )
    return result


# --- Sweeps --------------------------------------------------------------------


def cases():
    common = {"width": 1.2, "agents": 30, "spacing": 1.0, "max_time": 90.0}
    for model in (
        "SocialForceModel",
        "GeneralizedCentrifugalForceModel",
        "CollisionFreeSpeedModel",
    ):
        for factor in FACTORS:
            for seed in SEEDS:
                yield dict(
                    common,
                    sweep="neighbour",
                    model=model,
                    parameter="neighbour",
                    factor=factor,
                    seed=seed,
                )
        for factor in WALL_FACTORS:
            for seed in SEEDS:
                yield dict(
                    common,
                    sweep="wall",
                    model=model,
                    parameter="wall",
                    factor=factor,
                    seed=seed,
                )
    crowd = {"agents": 80, "spacing": 0.5, "max_time": 150.0}
    for model in ("AnticipationVelocityModel", "CollisionFreeSpeedModel"):
        for width in (0.8, 1.2):
            for seed in CLOG_SEEDS:
                yield dict(
                    crowd,
                    sweep="clog",
                    model=model,
                    parameter="",
                    factor=1,
                    width=width,
                    seed=seed,
                )
    for time_gap in (0.3, 0.5, CFSM_STATE.time_gap):
        for seed in CLOG_SEEDS:
            yield dict(
                crowd,
                sweep="time_gap",
                model="CollisionFreeSpeedModel",
                parameter="",
                factor=1,
                width=1.2,
                seed=seed,
                time_gap=time_gap,
                state={"time_gap": time_gap},
            )
    # The collision-free speed model with the agent size and time gap that
    # Xu et al. (2021) used: radius 0.2 m, T = 0.3 s, a 0.8 m door.
    for seed in CLOG_SEEDS:
        yield dict(
            crowd,
            sweep="clog_xu",
            model="CollisionFreeSpeedModel",
            width=0.8,
            seed=seed,
            state={"radius": 0.2, "time_gap": 0.3},
        )
    for seed in SEEDS:
        yield dict(
            common,
            sweep="gcfm_b_max",
            model="GeneralizedCentrifugalForceModel",
            seed=seed,
            state={"b_max": 0.2},
        )
    avm_time_gap = jps.AnticipationVelocityModelState().time_gap
    for time_gap in (0.3, avm_time_gap):
        for seed in range(1, 21):
            yield dict(
                crowd,
                sweep="avm_time_gap",
                model="AnticipationVelocityModel",
                width=1.2,
                seed=seed,
                time_gap=time_gap,
                state={"time_gap": time_gap},
            )


def sweep():
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(bottleneck_run, cases()))
    fields = sorted({key for row in rows for key in row})
    with open(SWEEPS_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def load():
    with open(SWEEPS_CSV) as f:
        return list(csv.DictReader(f))


def same(stored, wanted):
    if isinstance(wanted, str):
        return stored == wanted
    return stored != "" and math.isclose(float(stored), wanted)


def select(rows, **where):
    return [r for r in rows if all(same(r[k], v) for k, v in where.items())]


def numbers(rows, key):
    return np.array([float(r[key]) for r in rows if r[key] != ""])


# --- Numbers -------------------------------------------------------------------


def sweep_numbers(rows, sweep, factors):
    print(f"{sweep} repulsion, 30 agents, 1.2 m door, mean over seeds")
    for model in COLOURS:
        model_rows = select(rows, sweep=sweep, model=model)
        if not model_rows:
            continue
        print(f"  {model}")
        for factor in factors:
            runs = select(model_rows, factor=float(factor))
            errors = [r for r in runs if r["error"]]
            times = numbers(errors, "error_time")
            failed = (
                f", failed {len(errors)}/{len(runs)} after {times.mean():.2f} s"
                if errors
                else ""
            )
            print(
                f"    x{factor:<4}: through {numbers(runs, 'through').mean():.0f}/30, "
                f"flow {numbers(runs, 'flow').mean():.2f} /s, "
                f"overlap agents {numbers(runs, 'agent_overlap').mean():.1f} %, "
                f"walls {numbers(runs, 'wall_overlap').mean():.2f} %, "
                f"backward {numbers(runs, 'backward').mean():.1f} %{failed}"
            )


def clog_numbers(rows):
    print(f"Clogging, 80 agents, stalled: no passage in the last {STALL:.0f} s")
    for model in ("AnticipationVelocityModel", "CollisionFreeSpeedModel"):
        for width in (0.8, 1.2):
            runs = select(rows, sweep="clog", model=model, width=width)
            print(
                f"  {model} door {width} m: stalled "
                f"{sum(int(r['stalled']) for r in runs)}/{len(runs)}, through "
                f"{numbers(runs, 'through').min():.0f} to "
                f"{numbers(runs, 'through').max():.0f} of 80, flow "
                f"{numbers(runs, 'flow').mean():.2f} /s"
            )
    runs = select(rows, sweep="clog_xu")
    print(
        "CollisionFreeSpeedModel, radius 0.2 m, T = 0.3 s, 0.8 m door: stalled "
        f"{sum(int(r['stalled']) for r in runs)}/{len(runs)}, through "
        f"{numbers(runs, 'through').mean():.0f} of 80 on average"
    )
    for time_gap in sorted(
        {float(r["time_gap"]) for r in select(rows, sweep="avm_time_gap")}
    ):
        runs = select(rows, sweep="avm_time_gap", time_gap=time_gap)
        print(
            f"AnticipationVelocityModel, T = {time_gap} s, 1.2 m door: stalled "
            f"{sum(int(r['stalled']) for r in runs)}/{len(runs)}"
        )
    runs = select(rows, sweep="gcfm_b_max")
    print(
        "GeneralizedCentrifugalForceModel, b_max 0.2 m, 30 agents, 1.2 m door: "
        f"overlap agents {numbers(runs, 'agent_overlap').mean():.1f} %, "
        f"flow {numbers(runs, 'flow').mean():.2f} /s"
    )
    print("CollisionFreeSpeedModel, 1.2 m door, flow against time_gap")
    for time_gap in sorted(
        {float(r["time_gap"]) for r in select(rows, sweep="time_gap")}
    ):
        flow = numbers(
            select(rows, sweep="time_gap", time_gap=time_gap), "flow"
        )
        print(f"  T = {time_gap} s: {flow.mean():.2f} ± {flow.std():.2f} /s")


def corner_push(width, scale):
    """Largest backward push of the two door corners on an agent walking
    along the middle of the door (social force model, wall term only)."""
    x = np.linspace(0.001, 1.5, 3000)
    distance = np.hypot(x, width / 2)
    force = scale * np.exp(
        (SFM_STATE.radius - distance) / SFM_STATE.force_distance
    )
    return (2 * force * x / distance).max()


def single_agent_passes(width, factor, model="SocialForceModel", cell_size=0.2):
    case = dict(
        model=model,
        parameter="wall",
        factor=factor,
        width=width,
        cell_size=cell_size,
        starts=[(6.0, 4.0)],
    )
    sim = build(case)[0]
    while sim.agent_count() and sim.elapsed_time() < 30:
        sim.iterate()
    return sim.agent_count() == 0


def overlapping_start(case):
    """Time of the error, if any, and the highest speed reached before."""
    sim = build(case)[0]
    fastest = 0.0
    try:
        while sim.elapsed_time() < 5:
            sim.iterate()
            speeds = [np.hypot(*a.state.velocity) for a in sim.agents()]
            fastest = max(fastest, *speeds)
    except jps.SimulationError:
        return sim.elapsed_time(), fastest
    return None, fastest


def overlapping_start_numbers():
    print("Social force model, 80 agents placed 0.5 m apart, 1.2 m door")
    for label, extra in (
        ("defaults, dt 0.01 s", {}),
        ("defaults, dt 0.005 s", {"dt": 0.005}),
        ("radius 0.26 m, dt 0.01 s", {"state": {"radius": 0.26}}),
    ):
        results = [
            overlapping_start(
                dict(
                    CROWD,
                    model="SocialForceModel",
                    width=1.2,
                    **extra,
                    seed=seed,
                )
            )
            for seed in SEEDS
        ]
        stopped = [t for t, _ in results if t is not None]
        fastest = max(v for _, v in results)
        print(
            f"  {label}: stopped {len(stopped)}/{len(results)}"
            + (
                f" after {min(stopped):.2f} to {max(stopped):.2f} s"
                if stopped
                else ""
            )
            + f", fastest agent {fastest:.0f} m/s"
        )


def door_numbers():
    s = SFM_STATE
    drive = s.mass * s.desired_speed / s.reaction_time
    stop = s.radius + s.force_distance * math.log(s.obstacle_scale / drive)
    print(
        f"Social force model, one agent: driving force {drive:.0f} N, "
        f"stops {stop:.2f} m (centre) in front of a wall"
    )
    widths = np.linspace(0.6, 1.6, 1001)
    for factor, tested in ((1, (0.88, 0.90)), (3, (1.04, 1.08))):
        scale = s.obstacle_scale * factor
        critical = widths[
            np.argmax([corner_push(w, scale) < drive for w in widths])
        ]
        runs = ", ".join(
            f"{w} m {'passes' if single_agent_passes(w, factor) else 'stuck'}"
            for w in tested
        )
        print(
            f"  obstacle_scale {factor}x: corners stop it below {critical:.2f} m "
            f"(estimate); simulated: {runs}"
        )
    # The default floor field closes doors narrower than two cells, so the
    # door width the agent itself needs is found on a finer grid.
    widths = np.round(np.arange(0.25, 0.50, 0.01), 2)
    narrowest = next(
        w
        for w in widths
        if single_agent_passes(
            w, 1, model="CollisionFreeSpeedModel", cell_size=0.05
        )
    )
    print(
        f"Collision-free speed model, one agent, defaults (body "
        f"{2 * CFSM_STATE.radius:.2f} m): narrowest door it passes "
        f"{narrowest} m (cell_size 0.05 m)"
    )


# --- Drawing -------------------------------------------------------------------


def style_axis(ax, title):
    ax.set_title(title)
    ax.tick_params(length=0)
    ax.grid(axis="y")


def legend(fig, ax, columns=4):
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        ncol=min(len(labels), columns),
        loc="outside lower center",
        fontsize=8.5,
    )


def factor_axis(ax, factors):
    ax.set_xscale("symlog", linthresh=0.1)
    ax.set_xticks(factors)
    ax.set_xticklabels([f"{f:g}×" for f in factors], fontsize=8)
    ax.axvline(1, color="0.6", lw=0.8, ls=":")
    ax.set_xlabel("strength relative to the default")


def plot_against_factor(ax, rows, sweep, key, factors, statistic):
    for model in COLOURS:
        model_rows = select(rows, sweep=sweep, model=model)
        if not model_rows:
            continue
        points = []
        for factor in factors:
            value = statistic(select(model_rows, factor=float(factor)), key)
            if value is not None:
                points.append((factor, value))
        if not points:
            continue
        x, y = zip(*points)
        ax.plot(
            x,
            y,
            color=COLOURS[model],
            marker=MARKERS[model],
            ms=5,
            lw=1.4,
            label=model.replace("Model", ""),
        )


def mean_of(runs, key):
    values = numbers([r for r in runs if not r["error"]], key)
    return values.mean() if len(values) else None


def failed_share(runs, key):
    return (
        100 * sum(bool(r["error"]) for r in runs) / len(runs) if runs else None
    )


def figure_factor_sweep(rows, sweep, factors, panels, title, filename):
    fig, axes = plt.subplots(
        1, len(panels), figsize=(3.3 * len(panels), 3.6), layout="constrained"
    )
    for ax, (key, statistic, label) in zip(axes, panels):
        plot_against_factor(ax, rows, sweep, key, factors, statistic)
        factor_axis(ax, factors)
        style_axis(ax, label)
    legend(fig, axes[0])
    fig.suptitle(title, x=0.01, ha="left", color=INK)
    fig.savefig(HERE / filename)
    plt.close(fig)


def figure_clogging(rows):
    fig, (ax_curve, ax_snap) = plt.subplots(
        1,
        2,
        figsize=(9.5, 3.9),
        layout="constrained",
        gridspec_kw={"width_ratios": [1.4, 1]},
    )
    styles = {0.8: "-", 1.2: "--"}
    for model in ("AnticipationVelocityModel", "CollisionFreeSpeedModel"):
        for width in (0.8, 1.2):
            for i, run in enumerate(
                select(rows, sweep="clog", model=model, width=width)
            ):
                times = json.loads(run["passages"])
                counts = list(range(len(times) + 1))
                if len(times) < int(run["agents"]):
                    times.append(float(run["max_time"]))
                    counts.append(counts[-1])
                ax_curve.step(
                    [0, *times],
                    counts,
                    where="post",
                    color=COLOURS[model],
                    ls=styles[width],
                    lw=1,
                    alpha=0.6,
                    label=f"{model.replace('Model', '')}, {width} m door"
                    if i == 0
                    else None,
                )
    ax_curve.set_xlabel("time (s)")
    ax_curve.set_xlim(0, 150)
    style_axis(ax_curve, "Agents through the door, 10 runs each")
    legend(fig, ax_curve, columns=2)
    draw_stuck_agents(ax_snap)
    fig.suptitle(
        "The anticipation velocity model stops at narrow doors: "
        "agents block each other in front of it",
        x=0.01,
        ha="left",
        color=INK,
    )
    fig.savefig(HERE / "clogging.png")
    plt.close(fig)


def draw_stuck_agents(ax):
    """Positions after 150 s of the first run with the 0.8 m door."""
    case = {
        "model": "AnticipationVelocityModel",
        "parameter": "",
        "factor": 1,
        "width": 0.8,
        "agents": 80,
        "spacing": 0.5,
        "seed": 1,
    }
    sim, geometry, _, radius = build(case)
    while sim.elapsed_time() < 150 and sim.agent_count():
        sim.iterate()
    ax.fill(*geometry.exterior.xy, color="0.97", zorder=0)
    ax.plot(*geometry.exterior.xy, color=INK, lw=1)
    speeds = []
    for agent in sim.agents():
        x, y = agent.location.x, agent.location.y
        speeds.append(np.hypot(*agent.state.velocity))
        ax.add_patch(
            plt.Circle((x, y), radius, fc="#c9ced6", ec="white", lw=0.6)
        )
    buffer = jps.AnticipationVelocityModelState().wall_buffer_distance
    for y in (4 - 0.4 + buffer, 4 + 0.4 - buffer):
        ax.plot([8, 10], [y, y], color=ALERT, lw=0.8, ls="--")
    ax.set_xlim(5.5, 10.4)
    ax.set_ylim(1.8, 6.2)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_title(
        f"0.8 m door after 150 s: {sim.agent_count()} agents left,\n"
        f"fastest at {max(speeds) * 100:.0f} cm/s"
    )
    ax.text(
        10.08,
        4,
        "wall buffer",
        color=ALERT,
        fontsize=8,
        ha="left",
        va="center",
        rotation=90,
    )


# --- Clips ---------------------------------------------------------------------

FPS = 20
AGENT = "#9aa3ae"
SCENE = {"width": 1.2, "agents": 30, "spacing": 1.0, "seed": 1}
CROWD = {"agents": 80, "spacing": 0.5, "seed": 1}
WHOLE = ((0, 14), (0, 8))
DOOR = ((4.5, 11.5), (1.5, 6.5))
# file, title, simulated seconds, speed-up, view, panels (label, case)
CLIPS = [
    (
        "duality.mp4",
        "Social force model: weak neighbour repulsion lets agents overlap",
        30,
        2,
        WHOLE,
        [
            (
                "agent_scale 0.1×",
                dict(
                    SCENE,
                    model="SocialForceModel",
                    parameter="neighbour",
                    factor=0.1,
                ),
            ),
            (
                "default",
                dict(
                    SCENE,
                    model="SocialForceModel",
                    parameter="neighbour",
                    factor=1,
                ),
            ),
        ],
    ),
    (
        "strong_repulsion.mp4",
        "Generalized centrifugal force model, neighbour repulsion 10×: "
        "agents are pushed into the walls",
        2,
        0.2,
        WHOLE,
        [
            (
                "strength_neighbor_repulsion 10×",
                dict(
                    SCENE,
                    model="GeneralizedCentrifugalForceModel",
                    parameter="neighbour",
                    factor=10,
                ),
            )
        ],
    ),
    (
        "sfm_overlapping_start.mp4",
        "Social force model with its default parameters, 80 agents placed "
        "0.5 m apart: their bodies (radius 0.3 m) overlap at the start",
        1,
        0.1,
        WHOLE,
        [
            (
                "dt = 0.01 s (default)",
                dict(CROWD, model="SocialForceModel", width=1.2),
            ),
            (
                "dt = 0.005 s",
                dict(CROWD, model="SocialForceModel", width=1.2, dt=0.005),
            ),
        ],
    ),
    (
        "no_wall_repulsion.mp4",
        "Collision-free speed model without wall repulsion: "
        "agents walk into the walls",
        10,
        0.5,
        WHOLE,
        [
            (
                "strength_geometry_repulsion 0",
                dict(
                    SCENE,
                    model="CollisionFreeSpeedModel",
                    parameter="wall",
                    factor=0,
                ),
            )
        ],
    ),
    (
        "clogging.mp4",
        "80 agents, 0.8 m door: the anticipation velocity model clogs",
        150,
        10,
        WHOLE,
        [
            (
                "anticipation velocity",
                dict(CROWD, model="AnticipationVelocityModel", width=0.8),
            ),
            (
                "collision-free speed",
                dict(CROWD, model="CollisionFreeSpeedModel", width=0.8),
            ),
        ],
    ),
    (
        "door_corners.mp4",
        "Social force model, one agent, 1 m door: "
        "the corners push back as hard as it walks",
        20,
        2,
        DOOR,
        [
            (
                "default",
                dict(
                    model="SocialForceModel",
                    parameter="wall",
                    factor=1,
                    width=1.0,
                    starts=[(6.0, 4.0)],
                ),
            ),
            (
                "obstacle_scale 3×",
                dict(
                    model="SocialForceModel",
                    parameter="wall",
                    factor=3,
                    width=1.0,
                    starts=[(6.0, 4.0)],
                ),
            ),
        ],
    ),
]


FAST = 3.0  # m/s; agents faster than this get a line to their next position


def velocity(state):
    if hasattr(state, "velocity"):
        return np.asarray(state.velocity)
    if hasattr(state, "speed"):
        return np.asarray(state.orientation) * state.speed
    return None


def frame(sim, geometry, radius):
    """Time, body outlines, overlap flags, the step ahead of fast agents
    (velocity times dt) and the highest speed."""
    shapes = bodies(sim, radius)
    flags = overlap_flags(shapes, geometry) if shapes else ([], [])
    outlines = [np.asarray(shape.exterior.coords) for shape in shapes]
    steps, fastest = [], 0.0
    for agent in sim.agents():
        v = velocity(agent.state)
        if v is None:
            continue
        speed = float(np.hypot(*v))
        fastest = max(fastest, speed)
        if speed > FAST:
            start = np.array((agent.location.x, agent.location.y))
            steps.append([start, start + v * sim.delta_time()])
    hit = [a or w for a, w in zip(*flags)]
    return sim.elapsed_time(), outlines, hit, steps, fastest


def record(case, duration, every):
    """Frames of one run, every given number of steps; the error, if any."""
    sim, geometry, exit_, radius = build(case)
    frames, error = [frame(sim, geometry, radius)], ""
    while sim.elapsed_time() < duration and sim.agent_count():
        try:
            sim.iterate()
        except jps.SimulationError as exception:
            error = str(exception).split(": ")[-1]
            break
        if sim.iteration_count() % every == 0:
            frames.append(frame(sim, geometry, radius))
    frames.append(frame(sim, geometry, radius))
    return geometry, frames, error


def write_clip(filename, title, duration, speed, view, panels):
    frame_time = speed / FPS  # simulated seconds per video frame
    runs = []
    for label, case in panels:
        every = max(1, round(frame_time / case.get("dt", 0.01)))
        runs.append((label, *record(case, duration, every)))
    fig, axes = plt.subplots(
        1,
        len(runs),
        figsize=(4.8 * len(runs), 3.2),
        layout="constrained",
        squeeze=False,
    )
    collections, stamps = [], []
    for ax, (label, geometry, frames, error) in zip(axes[0], runs):
        ax.fill(*geometry.exterior.xy, color="0.97", zorder=0)
        ax.plot(*geometry.exterior.xy, color=INK, lw=1)
        ax.fill([12.6, 14, 14, 12.6], [0, 0, 8, 8], color="#cfe3c4", zorder=0)
        ax.set_xlim(*view[0])
        ax.set_ylim(*view[1])
        ax.set_aspect("equal")
        ax.set_axis_off()
        collection = PolyCollection([], lw=0.6)
        ax.add_collection(collection)
        lines = LineCollection([], color=INK, lw=1.2, zorder=3)
        ax.add_collection(lines)
        collections.append((collection, lines))
        stamps.append(ax.set_title(label, fontsize=9))
    note = (
        "red: overlapping another agent or a wall; black line: next step of "
        f"an agent faster than {FAST:g} m/s; {speed:g}× real time"
    )
    fig.suptitle(
        textwrap.fill(title, 55 * len(runs)) + "\n" + note,
        x=0.01,
        ha="left",
        fontsize=9.5,
        color=INK,
    )

    def update(i):
        for collection, stamp, (label, _, frames, error) in zip(
            collections, stamps, runs
        ):
            times = [f[0] for f in frames]
            shown = bisect.bisect_right(times, i * frame_time + 1e-9) - 1
            time, outlines, hit, steps, fastest = frames[shown]
            collection, lines = collection
            lines.set_segments(steps)
            collection.set_verts(outlines)
            collection.set_facecolor([ALERT if h else AGENT for h in hit])
            collection.set_edgecolor(["#7a1a10" if h else "white" for h in hit])
            text = f"{label}   t = {time:5.2f} s"
            if fastest > FAST:
                text += f"   fastest {fastest:.0f} m/s"
            if error and shown == len(frames) - 1:
                text += f"\nrun stopped: {error}"
            stamp.set_text(text)
        return stamps

    end = max(frames[-1][0] for _, _, frames, _ in runs)
    length = math.ceil(end / frame_time) + 1 + 2 * FPS
    writer = FFMpegWriter(
        fps=FPS,
        codec="libx264",
        extra_args=[
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "28",
            "-movflags",
            "+faststart",
        ],
    )
    FuncAnimation(fig, update, frames=length).save(
        CLIP_DIR / filename, writer=writer, dpi=110
    )
    plt.close(fig)


def main():
    if "--sweep" in sys.argv or not SWEEPS_CSV.exists():
        print("Running the sweeps")
        sweep()
    rows = load()
    sweep_numbers(rows, "neighbour", FACTORS)
    sweep_numbers(rows, "wall", WALL_FACTORS)
    clog_numbers(rows)
    door_numbers()
    overlapping_start_numbers()
    figure_factor_sweep(
        rows,
        "neighbour",
        FACTORS,
        [
            ("agent_overlap", mean_of, "Agents overlapping another one (%)"),
            ("backward", mean_of, "Steps against the walking direction (%)"),
            ("flow", mean_of, "Flow through the door (1/s)"),
            ("error", failed_share, "Runs stopped by an error (%)"),
        ],
        "30 agents through a 1.2 m door: weak neighbour repulsion lets agents "
        "overlap, strong repulsion slows them down and breaks the run",
        "neighbour_repulsion.png",
    )
    figure_factor_sweep(
        rows,
        "wall",
        WALL_FACTORS,
        [
            ("wall_overlap", mean_of, "Agents overlapping a wall (%)"),
            ("flow", mean_of, "Flow through the door (1/s)"),
            ("error", failed_share, "Runs stopped by an error (%)"),
        ],
        "The same with the wall repulsion: without it agents leave the area, "
        "with too much of it the door gets narrower",
        "wall_repulsion.png",
    )
    figure_clogging(rows)
    CLIP_DIR.mkdir(exist_ok=True)
    for clip in CLIPS:
        if "--clips" in sys.argv or not (CLIP_DIR / clip[0]).exists():
            print("Writing", clip[0])
            write_clip(*clip)


if __name__ == "__main__":
    main()
