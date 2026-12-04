# SPDX-License-Identifier: LGPL-3.0-or-later

"""This code is used in examples on jupedsim.org.

We make no promises about the functions from this file w.r.t. API stability. We
reservere us the right to change the code here w.o. warning. Do not use the
code here. Use it at your own peril.
"""

import base64
import pathlib
import tempfile

import IPython.display
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pedpy
import plotly.io as pio
import shapely
import shapely.ops
import shapely.plotting
from jupedsim.hdf5_serialization import Hdf5TrajectoryLoader
from jupedsim.target import Exit
from matplotlib.animation import FFMpegWriter, FuncAnimation
from matplotlib.collections import EllipseCollection

# Notebooks that draw plotly figures themselves (journey, routing) rely on
# this renderer to show them in the docs.
pio.renderers.default = "sphinx_gallery"


def plot_geometry(geometry, ax=None):
    """Draw the regions of a geometry from above; named regions are labelled.

    Args:
        geometry: The :class:`~jupedsim.Geometry` to draw.
        ax: Matplotlib axes to draw into; a new figure if not given.

    Returns:
        The axes.
    """
    if ax is None:
        _, ax = plt.subplots()
    ax.set_aspect("equal")
    for region in geometry.regions():
        polygon = shapely.from_wkt(region.polygon().as_wkt())
        shapely.plotting.plot_polygon(
            polygon,
            ax=ax,
            add_points=False,
            facecolor="0.95",
            edgecolor="0.4",
        )
        if region.name:
            point = shapely.ops.polylabel(polygon, tolerance=0.05)
            ax.annotate(
                region.name,
                (point.x, point.y),
                ha="center",
                va="center",
                color="0.4",
                fontsize=9,
            )
    return ax


def plot_simulation(simulation, ax=None):
    """Draw the regions, targets and agents of a simulation as they are now.

    Waypoints are drawn in the first colour of the plot style, exits in the
    second; targets with a name are labelled. A cross marks the location a
    steered agent is steered to.

    Args:
        simulation: The :class:`~jupedsim.Simulation` to draw.
        ax: Matplotlib axes to draw into; a new figure if not given.

    Returns:
        The axes.
    """
    ax = plot_geometry(simulation.geometry, ax)
    for target in simulation.targets():
        color = "C1" if isinstance(target.description, Exit) else "C0"
        for area, _ in target.description.areas:
            polygon = shapely.Polygon(area)
            shapely.plotting.plot_polygon(
                polygon, ax=ax, add_points=False, color=color, alpha=0.35
            )
            if target.name:
                point = polygon.representative_point()
                ax.annotate(
                    target.name, (point.x, point.y), ha="center", va="center"
                )
    _, xyz, _ = simulation.agent_locations()
    ax.scatter(xyz[:, 0], xyz[:, 1], s=12, color="0.15", zorder=3)
    for agent in simulation.agents():
        if agent.route is None:
            ax.plot(*agent.current_target.xy, "x", color="C3", zorder=4)
    return ax


def read_hdf5_file(
    trajectory_file: str | pathlib.Path, region_id: int | None = None
) -> tuple[pedpy.TrajectoryData, pedpy.WalkableArea]:
    """Load one region of a JuPedSim HDF5 trajectory file for pedpy.

    Args:
        trajectory_file: file written by :class:`~jupedsim.Hdf5TrajectoryWriter`.
        region_id: region to load. ``None`` picks the only region in the file.

    Raises:
        ValueError: if ``region_id`` is ``None`` and the file holds several
            regions.
        Hdf5TrajectoryLoader.Error: if ``region_id`` is not in the file.
    """
    with Hdf5TrajectoryLoader(pathlib.Path(trajectory_file)) as loader:
        if region_id is None:
            region_ids = loader.load_region_ids()
            if len(region_ids) != 1:
                raise ValueError(
                    f"{trajectory_file} contains {len(region_ids)} regions "
                    f"{region_ids}, pass region_id explicitly."
                )
            region_id = region_ids[0]
        result = loader.load_region_trajectory(region_id)
    return (
        pedpy.TrajectoryData(
            data=pd.DataFrame(**result["frame"]), frame_rate=result["fps"]
        ),
        pedpy.WalkableArea(result["wkt"]),
    )


# Frames per second of the video; every_nth_frame sets the playback speed.
_VIDEO_FPS = 25


