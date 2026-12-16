# SPDX-License-Identifier: LGPL-3.0-or-later

"""This code is used in examples on jupedsim.org.

We make no promises about the functions from this file w.r.t. API stability. We
reservere us the right to change the code here w.o. warning. Do not use the
code here. Use it at your own peril.
"""

import collections
import pathlib

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pedpy
import plotly.graph_objects as go
import plotly.io as pio
import shapely
import shapely.ops
import shapely.plotting
from jupedsim.sqlite_serialization import SqliteTrajectoryLoader
from jupedsim.target import Exit
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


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

DUMMY_SPEED = -1000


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


def _speed_to_color(speed, min_speed, max_speed):
    """Map a speed value to a color using a colormap."""
    normalized_speed = (speed - min_speed) / (max_speed - min_speed)
    r, g, b = plt.cm.jet_r(normalized_speed)[:3]
    return f"rgba({r * 255:.0f}, {g * 255:.0f}, {b * 255:.0f}, 0.5)"


def _get_line_color(disk_color):
    r, g, b, _ = [int(float(val)) for val in disk_color[5:-2].split(",")]
    brightness = (r * 299 + g * 587 + b * 114) / 1000
    return "black" if brightness > 127 else "white"


def _create_orientation_line(row, line_length=0.2, color="black"):
    # Derive the orientation from the pedpy-computed velocity (v_x, v_y).
    vx = row["v_x"]
    vy = row["v_y"]
    norm = np.hypot(vx, vy)
    if norm > 0:
        vx, vy = vx / norm, vy / norm
    else:
        vx = vy = 0.0
    end_x = row["x"] + line_length * vx
    end_y = row["y"] + line_length * vy

    orientation_line = go.layout.Shape(
        type="line",
        x0=row["x"],
        y0=row["y"],
        x1=end_x,
        y1=end_y,
        line=dict(color=color, width=3),
    )
    return orientation_line


def _get_geometry_traces(area):
    geometry_traces = []
    x, y = area.exterior.xy
    geometry_traces.append(
        go.Scatter(
            x=np.array(x),
            y=np.array(y),
            mode="lines",
            line={"color": "grey"},
            showlegend=False,
            name="Exterior",
            hoverinfo="name",
        )
    )
    for inner in area.interiors:
        xi, yi = zip(*inner.coords[:])
        geometry_traces.append(
            go.Scatter(
                x=np.array(xi),
                y=np.array(yi),
                mode="lines",
                line={"color": "grey"},
                showlegend=False,
                name="Obstacle",
                hoverinfo="name",
            )
        )
    return geometry_traces


def _get_colormap(frame_data, max_speed):
    """Utilize scatter plots with varying colors for each agent instead of individual shapes.

    This trace is only to incorporate a colorbar in the plot.
    """
    scatter_trace = go.Scatter(
        x=frame_data["x"],
        y=frame_data["y"],
        mode="markers",
        marker=dict(
            size=frame_data["radius"] * 2,
            color=frame_data["speed"],
            colorscale="Jet_r",
            colorbar=dict(title="Speed [m/s]"),
            cmin=0,
            cmax=max_speed,
        ),
        text=frame_data["speed"],
        showlegend=False,
        hoverinfo="none",
    )

    return [scatter_trace]


def _get_shapes_for_frame(frame_data, min_speed, max_speed):
    def create_shape(row):
        hover_trace = go.Scatter(
            x=[row["x"]],
            y=[row["y"]],
            text=[f"ID: {row['id']}, Pos({row['x']:.2f},{row['y']:.2f})"],
            mode="markers",
            marker=dict(size=1, opacity=1),
            hoverinfo="text",
            showlegend=False,
        )
        if row["speed"] == DUMMY_SPEED:
            dummy_trace = go.Scatter(
                x=[row["x"]],
                y=[row["y"]],
                mode="markers",
                marker=dict(size=1, opacity=0),
                hoverinfo="none",
                showlegend=False,
            )
            return (
                go.layout.Shape(
                    type="circle",
                    xref="x",
                    yref="y",
                    x0=row["x"] - row["radius"],
                    y0=row["y"] - row["radius"],
                    x1=row["x"] + row["radius"],
                    y1=row["y"] + row["radius"],
                    line=dict(width=0),
                    fillcolor="rgba(255,255,255,0)",  # Transparent fill
                ),
                dummy_trace,
                _create_orientation_line(row, color="rgba(255,255,255,0)"),
            )
        color = _speed_to_color(row["speed"], min_speed, max_speed)
        return (
            go.layout.Shape(
                type="circle",
                xref="x",
                yref="y",
                x0=row["x"] - row["radius"],
                y0=row["y"] - row["radius"],
                x1=row["x"] + row["radius"],
                y1=row["y"] + row["radius"],
                line_color=color,
                fillcolor=color,
            ),
            hover_trace,
            _create_orientation_line(row, color=_get_line_color(color)),
        )

    results = frame_data.apply(create_shape, axis=1).tolist()
    shapes = [res[0] for res in results]
    hover_traces = [res[1] for res in results]
    arrows = [res[2] for res in results]
    return shapes, hover_traces, arrows


