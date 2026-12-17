# /// script
# requires-python = ">=3.11"
# dependencies = ["backports.zstd; python_version < '3.14'", "matplotlib", "numpy", "shapely"]
# ///
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Figures and numbers of the page floor_field_pitfalls.rst.

Writes the figures next to this script and prints the numbers the page
quotes:
  narrow_corridor_cells.png      a 0.35 m corridor, open and 1 cm higher closed
  slanted_corridor_cells.png     a 0.5 m corridor at 45 degrees, open and closed
  center_line.png                field direction and agents in a 1 m corridor
  agents_in_closed_corridor.png  how agents get into a closed corridor
jupedsim is not on PyPI in this version; put a build on the path, e.g.
    PYTHONPATH=build/stage uv run jupedsim.org/docs/understanding/floor_field_pitfalls/make_figures.py
"""

import math
import re
import time
from pathlib import Path
from types import SimpleNamespace

import jupedsim as jps
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Rectangle
from shapely import affinity, box, unary_union

HERE = Path(__file__).parent
plt.style.use(
    Path(__file__).resolve().parents[3] / "theme" / "jupedsim.mplstyle"
)
EXIT = [(24.6, 0), (25, 0), (25, 10), (24.6, 10)]
NARROW = 0.35
# Agents of the collision-free speed model that have to fit into the narrow
# corridor. With the default wall repulsion, a single agent stops in front of a
# passage narrower than its body plus about 0.13 m, so they keep a shorter range.
CFSM_STATE = dict(radius=0.15, range_geometry_repulsion=0.021)
INK = "#2b2b2b"
ARROW = "C5"
CLOSED = "#f4c7c3"
AGENT = "#c9ced6"
ALERT = "C1"
PATH = "C0"


# --- Scenarios ---------------------------------------------------------------


def simulation(
    polygon,
    exit_area=EXIT,
    cell_size=0.2,
    wall_influence_radius=0.3,
    model=None,
):
    """A simulation of one region with an exit; fails if a cell is unreachable."""
    builder = jps.GeometryBuilder()
    region = builder.add_region(polygon=polygon, height=0.0)
    sim = jps.Simulation(
        model=model or jps.CollisionFreeSpeedModel(),
        geometry=builder.build(),
        dt=0.01,
        floorfield_options=jps.FloorfieldOptions(
            cell_size=cell_size, wall_influence_radius=wall_influence_radius
        ),
    )
    exit_ = sim.add_target(jps.Exit([(exit_area, region)]))
    return sim, region, exit_


def is_open(polygon, exit_area=EXIT, cell_size=0.2):
    try:
        simulation(polygon, exit_area, cell_size)
    except jps.SimulationError:
        return False
    return True


def two_corridors(y_low, wide=True):
    """Two rooms joined by a 0.35 m corridor from y_low and a 2 m corridor."""
    parts = [
        box(0, 0, 10, 10),
        box(15, 0, 25, 10),
        box(10, y_low, 15, y_low + NARROW),
    ]
    if wide:
        parts.append(box(10, 1, 15, 3))
    return unary_union(parts)


def slanted_corridor(width, angle, dy):
    """Two rooms joined only by an 8 m corridor at `angle` degrees."""
    a = math.radians(angle)
    length = 8.0
    corridor = affinity.rotate(
        box(-2, -width / 2, length + 2, width / 2), angle, origin=(0, 0)
    )
    corridor = affinity.translate(corridor, 10, 2 + dy)
    tip_x = 10 + length * math.cos(a)
    tip_y = 2 + dy + length * math.sin(a)
    right = box(tip_x, tip_y - 3, tip_x + 6, tip_y + 3)
    polygon = unary_union([box(0, -2, 10, 4), corridor, right])
    exit_area = [
        (tip_x + 5.6, tip_y - 3),
        (tip_x + 6, tip_y - 3),
        (tip_x + 6, tip_y + 3),
        (tip_x + 5.6, tip_y + 3),
    ]
    return polygon, exit_area


def door(width, y_low):
    """Two rooms separated by a 0.1 m wall with one door."""
    return unary_union(
        [
            box(0, 0, 10, 10),
            box(10, y_low, 10.1, y_low + width),
            box(10.1, 0, 25, 10),
        ]
    )


def bottleneck():
    """A room, a 1 m wide and 5 m long corridor, and a room with the exit."""
    polygon = unary_union(
        [box(0, 0, 10, 10), box(10, 4.5, 15, 5.5), box(15, 0, 20, 10)]
    )
    return polygon, [(19.6, 0), (20, 0), (20, 10), (19.6, 10)]


def failure_position(error):
    x, y = re.search(r"\(([-\d.e]+), ([-\d.e]+)\)", str(error)).groups()
    return float(x), float(y)


def steered_into_closed_corridor():
    """Path of an agent steered into the closed corridor and put on a route."""
    sim, region, exit_ = simulation(two_corridors(7.01))
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
    y = 7.01 + NARROW / 2
    agent = sim.add_agent(
        region.at(8, y),
        steer_to=region.at(20, y),
        state=jps.CollisionFreeSpeedModelState(**CFSM_STATE),
    )
    path = [(agent.location.x, agent.location.y)]
    while agent.location.x <= 12.5:
        if sim.elapsed_time() > 30:
            raise RuntimeError("the agent did not walk into the corridor")
        sim.iterate()
        path.append((agent.location.x, agent.location.y))
    agent.reroute(route=route)
    errors = []
    for _ in range(2):
        try:
            sim.iterate()
        except jps.SimulationError as error:
            errors.append(error)
    agent.reroute(steer_to=region.at(20, y))
    sim.iterate()
    return np.array(path), errors


MOUTH = [(9.0, 6.6), (9.9, 6.6), (9.9, 7.7), (9.0, 7.7)]
BEFORE_MOUTH = [(7.6, 6.6), (8.5, 6.6), (8.5, 7.7), (7.6, 7.7)]


def crowd_at_closed_corridor(model, state, waypoint):
    """150 agents led to a waypoint near the closed corridor, until it fails."""
    sim, region, exit_ = simulation(two_corridors(7.01), model=model)
    mouth = sim.add_target(jps.Waypoint([(waypoint, region)]))
    route = sim.add_route(
        [
            jps.FixedTransition(jps.AGENT_LOCATION, mouth),
            jps.FixedTransition(mouth, exit_),
        ]
    )
    positions = jps.distribute_by_number(
        polygon=box(3, 4, 9, 10),
        number_of_agents=150,
        distance_to_agents=0.35,
        distance_to_polygon=0.2,
        seed=1,
    )
    for position in positions:
        sim.add_agent(region.at(*position), route=route, state=state())
    while sim.elapsed_time() < 60 and sim.agent_count() > 0:
        try:
            sim.iterate()
        except jps.SimulationError as error:
            _, xyz, _ = sim.agent_locations()
            return sim.elapsed_time(), error, xyz[:, :2]
    return sim.elapsed_time(), None, None


def crowd_through_bottleneck(wall_influence_radius):
    """50 agents through the 1 m corridor; positions inside it and the flow."""
    polygon, exit_area = bottleneck()
    sim, region, exit_ = simulation(
        polygon, exit_area, wall_influence_radius=wall_influence_radius
    )
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
    positions = jps.distribute_by_number(
        polygon=box(2, 1, 9, 9),
        number_of_agents=50,
        distance_to_agents=0.4,
        distance_to_polygon=0.3,
        seed=1,
    )
    for position in positions:
        sim.add_agent(
            region.at(*position),
            route=route,
            state=jps.CollisionFreeSpeedModelState(),
        )
    inside, passed = [], {}
    while sim.agent_count() > 0 and sim.elapsed_time() < 120:
        sim.iterate()
        ids, xyz, _ = sim.agent_locations()
        for agent_id, (x, y, _) in zip(ids, xyz):
            if 10.5 <= x <= 14.5 and sim.iteration_count() % 5 == 0:
                inside.append((x, y))
            if x >= 14.5 and agent_id not in passed:
                passed[agent_id] = sim.elapsed_time()
    times = sorted(passed.values())
    flow = (len(times) - 1) / (times[-1] - times[0])
    grid = sim.travel_times(exit_)[region]
    return polygon, grid, np.array(inside), flow


# --- Numbers -----------------------------------------------------------------


def corridor_sweep():
    print("Slanted corridors, cell_size 0.2, open in positions dy = 0..0.28 m")
    offsets = [0.02 * k for k in range(15)]
    for angle in (0, 15, 30, 45, 60):
        for width in (0.4, 0.5, 0.6):
            pattern = "".join(
                "o" if is_open(*slanted_corridor(width, angle, dy)) else "x"
                for dy in offsets
            )
            print(
                f"  {angle:2d} deg, {width} m wide: "
                f"{pattern.count('o')}/{len(offsets)}  {pattern}"
            )


def door_sweep():
    print("Door of 0.8 m in a 0.1 m wall, open in five positions")
    for cell_size in (0.4, 0.5):
        opened = [
            is_open(door(0.8, y), cell_size=cell_size)
            for y in (4.5, 4.55, 4.62, 4.71, 4.83)
        ]
        print(f"  cell_size {cell_size}: {sum(opened)}/{len(opened)}")


def slanted_with_detour():
    print("Closed 0.5 m corridor at 45 deg, with a far detour as another way")
    polygon, exit_area = slanted_corridor(0.5, 45, 0.0)
    detour = unary_union([polygon, box(0, -5, 23, -1.9), box(21.5, -5, 23, 8)])
    try:
        simulation(detour, exit_area=exit_area)
        print("  builds")
    except jps.SimulationError as error:
        print(f"  {error}")


def placement():
    print("0.35 m corridor from y = 7.01 m, only way: ", end="")
    print("open" if is_open(two_corridors(7.01, wide=False)) else "closed")
    print("Agents placed into the closed corridor (mouth at x = 10 m)")
    y = 7.01 + NARROW / 2
    for depth in (0.1, 0.3, 0.5):
        sim, region, exit_ = simulation(two_corridors(7.01))
        route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
        try:
            sim.add_agent(
                region.at(10 + depth, y),
                route=route,
                state=jps.CollisionFreeSpeedModelState(**CFSM_STATE),
            )
            print(f"  {depth} m in: accepted")
        except jps.SimulationError as error:
            print(f"  {depth} m in: {error}")


# --- Drawing -----------------------------------------------------------------


def window(grid, xlim, ylim):
    """Index ranges of the cells whose centers lie in the window."""
    x0, y0 = grid.origin
    c = grid.cell_size
    cols = np.arange(grid.width)
    rows = np.arange(grid.height)
    xs = x0 + (cols + 0.5) * c
    ys = y0 + (rows + 0.5) * c
    cols = cols[(xs > xlim[0]) & (xs < xlim[1])]
    rows = rows[(ys > ylim[0]) & (ys < ylim[1])]
    return rows, cols


def draw_cells(ax, grid, xlim, ylim):
    """Cell borders as thin light lines."""
    x0, y0 = grid.origin
    c = grid.cell_size
    first = math.floor((xlim[0] - x0) / c)
    last = math.ceil((xlim[1] - x0) / c)
    for k in range(first, last + 1):
        ax.axvline(x0 + k * c, color="0.92", lw=0.6, zorder=0)
    first = math.floor((ylim[0] - y0) / c)
    last = math.ceil((ylim[1] - y0) / c)
    for k in range(first, last + 1):
        ax.axhline(y0 + k * c, color="0.92", lw=0.6, zorder=0)


def draw_closed(ax, grid, polygon, xlim, ylim):
    """Shade cells whose center is inside the geometry but not walkable."""
    import shapely

    rows, cols = window(grid, xlim, ylim)
    x0, y0 = grid.origin
    c = grid.cell_size
    for r in rows:
        for k in cols:
            if not np.isinf(grid.values[r, k]):
                continue
            cx, cy = x0 + (k + 0.5) * c, y0 + (r + 0.5) * c
            if shapely.contains_xy(polygon, cx, cy):
                ax.add_patch(
                    Rectangle(
                        (x0 + k * c, y0 + r * c),
                        c,
                        c,
                        facecolor=CLOSED,
                        edgecolor="none",
                        zorder=1,
                    )
                )


def draw_arrows(ax, grid, xlim, ylim, color=ARROW, step=1):
    """The field direction at every walkable cell center."""
    rows, cols = window(grid, xlim, ylim)
    rows, cols = rows[::step], cols[::step]
    x0, y0 = grid.origin
    c = grid.cell_size
    xx, yy = np.meshgrid(x0 + (cols + 0.5) * c, y0 + (rows + 0.5) * c)
    d = grid.directions[np.ix_(rows, cols)]
    ax.quiver(
        xx,
        yy,
        d[..., 0],
        d[..., 1],
        color=color,
        pivot="mid",
        angles="xy",
        scale_units="xy",
        scale=1 / (0.6 * c * step),
        width=0.004,
        headwidth=4,
        headlength=4,
        headaxislength=3.5,
        zorder=3,
    )


def draw_walls(ax, polygon):
    for ring in (polygon.exterior, *polygon.interiors):
        ax.plot(*ring.xy, color=INK, lw=1.6, solid_capstyle="round", zorder=4)


def frame(ax, xlim, ylim, title):
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set_title(title)


def caption(fig, text):
    fig.supxlabel(text, x=0.01, ha="left", fontsize=8.5, color="dimgray")


def save(fig, name):
    fig.savefig(HERE / name)
    plt.close(fig)


# --- Figures -----------------------------------------------------------------


def figure_narrow_corridor():
    xlim, ylim = (8.6, 12.4), (6.3, 8.1)
    fig, axes = plt.subplots(2, 1, figsize=(7.5, 6.2), layout="constrained")
    for ax, (y_low, state) in zip(axes, ((7.0, "open"), (7.01, "closed"))):
        polygon = two_corridors(y_low)
        sim, region, exit_ = simulation(polygon)
        grid = sim.travel_times(exit_)[region]
        draw_cells(ax, grid, xlim, ylim)
        draw_closed(ax, grid, polygon, xlim, ylim)
        draw_arrows(ax, grid, xlim, ylim)
        draw_walls(ax, polygon)
        frame(
            ax,
            xlim,
            ylim,
            f"Corridor 0.35 m wide from y = {y_low} m: {state}",
        )
    fig.suptitle(
        "Moving a narrow corridor by 1 cm closes it on the floor field",
        x=0.01,
        ha="left",
        color=INK,
    )
    caption(
        fig,
        "gray: floor field direction per 0.2 m cell     "
        "red: inside the geometry, but not walkable",
    )
    save(fig, "narrow_corridor_cells.png")


def walkable_cells(polygon, cell_size=0.2):
    """Walkable cells by the rule of the page, on the lattice of the solver.

    A cell is walkable if its center is inside the polygon and no wall runs
    through it. Returns the origin and a (height, width) boolean array.
    """
    import shapely

    pad = 2 * cell_size
    minx, miny, maxx, maxy = polygon.bounds
    x0, y0 = minx - pad, miny - pad
    width = math.ceil((maxx + pad - x0) / cell_size)
    height = math.ceil((maxy + pad - y0) / cell_size)
    boundary = polygon.boundary
    eps = 1e-7
    walkable = np.zeros((height, width), dtype=bool)
    for r in range(height):
        for k in range(width):
            cx = x0 + (k + 0.5) * cell_size
            cy = y0 + (r + 0.5) * cell_size
            if not shapely.contains_xy(polygon, cx, cy):
                continue
            cell = box(
                x0 + k * cell_size + eps,
                y0 + r * cell_size + eps,
                x0 + (k + 1) * cell_size - eps,
                y0 + (r + 1) * cell_size - eps,
            )
            walkable[r, k] = not cell.intersects(boundary)
    return (x0, y0), walkable


def draw_walkable(ax, origin, walkable, polygon, xlim, ylim, cell_size=0.2):
    """Shade the cells inside the geometry: walkable gray, the others red."""
    import shapely

    x0, y0 = origin
    for r, k in np.ndindex(walkable.shape):
        cx = x0 + (k + 0.5) * cell_size
        cy = y0 + (r + 0.5) * cell_size
        if not (xlim[0] < cx < xlim[1] and ylim[0] < cy < ylim[1]):
            continue
        if not shapely.contains_xy(polygon, cx, cy):
            continue
        ax.add_patch(
            Rectangle(
                (x0 + k * cell_size, y0 + r * cell_size),
                cell_size,
                cell_size,
                facecolor="#eef0f3" if walkable[r, k] else CLOSED,
                edgecolor="none",
                zorder=1,
            )
        )


def figure_slanted_corridor():
    width, angle = 0.5, 45
    offsets = [0.02 * k for k in range(15)]
    states = [is_open(*slanted_corridor(width, angle, dy)) for dy in offsets]
    cases = [
        (offsets[states.index(True)], "open"),
        (offsets[states.index(False)], "closed"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(8.5, 4.9), layout="constrained")
    for ax, (dy, state) in zip(axes, cases):
        polygon, exit_area = slanted_corridor(width, angle, dy)
        origin, walkable = walkable_cells(polygon)
        center = 10 + 3.0, 2 + dy + 3.0
        xlim = (center[0] - 1.1, center[0] + 1.1)
        ylim = (center[1] - 1.1, center[1] + 1.1)
        draw_cells(
            ax, SimpleNamespace(origin=origin, cell_size=0.2), xlim, ylim
        )
        draw_walkable(ax, origin, walkable, polygon, xlim, ylim)
        if state == "open":
            sim, region, exit_ = simulation(polygon, exit_area=exit_area)
            grid = sim.travel_times(exit_)[region]
            # The rule above is the solver's: check it on this geometry.
            assert np.array_equal(np.isfinite(grid.values), walkable)
            draw_arrows(ax, grid, xlim, ylim)
        draw_walls(ax, polygon)
        frame(ax, xlim, ylim, f"shifted up by {dy:.2f} m: {state}")
    fig.suptitle(
        "A 0.5 m corridor (2.5 cells) at 45°: open or closed, "
        "depending on its position",
        x=0.01,
        ha="left",
        color=INK,
    )
    caption(
        fig,
        "gray arrows: floor field direction     gray cells: walkable     "
        "red cells: inside, but a wall runs through them",
    )
    save(fig, "slanted_corridor_cells.png")
    return cases


def figure_center_line():
    xlim, ylim = (8.8, 13.2), (3.9, 6.1)
    radii = (0.5, 0.3, 0.1)
    fig, axes = plt.subplots(
        len(radii),
        2,
        figsize=(7.5, 8.5),
        layout="constrained",
        gridspec_kw={"width_ratios": [4, 1]},
        sharey=True,
    )
    flows, lanes = {}, {}
    bins = np.linspace(4.5, 5.5, 21)
    for (ax, side), radius in zip(axes, radii):
        polygon, grid, inside, flow = crowd_through_bottleneck(radius)
        flows[radius] = flow
        y = inside[:, 1]
        lanes[radius] = round(float(np.median(np.minimum(y - 4.5, 5.5 - y))), 2)
        draw_cells(ax, grid, xlim, ylim)
        draw_arrows(ax, grid, xlim, ylim, color="#59636e")
        draw_walls(ax, polygon)
        default = " (default)" if radius == 0.3 else ""
        frame(ax, xlim, ylim, f"wall_influence_radius = {radius} m{default}")

        counts, _ = np.histogram(inside[:, 1], bins=bins)
        share = counts / counts.sum()
        side.barh(
            0.5 * (bins[1:] + bins[:-1]),
            share,
            height=bins[1] - bins[0],
            color=PATH,
            alpha=0.8,
        )
        side.axhline(4.5, color=INK, lw=1.6)
        side.axhline(5.5, color=INK, lw=1.6)
        side.set_xlim(0, 0.6)
        side.set_ylim(*ylim)
        side.set_axis_off()
    axes[0, 1].set_title(
        "where agents\nwalk across", fontsize=9, color="dimgray"
    )
    fig.suptitle(
        "1 m corridor: the field points away from the walls only in the "
        "cells next to them;\nagents walk in two lanes, which move closer "
        "to the walls with a smaller wall influence radius",
        x=0.01,
        ha="left",
        color=INK,
    )
    caption(
        fig,
        "arrows: floor field direction per 0.2 m cell     bars: share of "
        "agent positions across the corridor, 50 agents",
    )
    save(fig, "center_line.png")
    return flows, lanes


def figure_agents_in_closed_corridor():
    polygon = two_corridors(7.01)
    sim, region, exit_ = simulation(polygon)
    grid = sim.travel_times(exit_)[region]
    path, errors = steered_into_closed_corridor()
    t, error, crowd = crowd_at_closed_corridor(
        jps.CollisionFreeSpeedModel(),
        lambda: jps.CollisionFreeSpeedModelState(**CFSM_STATE),
        BEFORE_MOUTH,
    )
    fig, axes = plt.subplots(
        2,
        1,
        figsize=(7.5, 6.4),
        layout="constrained",
        gridspec_kw={"height_ratios": [1.6, 2.5]},
    )

    ax = axes[0]
    xlim, ylim = (7.4, 13.4), (6.4, 8.0)
    draw_cells(ax, grid, xlim, ylim)
    draw_closed(ax, grid, polygon, xlim, ylim)
    draw_arrows(ax, grid, xlim, ylim)
    ax.plot(path[:, 0], path[:, 1], color=PATH, lw=2, zorder=5)
    end = path[-1]
    ax.add_patch(
        Circle(end, 0.15, facecolor=ALERT, edgecolor=INK, lw=0.8, zorder=6)
    )
    ax.annotate(
        "put on a route here:\niterate() fails",
        end,
        xytext=(end[0] + 0.5, 7.75),
        fontsize=8.5,
        color="dimgray",
        arrowprops={"arrowstyle": "-", "color": "dimgray", "lw": 0.8},
    )
    draw_walls(ax, polygon)
    frame(ax, xlim, ylim, "Direct steering walks into the closed corridor")

    ax = axes[1]
    xlim, ylim = (7.4, 11.4), (5.9, 8.4)
    fx, fy = failure_position(error)
    draw_cells(ax, grid, xlim, ylim)
    draw_closed(ax, grid, polygon, xlim, ylim)
    draw_arrows(ax, grid, xlim, ylim)
    for x, y in crowd:
        if not (xlim[0] - 0.2 < x < xlim[1] + 0.2):
            continue
        stuck = math.hypot(x - fx, y - fy) < 1e-6
        ax.add_patch(
            Circle(
                (x, y),
                0.15,
                facecolor=ALERT if stuck else AGENT,
                edgecolor=INK,
                lw=0.6,
                zorder=6,
            )
        )
    draw_walls(ax, polygon)
    frame(
        ax,
        xlim,
        ylim,
        f"Squeezed in by a crowd waiting 1.5 m before the corridor "
        f"(collision-free speed model):\niterate() fails at t = {t:.1f} s",
    )
    caption(
        fig,
        "blue: path under direct steering     red agent: the one "
        "iterate() fails on     red cells: not walkable",
    )
    save(fig, "agents_in_closed_corridor.png")
    return errors, t, error


def crowd_numbers():
    print("150 agents led to a waypoint near the closed corridor")
    runs = {
        "social force, waypoint at the mouth": (
            jps.SocialForceModel,
            lambda: jps.SocialForceModelState(radius=0.15, desired_speed=1.5),
            MOUTH,
        ),
        "social force, waypoint 1.5 m before": (
            jps.SocialForceModel,
            lambda: jps.SocialForceModelState(radius=0.15, desired_speed=1.5),
            BEFORE_MOUTH,
        ),
        "collision-free speed, waypoint at the mouth": (
            jps.CollisionFreeSpeedModel,
            lambda: jps.CollisionFreeSpeedModelState(**CFSM_STATE),
            MOUTH,
        ),
    }
    for name, (model, state, waypoint) in runs.items():
        t, error, positions = crowd_at_closed_corridor(model(), state, waypoint)
        if error is None:
            print(f"  {name}: no error in {t:.0f} s")
            continue
        fx, fy = failure_position(error)
        others = np.hypot(positions[:, 0] - fx, positions[:, 1] - fy)
        near = int(((others > 1e-6) & (others < 0.6)).sum())
        print(f"  {name}: t = {t:.1f} s, {near} agents within 0.6 m: {error}")


def cost(cell_size):
    """Setup time, solve time and field size of 20 targets in a 100 m hall.

    The memory per target is the number of cells times 4 bytes: travel times
    are stored as one 32-bit float per cell, target and region.
    """
    hall = box(0, 0, 100, 100)
    pillars = unary_union(
        [
            box(x, y, x + 0.6, y + 0.6)
            for x in range(5, 96, 6)
            for y in range(5, 96, 6)
        ]
    )
    builder = jps.GeometryBuilder()
    region = builder.add_region(polygon=hall.difference(pillars), height=0.0)
    start = time.perf_counter()
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=builder.build(),
        floorfield_options=jps.FloorfieldOptions(cell_size=cell_size),
    )
    setup = time.perf_counter() - start
    targets = [
        sim.add_target(
            jps.Exit(
                [([(x, 99.6), (x + 2, 99.6), (x + 2, 100), (x, 100)], region)]
            )
        )
        for x in range(2, 98, 5)
    ]
    start = time.perf_counter()
    # Each agent's first target is solved when the agent is added.
    for i, target in enumerate(targets):
        route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, target)])
        sim.add_agent(region.at(2 + i * 4.5, 2.5), route=route)
    solve = (time.perf_counter() - start) / len(targets)
    grid = sim.travel_times(targets[0])[region]
    cells = grid.width * grid.height
    print(
        f"  cell_size {cell_size}: {cells / 1e6:.2f} M cells, "
        f"setup {setup:.2f} s, solve {solve:.2f} s per target, "
        f"{cells * 4 / 1e6:.1f} MB per target"
    )


def accuracy():
    print("Travel time 15 m from a 0.2 m exit in a 40 m room (exact: 14.9 s)")
    room = box(0, 0, 40, 40)
    exit_area = [(19.9, 19.9), (20.1, 19.9), (20.1, 20.1), (19.9, 20.1)]
    for cell_size in (0.4, 0.2, 0.1, 0.05):
        sim, region, exit_ = simulation(room, exit_area, cell_size=cell_size)
        grid = sim.travel_times(exit_)[region]

        def at(x, y):
            col = int((x - grid.origin[0]) / cell_size)
            row = int((y - grid.origin[1]) / cell_size)
            return float(grid.values[row, col])

        axis = at(35, 20)
        diagonal = at(20 + 15 / math.sqrt(2), 20 + 15 / math.sqrt(2))
        print(
            f"  cell_size {cell_size}: along an axis {axis:.2f} s, "
            f"diagonal {diagonal:.2f} s ({100 * (diagonal / 14.9 - 1):+.1f} %)"
        )


def cost_table():
    print("100 m x 100 m hall with 289 pillars, 20 exits")
    for cell_size in (0.4, 0.2, 0.1, 0.05):
        cost(cell_size)


def corridor_angles():
    """Field direction off the axis in the middle of the 1 m corridor."""
    polygon, exit_area = bottleneck()
    print("Field direction in the 1 m corridor, degrees off its axis")
    for radius in (0.5, 0.3, 0.1):
        sim, region, exit_ = simulation(
            polygon, exit_area, wall_influence_radius=radius
        )
        grid = sim.travel_times(exit_)[region]
        rows, cols = window(grid, (10.5, 12.5), (4.5, 5.5))
        d = grid.directions[np.ix_(rows, cols)]
        angles = np.abs(np.degrees(np.arctan2(d[..., 1], d[..., 0])))
        rows_deg = " ".join(f"{a:.0f}" for a in angles.mean(axis=1))
        print(
            f"  wall_influence_radius {radius}, rows bottom to top: {rows_deg}"
        )


def main():
    figure_narrow_corridor()
    cases = figure_slanted_corridor()
    print(f"Slanted corridor figure, offsets (dy, state): {cases}")
    flows, lanes = figure_center_line()
    print("Flow through the 1 m corridor, 50 agents:", flows)
    print("Distance of agents from the nearer wall, median:", lanes)
    corridor_angles()
    errors, t, error = figure_agents_in_closed_corridor()
    print("Direct steering, then a route:", *errors, sep="\n  ")
    print(
        f"Collision-free speed, waypoint 1.5 m before: t = {t:.1f} s: {error}"
    )
    crowd_numbers()
    corridor_sweep()
    door_sweep()
    slanted_with_detour()
    placement()
    accuracy()
    cost_table()


if __name__ == "__main__":
    main()