class _Video(IPython.display.HTML):
    """An embedded video; show() displays it, also inside a loop."""

    def show(self):
        IPython.display.display(self)


def _fitted_size(bounds, width, height, colorbar_px=150, title_px=60):
    """Pixel size of a figure that fits the area into width x height."""
    min_x, min_y, max_x, max_y = bounds
    scale = min(
        (width - colorbar_px) / (max_x - min_x),
        (height - title_px) / (max_y - min_y),
    )
    w = round((max_x - min_x) * scale) + colorbar_px
    h = round((max_y - min_y) * scale) + title_px
    return w, h


def animate(
    data: pedpy.TrajectoryData,
    area: pedpy.WalkableArea,
    *,
    every_nth_frame: int = 5,
    width: int = 800,
    height: int = 800,
    radius: float = 0.2,
    title_note: str = "",
):
    """Replay trajectories as a video, with agents coloured by their speed.

    The video shows every n-th recorded frame at 25 frames per second, so it
    plays ``25 * every_nth_frame / data.frame_rate`` times faster than the
    simulation. The simulation time is in the title. Encoding needs ffmpeg.

    Args:
        data: Trajectories, e.g. from :func:`read_hdf5_file`.
        area: Walkable area drawn below the agents.
        every_nth_frame: Use every n-th recorded frame.
        width: Largest width of the video in pixels.
        height: Largest height of the video in pixels.
        radius: Radius of the drawn agents in metres.
        title_note: Text in front of the time in the title.

    Returns:
        The video, embedded in HTML; ``show()`` displays it.
    """
    speed = pedpy.compute_individual_speed(
        traj_data=data,
        frame_step=5,
        speed_calculation=pedpy.SpeedCalculation.BORDER_SINGLE_SIDED,
    )
    rows = data.data.merge(speed, on=["id", "frame"], how="left")
    rows["speed"] = rows["speed"].fillna(0.0)
    by_frame = dict(tuple(rows.groupby("frame")))
    frames = sorted(by_frame)[::every_nth_frame]
    max_speed = max(float(rows["speed"].max()), 0.1)

    dpi = 100
    w, h = _fitted_size(area.bounds, min(width, 800), min(height, 800))
    fig, ax = plt.subplots(
        figsize=(w / dpi, h / dpi), dpi=dpi, layout="constrained"
    )
    ax.set_aspect("equal")
    shapely.plotting.plot_polygon(
        area.polygon,
        ax=ax,
        add_points=False,
        facecolor="0.95",
        edgecolor="0.4",
    )
    agents = EllipseCollection(
        widths=2 * radius,
        heights=2 * radius,
        angles=0,
        units="xy",
        offsets=np.empty((0, 2)),
        offset_transform=ax.transData,
        cmap="cividis",
        norm=plt.Normalize(0, max_speed),
    )
    ax.add_collection(agents)
    fig.colorbar(agents, ax=ax, label="speed / m/s", shrink=0.8)
    title = ax.set_title("")
    prefix = f"{title_note}  ·  " if title_note else ""

    def draw(frame):
        frame_rows = by_frame[frame]
        agents.set_offsets(frame_rows[["x", "y"]].to_numpy())
        agents.set_array(frame_rows["speed"].to_numpy())
        title.set_text(
            f"{prefix}t = {frame / data.frame_rate:.1f} s  ·  "
            f"{len(frame_rows)} agents"
        )
        return agents, title

    animation = FuncAnimation(fig, draw, frames=frames, blit=False)
    writer = FFMpegWriter(
        fps=_VIDEO_FPS,
        codec="libx264",
        # yuv420p needs even sizes; pad by a pixel where rounding left one odd.
        extra_args=[
            "-vf",
            "pad=ceil(iw/2)*2:ceil(ih/2)*2:color=white",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "28",
            "-preset",
            "slow",
        ],
    )
    with tempfile.TemporaryDirectory() as directory:
        path = pathlib.Path(directory) / "animation.mp4"
        animation.save(path, writer=writer, dpi=dpi)
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    plt.close(fig)
    speedup = _VIDEO_FPS * every_nth_frame / data.frame_rate
    return _Video(
        f'<video controls loop muted playsinline preload="metadata" '
        f'style="max-width: 100%" src="data:video/mp4;base64,{encoded}">'
        f"</video>"
        f'<p style="margin-top: 0.2rem; font-size: 0.85em; color: #6b7179">'
        f"Played at {speedup:g} times the simulation speed.</p>"
    )
