# SPDX-License-Identifier: LGPL-3.0-or-later

"""This code is used in examples on jupedsim.org.

We make no promises about the functions from this file w.r.t. API stability. We
reservere us the right to change the code here w.o. warning. Do not use the
code here. Use it at your own peril.
"""

import base64
import collections
import io
import logging
import pathlib
import re

import matplotlib.animation
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pedpy
import plotly.io as pio
import shapely
import shapely.ops
import shapely.plotting
from IPython.display import HTML
from jupedsim.sqlite_serialization import SqliteTrajectoryLoader
from jupedsim.target import Exit
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image


class _HtmlRenderer(pio.base_renderers.MimetypeRenderer):
    # plotly's "sphinx_gallery" renderer, which fixes animations with plotly
    # 6.x, but without its MathJax from a CDN as no figure uses LaTeX.
    def to_mimebundle(self, fig_dict):
        html = pio.to_html(
            fig_dict,
            auto_play=False,
            include_plotlyjs="cdn",
            include_mathjax=False,
            full_html=False,
            default_width="100%",
            default_height=525,
            validate=False,
        )
        return {"text/html": html}


pio.renderers["jupedsim"] = _HtmlRenderer()
pio.renderers.default = "jupedsim"

# matplotlib logs every rendered animation on INFO level, and pedpy enables
# INFO logging on import
logging.getLogger("matplotlib.animation").setLevel(logging.WARNING)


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
    second; targets with a name are labelled.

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
    return ax


def plot_surface(geometry, paths=(), show_triangles=False, ax=None):
    """Draw the walkable surface of a geometry in 3D, from its triangles.

    Inclined regions (stairs, ramps) are filled; every region is outlined, so
    the seams between regions show as lines.

    Args:
        geometry: The :class:`~jupedsim.Geometry` to draw.
        paths: Sequences of ``(x, y, z)`` points, drawn as lines.
        show_triangles: Draw the edges of all triangles, not only the outlines.
        ax: 3D matplotlib axes to draw into; a new figure if not given.

    Returns:
        The axes.
    """
    vertices = np.array(geometry.vertices())
    triangles = np.array(geometry.triangles())
    region_ids = np.array(geometry.region_id_per_face())
    if ax is None:
        fig = plt.figure(figsize=(8, 5))
        ax = fig.add_subplot(projection="3d")
    for region in geometry.regions():
        faces = triangles[region_ids == region.id]
        is_inclined = np.ptp(vertices[faces][:, :, 2]) > 0
        ax.add_collection3d(
            Poly3DCollection(
                vertices[faces],
                facecolors="C5" if is_inclined else "C0",
                edgecolors="none",
                alpha=0.35 if is_inclined else 0.08,
            )
        )
        # An edge of only one triangle of the region lies on its outline.
        edges = collections.Counter(
            tuple(sorted(edge))
            for face in faces
            for edge in (
                (face[0], face[1]),
                (face[1], face[2]),
                (face[2], face[0]),
            )
        )
        for edge, count in edges.items():
            if count == 1:
                ax.plot(*vertices[list(edge)].T, color="0.35", lw=0.8)
            elif show_triangles:
                ax.plot(*vertices[list(edge)].T, color="0.6", lw=0.4)
    for path in paths:
        ax.plot(*np.array(path).T, color="C2", lw=1.8)
    extent = np.ptp(vertices, axis=0)
    ax.set_box_aspect((extent[0], extent[1], max(extent[2], 1.0)))
    # One tick per floor height; the default crowds the short z axis.
    ax.set_zticks(np.unique(vertices[:, 2]))
    ax.view_init(elev=28, azim=-62)
    ax.grid(False)
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.pane.set_visible(False)
    ax.set_xlabel("x / m")
    ax.set_ylabel("y / m")
    ax.set_zlabel("z / m")
    # Cropping the figure leaves out the labels of 3D axes; an empty text at
    # the right edge keeps the figure wide enough for the z label.
    ax.figure.text(1, 0.5, " ")
    return ax


def read_trajectory_file(
    trajectory_file: str | pathlib.Path, region_id: int | None = None
) -> tuple[pedpy.TrajectoryData, pedpy.WalkableArea]:
    """Load one region of a JuPedSim SQLite trajectory file for pedpy.

    Args:
        trajectory_file: file written by :class:`~jupedsim.SqliteTrajectoryWriter`.
        region_id: region to load. ``None`` picks the only region in the file.

    Raises:
        ValueError: if ``region_id`` is ``None`` and the file holds several
            regions.
        SqliteTrajectoryLoader.Error: if ``region_id`` is not in the file.
    """
    with SqliteTrajectoryLoader(pathlib.Path(trajectory_file)) as loader:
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


_PNG_FRAME = re.compile(r'data:image/png;base64,([^"]+)')


def _quantize_frame(match: re.Match[str]) -> str:
    # b64decode drops the line continuations of the JavaScript string
    with Image.open(io.BytesIO(base64.b64decode(match.group(1)))) as frame:
        palette = frame.convert("RGB").quantize(
            colors=256, method=Image.Quantize.MEDIANCUT
        )
    png = io.BytesIO()
    palette.save(png, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(png.getvalue()).decode()


def animation_to_html(animation: matplotlib.animation.Animation) -> HTML:
    """Embed an animation in a notebook with its frames reduced to 256 colors.

    Like ``HTML(animation.to_jshtml())``, but each frame is stored as a
    256-color PNG: less than half the size, with no visible difference for
    the plots in the examples.

    Args:
        animation: animation to embed, e.g. from
            :func:`pedpy.animate_trajectories`.

    Returns:
        The animation with playback controls, shown when it is the last
        expression of a cell or passed to ``display``.
    """
    return HTML(_PNG_FRAME.sub(_quantize_frame, animation.to_jshtml()))