def _create_fig(
    initial_agent_count,
    initial_shapes,
    initial_arrows,
    initial_hover_trace,
    initial_scatter_trace,
    geometry_traces,
    frames,
    steps,
    area_bounds,
    width=800,
    height=800,
    title_note: str = "",
):
    """Creates a Plotly figure with animation capabilities.

    Returns:
        go.Figure: A Plotly figure with animation capabilities.
    """

    minx, miny, maxx, maxy = area_bounds
    title = f"<b>{title_note + '  |  ' if title_note else ''}Number of Agents: {initial_agent_count}</b>"
    fig = go.Figure(
        data=geometry_traces + initial_scatter_trace + initial_hover_trace,
        frames=frames,
        layout=go.Layout(
            shapes=initial_shapes + initial_arrows, title=title, title_x=0.5
        ),
    )
    fig.update_layout(
        updatemenus=[_get_animation_controls()],
        sliders=[_get_slider_controls(steps)],
        autosize=False,
        width=width,
        height=height,
        xaxis=dict(range=[minx - 0.5, maxx + 0.5]),
        yaxis=dict(
            scaleanchor="x", scaleratio=1, range=[miny - 0.5, maxy + 0.5]
        ),
    )

    return fig


def _get_animation_controls():
    """Returns the animation control buttons for the figure."""
    return {
        "buttons": [
            {
                "args": [
                    None,
                    {
                        "frame": {"duration": 100, "redraw": True},
                        "fromcurrent": True,
                    },
                ],
                "label": "Play",
                "method": "animate",
            },
        ],
        "direction": "left",
        "pad": {"r": 10, "t": 87},
        "showactive": False,
        "type": "buttons",
        "x": 0.1,
        "xanchor": "right",
        "y": 0,
        "yanchor": "top",
    }


def _get_slider_controls(steps):
    """Returns the slider controls for the figure."""
    return {
        "active": 0,
        "yanchor": "top",
        "xanchor": "left",
        "currentvalue": {
            "font": {"size": 20},
            "prefix": "Frame:",
            "visible": True,
            "xanchor": "right",
        },
        "transition": {"duration": 100, "easing": "cubic-in-out"},
        "pad": {"b": 10, "t": 50},
        "len": 0.9,
        "x": 0.1,
        "y": 0,
        "steps": steps,
    }


def _get_processed_frame_data(data_df, frame_num, max_agents):
    """Process frame data and ensure it matches the maximum agent count."""
    frame_data = data_df[data_df["frame"] == frame_num]
    agent_count = len(frame_data)
    dummy_agent_data = {"x": 0, "y": 0, "radius": 0, "speed": DUMMY_SPEED}
    while len(frame_data) < max_agents:
        dummy_df = pd.DataFrame([dummy_agent_data])
        frame_data = pd.concat([frame_data, dummy_df], ignore_index=True)
    return frame_data, agent_count


def animate(
    data: pedpy.TrajectoryData,
    area: pedpy.WalkableArea,
    *,
    every_nth_frame: int = 50,
    width: int = 800,
    height: int = 800,
    radius: float = 0.2,
    title_note: str = "",
):
    data_df = pedpy.compute_individual_speed(
        traj_data=data,
        frame_step=5,
        compute_velocity=True,
        speed_calculation=pedpy.SpeedCalculation.BORDER_SINGLE_SIDED,
    )
    data_df = data_df.merge(data.data, on=["id", "frame"], how="left")
    data_df["radius"] = radius
    min_speed = data_df["speed"].min()
    max_speed = data_df["speed"].max()
    max_agents = data_df.groupby("frame").size().max()
    frames = []
    steps = []
    unique_frames = data_df["frame"].unique()
    selected_frames = unique_frames[::every_nth_frame]
    geometry_traces = _get_geometry_traces(area.polygon)
    initial_frame_data = data_df[data_df["frame"] == data_df["frame"].min()]
    initial_agent_count = len(initial_frame_data)
    (
        initial_shapes,
        initial_hover_trace,
        initial_arrows,
    ) = _get_shapes_for_frame(initial_frame_data, min_speed, max_speed)
    color_map_trace = _get_colormap(initial_frame_data, max_speed)
    for frame_num in selected_frames:
        frame_data, agent_count = _get_processed_frame_data(
            data_df, frame_num, max_agents
        )
        shapes, hover_traces, arrows = _get_shapes_for_frame(
            frame_data, min_speed, max_speed
        )
        title = f"<b>{title_note + '  |  ' if title_note else ''}Number of Agents: {agent_count}</b>"
        frame_name = str(int(frame_num))
        frame = go.Frame(
            data=geometry_traces + hover_traces,
            name=frame_name,
            layout=go.Layout(
                shapes=shapes + arrows,
                title=title,
                title_x=0.5,
            ),
        )
        frames.append(frame)

        step = {
            "args": [
                [frame_name],
                {
                    "frame": {"duration": 100, "redraw": True},
                    "mode": "immediate",
                    "transition": {"duration": 500},
                },
            ],
            "label": frame_name,
            "method": "animate",
        }
        steps.append(step)

    return _create_fig(
        initial_agent_count,
        initial_shapes,
        initial_arrows,
        initial_hover_trace,
        color_map_trace,
        geometry_traces,
        frames,
        steps,
        area.bounds,
        width=width,
        height=height,
        title_note=title_note,
    )
