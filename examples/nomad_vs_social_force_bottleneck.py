# SPDX-License-Identifier: LGPL-3.0-or-later

"""Compare NOMAD with the social force model in a bottleneck.

Agents start in an 8 m x 8 m room and leave through a 2 m long bottleneck of
width ``w`` into a free area with an exit. Both models run with the same
initial positions, preferred speed 1.34 m/s, radius 0.25 m, relaxation time
0.5 s and dt = 0.01 s:

- ``nomad``: the community model ``jupedsim.models.nomad`` (Python),
- ``sfm``: JuPedSim's built-in social force model (C++, Helbing et al. 2000).

The flow J is measured at the middle of the bottleneck, between the 10th
and the (N-10)th crossing. The script also records the deepest overlap of
two agents and the run time, and writes ``results.csv`` and figures to the
output directory.

Usage:

    python nomad_vs_social_force_bottleneck.py --out bottleneck_results
"""

import argparse
import csv
import pathlib
import time
from concurrent.futures import ProcessPoolExecutor

import jupedsim as jps
import matplotlib.pyplot as plt
import numpy as np
import shapely
from jupedsim.models.nomad import NomadModel, NomadState

ROOM = 8.0
LENGTH = 2.0
MEASURE_X = ROOM + LENGTH / 2.0
RADIUS = 0.25
SPEED = 1.34
TAU = 0.5
DT = 0.01
SAMPLE_EVERY = 10  # steps, 0.1 s


def geometry(width):
    low, high = ROOM / 2 - width / 2, ROOM / 2 + width / 2
    return shapely.union_all(
        [
            shapely.box(0, 0, ROOM, ROOM),
            shapely.box(ROOM, low, ROOM + LENGTH, high),
            shapely.box(ROOM + LENGTH, 0, ROOM + LENGTH + 4, ROOM),
        ]
    )


def start_positions(n_agents, seed):
    area = shapely.box(0.3, 0.3, ROOM - 0.5, ROOM - 0.3)
    return jps.distribute_by_number(
        polygon=area,
        number_of_agents=n_agents,
        distance_to_agents=0.55,
        distance_to_polygon=0.3,
        seed=seed,
    )


def make_model(name, seed):
    if name == "nomad":
        return NomadModel(seed=seed), lambda: NomadState(
            radius=RADIUS, pref_speed=SPEED, tau=TAU
        )
    return jps.SocialForceModel(), lambda: jps.SocialForceModelState(
        radius=RADIUS, desired_speed=SPEED, reaction_time=TAU
    )


def max_overlap(xy):
    if len(xy) < 2:
        return 0.0
    diff = xy[:, None, :] - xy[None, :, :]
    dist = np.sqrt((diff**2).sum(axis=-1))
    np.fill_diagonal(dist, np.inf)
    return max(0.0, 2 * RADIUS - dist.min())


def run(job):
    name, width, n_agents, seed, max_time = job
    builder = jps.GeometryBuilder()
    region = builder.add_region(polygon=geometry(width), height=0.0)
    model, make_state = make_model(name, seed)
    sim = jps.Simulation(model=model, geometry=builder.build(), dt=DT)
    exit_area = shapely.box(ROOM + LENGTH + 3.5, 0, ROOM + LENGTH + 4, ROOM)
    exit_id = sim.add_target(jps.Exit([(exit_area, region)]))
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_id)])
    for xy in start_positions(n_agents, seed):
        sim.add_agent(region.at(*xy), route=route, state=make_state())

    prev_x, crossings, overlap = {}, [], 0.0
    t0 = time.perf_counter()
    while sim.agent_count() > 0 and sim.elapsed_time() < max_time:
        sim.iterate(SAMPLE_EVERY)
        xy = []
        for agent in sim.agents():
            x, y = agent.location.xy
            xy.append((x, y))
            if prev_x.get(agent.id, -np.inf) < MEASURE_X <= x:
                crossings.append(sim.elapsed_time())
            prev_x[agent.id] = x
        overlap = max(overlap, max_overlap(np.array(xy)))
    wall_time = time.perf_counter() - t0

    crossings = np.sort(crossings)
    flow = np.nan
    if len(crossings) > 20:
        first, last = crossings[10], crossings[-11]
        flow = (len(crossings) - 21) / (last - first)
    return {
        "model": name,
        "width": width,
        "seed": seed,
        "agents": n_agents,
        "passed": len(crossings),
        "evac_time": crossings[-1] if len(crossings) else np.nan,
        "flow": flow,
        "max_overlap": overlap,
        "wall_time": wall_time,
        "crossings": " ".join(f"{t:.2f}" for t in crossings),
    }


def plot(rows, out):
    style = (
        pathlib.Path(__file__).resolve().parents[1]
        / "jupedsim.org/theme/jupedsim.mplstyle"
    )
    if style.exists():
        plt.style.use(style)
    models = {"nomad": "NOMAD (Python)", "sfm": "Social force (C++)"}
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), layout="constrained")
    for key, label in models.items():
        sel = [r for r in rows if r["model"] == key]
        widths = sorted({r["width"] for r in sel})
        for ax, field in zip(axes[:2], ("flow", "specific")):
            mean, std = [], []
            for w in widths:
                values = np.array(
                    [r["flow"] for r in sel if r["width"] == w], dtype=float
                )
                if field == "specific":
                    values = values / w
                mean.append(np.nanmean(values))
                std.append(np.nanstd(values))
            ax.errorbar(widths, mean, yerr=std, marker="o", label=label)
        ref = [
            r for r in sel if r["width"] == 1.2 and r["seed"] == sel[0]["seed"]
        ]
        if ref:
            t = np.array(ref[0]["crossings"].split(), dtype=float)
            axes[2].step(t, np.arange(1, len(t) + 1), where="post", label=label)
    axes[0].set(xlabel="Bottleneck width w / m", ylabel="Flow J / (1/s)")
    axes[1].set(
        xlabel="Bottleneck width w / m", ylabel="Specific flow J/w / (1/(m s))"
    )
    axes[2].set(xlabel="Time t / s", ylabel="Agents passed", title="w = 1.2 m")
    axes[0].legend()
    fig.savefig(out / "bottleneck_flow.png", dpi=150)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--out", type=pathlib.Path, default="bottleneck_results"
    )
    parser.add_argument(
        "--widths",
        type=float,
        nargs="+",
        default=[0.8, 1.0, 1.2, 1.6, 2.0, 2.4],
    )
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--agents", type=int, default=100)
    parser.add_argument("--max-time", type=float, default=300.0)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    jobs = [
        (name, w, args.agents, seed, args.max_time)
        for name in ("nomad", "sfm")
        for w in args.widths
        for seed in args.seeds
    ]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(run, jobs))

    with open(args.out / "results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for r in rows:
        print(
            f"{r['model']:5s} w={r['width']:.1f} seed={r['seed']} "
            f"passed={r['passed']:3d} J={r['flow']:.2f} 1/s "
            f"T={r['evac_time']:.1f} s overlap={r['max_overlap']:.3f} m "
            f"run={r['wall_time']:.1f} s"
        )
    plot(rows, args.out)


if __name__ == "__main__":
    main()
