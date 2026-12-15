# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for the helpers in jupedsim.internal.notebook_utils."""

import base64
import io
import pathlib
import re

import jupedsim as jps
import matplotlib
import matplotlib.animation
import matplotlib.pyplot as plt
import pedpy
import pytest
import shapely
from jupedsim.internal.notebook_utils import (
    animation_to_html,
    read_trajectory_file,
)
from PIL import Image

matplotlib.use("Agg")

ROOM = shapely.Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
ITERATIONS = 50
EVERY_NTH_FRAME = 2
DT = 0.01
AGENT_POSITIONS = [(2, 5), (3, 4), (3, 6)]


@pytest.fixture
def single_region_file(tmp_path: pathlib.Path) -> pathlib.Path:
    surface = jps.GeometryBuilder()
    room = surface.add_region(polygon=ROOM, height=0.0)
    out = tmp_path / "traj.sqlite"
    with jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=EVERY_NTH_FRAME
    ) as writer:
        sim = jps.Simulation(
            model=jps.CollisionFreeSpeedModel(),
            geometry=surface.build(),
            trajectory_writer=writer,
            dt=DT,
        )
        exit_ = sim.add_target(
            jps.Exit(
                [(shapely.Polygon([(9, 0), (10, 0), (10, 10), (9, 10)]), room)]
            )
        )
        route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
        for position in AGENT_POSITIONS:
            sim.add_agent(
                room.at(*position),
                route=route,
                state=jps.CollisionFreeSpeedModelState(),
            )
        for _ in range(ITERATIONS):
            sim.iterate()
    return out


@pytest.fixture
def two_region_file(tmp_path: pathlib.Path) -> tuple[pathlib.Path, int, int]:
    def rectangle(p1, p2):
        return [p1, (p1[0], p2[1]), p2, (p2[0], p1[1])]

    surface = jps.GeometryBuilder()
    ground_floor = surface.add_region(
        boundary=rectangle((0, 0), (5, 5)), height=0.0
    )
    upper_floor = surface.add_region(
        boundary=rectangle((10, 0), (15, 5)), height=3.0
    )
    surface.connect_regions(
        from_region=ground_floor,
        from_edge=((5, 0), (5, 5)),
        to_region=upper_floor,
        to_edge=((10, 0), (10, 5)),
    )
    out = tmp_path / "regions.sqlite"
    with jps.SqliteTrajectoryWriter(output_file=out) as writer:
        sim = jps.Simulation(
            model=jps.CollisionFreeSpeedModel(),
            geometry=surface.build(),
            trajectory_writer=writer,
            dt=DT,
        )
        sim.iterate()
    return out, ground_floor, upper_floor


def test_read_trajectory_file_single_region(single_region_file):
    trajectory, walkable_area = read_trajectory_file(single_region_file)

    assert isinstance(trajectory, pedpy.TrajectoryData)
    assert isinstance(walkable_area, pedpy.WalkableArea)
    assert trajectory.frame_rate == pytest.approx(1 / (DT * EVERY_NTH_FRAME))
    recorded_frames = ITERATIONS // EVERY_NTH_FRAME + 1
    assert len(trajectory.data) == recorded_frames * len(AGENT_POSITIONS)
    assert {"id", "frame", "x", "y"} <= set(trajectory.data.columns)
    assert trajectory.data["frame"].max() == recorded_frames - 1
    assert walkable_area.polygon.equals(ROOM)


def test_read_trajectory_file_accepts_str_path(single_region_file):
    trajectory, _ = read_trajectory_file(str(single_region_file))
    assert len(trajectory.data) > 0


def test_read_trajectory_file_requires_region_id_for_several_regions(
    two_region_file,
):
    path, _, _ = two_region_file
    with pytest.raises(ValueError, match="3 regions"):
        read_trajectory_file(path)


def test_read_trajectory_file_selects_region(two_region_file):
    path, ground_floor, upper_floor = two_region_file
    _, ground = read_trajectory_file(path, region_id=ground_floor.id)
    _, upper = read_trajectory_file(path, region_id=upper_floor.id)
    assert ground.polygon.equals(shapely.box(0, 0, 5, 5))
    assert upper.polygon.equals(shapely.box(10, 0, 15, 5))


def test_read_trajectory_file_unknown_region(single_region_file):
    with pytest.raises(
        jps.SqliteTrajectoryLoader.Error, match="No region with id=42"
    ):
        read_trajectory_file(single_region_file, region_id=42)


def _frames(html: str) -> list[Image.Image]:
    return [
        Image.open(io.BytesIO(base64.b64decode(frame)))
        for frame in re.findall(r'data:image/png;base64,([^"]+)', html)
    ]


def test_animation_to_html_quantizes_every_frame():
    figure, axes = plt.subplots()
    axes.set_xlim(0, 1)
    points = axes.scatter([], [], c=[], cmap="jet", vmin=0, vmax=1)
    figure.colorbar(points)

    def update(frame):
        points.set_offsets([[frame / 4, frame / 4]])
        points.set_array([frame / 4])
        return (points,)

    animation = matplotlib.animation.FuncAnimation(figure, update, frames=5)
    plt.close(figure)
    original = _frames(animation.to_jshtml())

    embedded = animation_to_html(animation).data

    frames = _frames(embedded)
    assert len(frames) == len(original) == 5
    for frame, reference in zip(frames, original):
        assert frame.mode == "P"
        assert frame.size == reference.size
    assert len(embedded) < len(animation.to_jshtml())
