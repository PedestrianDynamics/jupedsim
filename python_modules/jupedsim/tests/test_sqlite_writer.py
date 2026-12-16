# SPDX-License-Identifier: LGPL-3.0-or-later
"""Round-trip tests for SqliteTrajectoryWriter."""

import contextlib
import pathlib
import signal
import sqlite3
import subprocess
import sys
import time

import jupedsim as jps
import jupedsim.sqlite_serialization as sqlite_serialization
import numpy as np
import pytest
import shapely


def query(path, sql):
    """All rows @p sql returns from the file, read without the loader."""
    with contextlib.closing(sqlite3.connect(path)) as db:
        return db.execute(sql).fetchall()


def frame_count(path):
    with jps.SqliteTrajectoryLoader(path) as loader:
        return loader.load_frame_count()


def snapshot_iterations(path):
    """The iteration of every travel time grid in the file."""
    return [
        i
        for (i,) in query(path, "SELECT iteration FROM travel_times ORDER BY 1")
    ]


@pytest.fixture
def square_simulation(tmp_path: pathlib.Path):
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        polygon=shapely.Polygon([(0, 0), (10, 0), (10, 10), (0, 10)]),
        height=0.0,
    )
    out_filename = tmp_path / "traj.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out_filename,
        every_nth_frame=1,
    )
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=surface.build(),
        trajectory_writer=writer,
        dt=0.01,
    )
    exit_ = sim.add_target(
        jps.Exit(
            [(shapely.Polygon([(9, 0), (10, 0), (10, 10), (9, 10)]), room)]
        )
    )
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
    for x, y in [(2, 5), (3, 4), (3, 6)]:
        sim.add_agent(
            room.at(x, y),
            route=route,
            state=jps.CollisionFreeSpeedModelState(),
        )
    for _ in range(50):
        sim.iterate()
    writer.close()
    return out_filename


def test_payload_shape_and_values(square_simulation):
    with jps.SqliteTrajectoryLoader(square_simulation) as loader:
        # Iteration 0 plus 50 iterations, each recorded (every_nth_frame=1),
        # with all 3 agents still on their way to the exit.
        assert loader.load_frame_count() == 51
        frames = [loader.load_frame(frame) for frame in range(51)]

    for data in frames:
        assert [(name, data.dtype[name].str) for name in data.dtype.names] == [
            ("id", "<u8"),
            ("x", "<f4"),
            ("y", "<f4"),
            ("z", "<f4"),
            ("region_id", "<u8"),
        ]
        assert data.shape == (3,)
        assert sorted(data["id"]) == sorted(frames[0]["id"])
        assert (data["id"] > 0).all()
        assert (0 <= data["x"]).all() and (data["x"] <= 10).all()
        assert (0 <= data["y"]).all() and (data["y"] <= 10).all()
        assert (data["z"] == 0.0).all()
        assert (data["region_id"] == 0).all()


def test_rows_match_the_agents_across_blocks(
    tmp_path, u_stair_geometry, monkeypatch
):
    # Blocks end after the frame that fills them: 3 frames of 4 agents.
    monkeypatch.setattr(sqlite_serialization, "_ROWS_PER_BLOCK", 10)
    out_filename = tmp_path / "traj.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out_filename, every_nth_frame=1
    )
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=u_stair_geometry,
        trajectory_writer=writer,
    )
    ground = u_stair_geometry.region(0)
    upper = u_stair_geometry.region(1)
    exit_ = sim.add_target(
        jps.Exit([(shapely.box(3.5, 12.5, 4.5, 13.5), upper)])
    )
    route = sim.add_route([jps.FixedTransition(jps.AGENT_LOCATION, exit_)])
    # Two agents per floor, so z and region_id differ between rows.
    for region, (x, y) in [
        (ground, (2, 2)),
        (upper, (17, 2)),
        (ground, (2, 4)),
        (upper, (17, 4)),
    ]:
        sim.add_agent(region.at(x, y), route=route)

    def agents():
        return sorted(
            (
                a.id,
                *np.float32([*a.location.xy, a.location.z]),
                a.location.region_id,
            )
            for a in sim.agents()
        )

    expected = [agents()]
    for _ in range(19):
        sim.iterate()
        expected.append(agents())
    writer.close()

    assert query(
        out_filename, "SELECT first_frame, frame_count FROM trajectory"
    ) == [(0, 3), (3, 3), (6, 3), (9, 3), (12, 3), (15, 3), (18, 2)]
    with jps.SqliteTrajectoryLoader(out_filename) as loader:
        assert loader.load_frame_count() == 20
        # Backwards as well: the loader keeps the last block.
        for frame in [*range(20), *reversed(range(20))]:
            assert sorted(loader.load_frame(frame).tolist()) == expected[frame]
        by_region = {
            region_id: loader.load_region_trajectory(region_id)["frame"]["data"]
            for region_id in loader.load_region_ids()
        }
    for region_id, data in by_region.items():
        assert sorted(data.tolist()) == sorted(
            (agent_id, frame, x, y)
            for frame, rows in enumerate(expected)
            for agent_id, x, y, _, region in rows
            if region == region_id
        )


def test_frames_without_agents(tmp_path, monkeypatch):
    monkeypatch.setattr(sqlite_serialization, "_FRAMES_PER_BLOCK", 4)
    out = tmp_path / "empty.sqlite"
    with jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=2
    ) as writer:
        _square_simulation(writer).iterate(10)
    assert query(out, "SELECT first_frame, frame_count FROM trajectory") == [
        (0, 4),
        (4, 2),
    ]
    with jps.SqliteTrajectoryLoader(out) as loader:
        assert loader.load_frame_count() == 6
        assert len(loader.load_frame(5)) == 0
        assert len(loader.load_region_trajectory(0)["frame"]["data"]) == 0


def test_an_existing_file_and_its_journal_are_replaced(tmp_path):
    out = tmp_path / "again.sqlite"
    journal = tmp_path / "again.sqlite-journal"
    out.write_bytes(b"something else")
    journal.write_bytes(b"left by a killed process")
    for _ in range(2):
        with jps.SqliteTrajectoryWriter(
            output_file=out, every_nth_frame=1
        ) as writer:
            _square_simulation(writer).iterate(3)
        assert frame_count(out) == 4
    assert [p.name for p in tmp_path.iterdir()] == [out.name]


def test_a_failing_header_leaves_no_file(tmp_path, monkeypatch):
    out = tmp_path / "header.sqlite"
    writer = jps.SqliteTrajectoryWriter(output_file=out)
    sim = _square_simulation(writer)

    def fail():
        raise RuntimeError("boom")

    monkeypatch.setattr(sqlite_serialization, "get_build_info", fail)
    with pytest.raises(RuntimeError, match="boom"):
        sim.iterate()
    assert list(tmp_path.iterdir()) == []


def test_a_file_can_be_read_while_it_is_written(tmp_path, monkeypatch):
    monkeypatch.setattr(sqlite_serialization, "_FRAMES_PER_BLOCK", 2)
    out = tmp_path / "live.sqlite"
    with jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1
    ) as writer:
        sim = _square_simulation(writer)
        sim.iterate(4)
        with jps.SqliteTrajectoryLoader(out) as loader:
            assert loader.load_frame_count() == 4  # frame 4 is buffered
            sim.iterate()
            assert loader.load_frame_count() == 6
            assert len(loader.load_frame(5)) == 0


def test_a_failed_write_leaves_no_gap(tmp_path, monkeypatch):
    monkeypatch.setattr(sqlite_serialization, "_FRAMES_PER_BLOCK", 2)
    out = tmp_path / "full.sqlite"
    with jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1
    ) as writer:
        sim = _square_simulation(writer)
        sim.iterate(2)
        writer._db.execute("PRAGMA query_only = ON")
        with pytest.raises(sqlite3.OperationalError):
            sim.iterate()
        writer._db.execute("PRAGMA query_only = OFF")
        sim.iterate()
    assert query(out, "SELECT first_frame, frame_count FROM trajectory") == [
        (0, 2),
        (2, 3),
    ]


def test_a_killed_process_leaves_a_loadable_file(tmp_path):
    out = tmp_path / "killed.sqlite"
    script = """
import pathlib, sys
import jupedsim as jps, shapely
import jupedsim.sqlite_serialization as s
s._FRAMES_PER_BLOCK = 2
geo = jps.GeometryBuilder()
geo.add_region(polygon=shapely.box(0, 0, 5, 5), height=0.0)
sim = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(),
    geometry=geo.build(),
    trajectory_writer=jps.SqliteTrajectoryWriter(
        output_file=pathlib.Path(sys.argv[1]), every_nth_frame=1
    ),
)
while True:
    sim.iterate()
    if sim.iteration_count() == 20:
        print("running", flush=True)
"""
    process = subprocess.Popen(
        [sys.executable, "-c", script, str(out)], stdout=subprocess.PIPE
    )
    try:
        assert process.stdout.readline().strip() == b"running"
        time.sleep(0.1)
    finally:
        process.kill()
        process.communicate()
    if sys.platform != "win32":
        assert process.returncode == -signal.SIGKILL
    count = frame_count(out)
    assert count >= 20 and count % 2 == 0
    assert query(out, "PRAGMA integrity_check") == [("ok",)]


def test_metadata(square_simulation):
    meta = dict(query(square_simulation, "SELECT key, value FROM meta"))
    assert meta.keys() == {
        "schema_version",
        "producer",
        "producer_version",
        "dt",
        "every_nth_frame",
        "created",
    }
    assert meta["producer"] == "JuPedSim"
    assert meta["schema_version"] == 3
    assert meta["dt"] == 0.01
    assert meta["every_nth_frame"] == 1


def test_close_is_idempotent(tmp_path):
    surface = jps.GeometryBuilder()
    surface.add_region(
        polygon=shapely.Polygon([(0, 0), (5, 0), (5, 5), (0, 5)]), height=0.0
    )
    out = tmp_path / "empty.sqlite"
    writer = jps.SqliteTrajectoryWriter(output_file=out, every_nth_frame=1)
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=surface.build(),
        trajectory_writer=writer,
        dt=0.01,
    )
    for _ in range(3):
        sim.iterate()
    writer.close()
    writer.close()  # second call must not raise


def test_close_without_begin_writing(tmp_path):
    """Closing an unused writer must not raise (no file is open)."""
    out = tmp_path / "untouched.sqlite"
    writer = jps.SqliteTrajectoryWriter(output_file=out, every_nth_frame=1)
    writer.close()
    assert not out.exists()


def test_mesh(square_simulation):
    # The 10x10 square is triangulated into 2 triangles over its 4 corners.
    with jps.SqliteTrajectoryLoader(square_simulation) as loader:
        mesh = loader.load_mesh()
    corners = {tuple(vertex) for vertex in mesh.vertices.tolist()}
    assert corners == {(0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0)}
    assert mesh.vertices.shape == (4, 3)
    assert mesh.triangles.shape == (2, 3)
    assert set(mesh.triangles.flat) == {0, 1, 2, 3}
    assert mesh.region_ids.tolist() == [0, 0]


def test_regions_round_trip(tmp_path):
    """Two floors joined by stairs are written to the file and read back."""

    def rectangle(p1, p2):
        return [p1, (p1[0], p2[1]), p2, (p2[0], p1[1])]

    surface = jps.GeometryBuilder()
    ground_floor = surface.add_region(
        boundary=rectangle((0, 0), (5, 5)), height=0.0
    )
    upper_floor = surface.add_region(
        boundary=rectangle((10, 0), (15, 5)), height=3.0
    )
    stairs = surface.connect_regions(
        from_region=ground_floor,
        from_edge=((5, 0), (5, 5)),
        to_region=upper_floor,
        to_edge=((10, 0), (10, 5)),
    )
    expected = {
        ground_floor.id: shapely.box(0, 0, 5, 5),
        upper_floor.id: shapely.box(10, 0, 15, 5),
        stairs.id: shapely.box(5, 0, 10, 5),
    }

    out = tmp_path / "regions.sqlite"
    writer = jps.SqliteTrajectoryWriter(output_file=out, every_nth_frame=1)
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=surface.build(),
        trajectory_writer=writer,
        dt=0.01,
    )
    sim.iterate()
    writer.close()

    read = {
        region_id: shapely.from_wkt(wkt)
        for region_id, wkt in query(out, "SELECT id, wkt FROM regions")
    }
    with jps.SqliteTrajectoryLoader(out) as loader:
        triangle_regions = loader.load_mesh().region_ids
    assert read.keys() == expected.keys()
    for region_id, polygon in expected.items():
        assert read[region_id].equals(polygon), region_id

    # Every region owns at least one triangle of the mesh.
    assert set(triangle_regions.tolist()) == set(expected)


def _room(sim):
    return sim.geometry.region(0)


def _square_simulation(writer):
    surface = jps.GeometryBuilder()
    surface.add_region(
        polygon=shapely.Polygon([(0, 0), (5, 0), (5, 5), (0, 5)]), height=0.0
    )
    return jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=surface.build(),
        trajectory_writer=writer,
        dt=0.01,
    )


def test_with_block_closes_writer(tmp_path):
    out = tmp_path / "with.sqlite"
    with jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1
    ) as writer:
        assert isinstance(writer, jps.SqliteTrajectoryWriter)
        sim = _square_simulation(writer)
        for _ in range(3):
            sim.iterate()

    # The frames are only written on close: 0..3.
    assert frame_count(out) == 4
    writer.close()  # closing again after the block must not raise


def test_with_block_closes_writer_on_exception(tmp_path):
    out = tmp_path / "raised.sqlite"
    with pytest.raises(RuntimeError, match="boom"):
        with jps.SqliteTrajectoryWriter(
            output_file=out, every_nth_frame=1
        ) as writer:
            sim = _square_simulation(writer)
            sim.iterate()
            raise RuntimeError("boom")

    assert frame_count(out) == 2


@pytest.mark.parametrize("cells_per_block", [None, 60, 1])
def test_travel_times_round_trip(tmp_path, monkeypatch, cells_per_block):
    """Every waypoint and exit gets one grid per region, in one block or several."""
    if cells_per_block is not None:
        monkeypatch.setattr(
            sqlite_serialization, "_CELLS_PER_BLOCK", cells_per_block
        )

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

    out = tmp_path / "travel_times.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    )
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=surface.build(),
        trajectory_writer=writer,
        dt=0.01,
    )
    exit_ = sim.add_target(
        jps.Exit([(rectangle((14, 0), (15, 5)), upper_floor)])
    )
    sim.iterate()
    # Added after the last iteration, still written on close.
    waypoint = sim.add_target(
        jps.Waypoint([(rectangle((1, 1), (2, 2)), ground_floor)])
    )
    writer.close()

    # The exit was added before the first iteration, the waypoint after it.
    assert query(
        out,
        "SELECT DISTINCT iteration, target_id, region_id FROM travel_times "
        "ORDER BY 1, 2, 3",
    ) == [
        (iteration, target, region)
        for iteration, target in [(0, exit_.id), (1, waypoint.id)]
        for region in range(sim.geometry.region_count())
    ]
    blocks = query(out, "SELECT width, row_count FROM travel_times")
    grid_count = 2 * sim.geometry.region_count()
    if cells_per_block is None:
        assert len(blocks) == grid_count
    else:
        assert len(blocks) > grid_count
        assert all(
            rows == 1 or width * rows <= cells_per_block
            for width, rows in blocks
        )
    with jps.SqliteTrajectoryLoader(out) as loader:
        for target in (exit_, waypoint):
            stored = loader.load_travel_times(target.id)
            for region, expected in sim.travel_times(target).items():
                grid = stored[region.id]
                assert grid.origin == expected.origin
                assert (grid.width, grid.height) == (
                    expected.width,
                    expected.height,
                )
                assert grid.cell_size == expected.cell_size
                np.testing.assert_array_equal(
                    grid.values, expected.values.astype("<f4")
                )
                np.testing.assert_array_equal(
                    grid.directions, expected.directions.astype("<f4")
                )


def test_travel_times_are_not_written_by_default(square_simulation):
    with jps.SqliteTrajectoryLoader(square_simulation) as loader:
        assert not loader.has_travel_times()


def test_travel_times_without_targets(tmp_path):
    out = tmp_path / "no_targets.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    )
    sim = _square_simulation(writer)
    sim.iterate()
    writer.close()

    with jps.SqliteTrajectoryLoader(out) as loader:
        assert loader.has_travel_times()
        assert loader.load_travel_time_target_ids() == []


def _travel_time_simulation(writer):
    sim = _square_simulation(writer)
    sim.add_target(jps.Exit([([(4, 0), (5, 0), (5, 5), (4, 5)], _room(sim))]))
    return sim


def test_changes_after_the_last_iteration_are_skipped_when_the_with_block_fails(
    tmp_path,
):
    out = tmp_path / "failed.sqlite"
    with pytest.raises(RuntimeError, match="boom"):
        with jps.SqliteTrajectoryWriter(
            output_file=out, every_nth_frame=1, write_travel_times=True
        ) as writer:
            sim = _travel_time_simulation(writer)
            sim.iterate()
            _halve_default_speed(sim)
            raise RuntimeError("boom")

    # Only the snapshot from the start: the change came after iteration 1.
    assert snapshot_iterations(out) == [0]
    # The trajectory is complete: frames 0 and 1.
    assert frame_count(out) == 2


def test_closing_the_simulation_writes_travel_times_before_freeing_them(
    tmp_path,
):
    out = tmp_path / "nested.sqlite"
    with jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    ) as writer:
        with _travel_time_simulation(writer) as sim:
            sim.iterate()
            _halve_default_speed(sim)

    assert snapshot_iterations(out) == [0, 1]


def test_changes_after_the_last_iteration_are_skipped_when_the_simulation_with_block_fails(
    tmp_path,
):
    out = tmp_path / "nested_failed.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    )
    with pytest.raises(RuntimeError, match="boom"):
        with _travel_time_simulation(writer) as sim:
            sim.iterate()
            _halve_default_speed(sim)
            raise RuntimeError("boom")

    assert snapshot_iterations(out) == [0]
    assert frame_count(out) == 2


def test_an_interrupted_snapshot_leaves_a_loadable_file(tmp_path, monkeypatch):
    out = tmp_path / "partial.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    )
    sim = _travel_time_simulation(writer)
    sim.add_target(jps.Exit([([(0, 0), (1, 0), (1, 5), (0, 5)], _room(sim))]))
    sim.iterate()
    _halve_default_speed(sim)  # both exits use the default

    real = jps.Simulation.travel_times
    calls = []

    def fail_on_second_target(self, target):
        calls.append(target)
        if len(calls) == 2:
            raise jps.SimulationError("solver failed")
        return real(self, target)

    monkeypatch.setattr(jps.Simulation, "travel_times", fail_on_second_target)
    with pytest.raises(jps.SimulationError, match="solver failed"):
        writer.close()
    first, second = calls

    with jps.SqliteTrajectoryLoader(out) as loader:
        assert loader.load_travel_time_iterations(first.id) == [0, 1]
        assert loader.load_travel_time_iterations(second.id) == [0]
    assert frame_count(out) == 2


def _halve_default_speed(sim):
    grid = sim.default_speed_fields()[_room(sim)]
    sim.set_default_speed_field(_room(sim), grid.values * 0.5)


def _iterations(path, target):
    with jps.SqliteTrajectoryLoader(path) as loader:
        return loader.load_travel_time_iterations(target.id)


def test_travel_times_are_recorded_when_speed_fields_change(tmp_path):
    out = tmp_path / "dynamic.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=4, write_travel_times=True
    )
    sim = _square_simulation(writer)
    left = sim.add_target(
        jps.Exit([([(0, 0), (1, 0), (1, 5), (0, 5)], _room(sim))])
    )
    right = sim.add_target(
        jps.Exit([([(4, 0), (5, 0), (5, 5), (4, 5)], _room(sim))])
    )
    expected = {(left, 0): sim.travel_times(left)[_room(sim)].values}
    sim.iterate(3)
    # Not on a recorded frame: snapshots don't wait for one.
    slow = sim.default_speed_fields()[_room(sim)].values * 0.5
    sim.set_custom_speed_field(left, _room(sim), slow)
    sim.iterate()
    expected[(left, 3)] = sim.travel_times(left)[_room(sim)].values
    sim.iterate(2)
    # Two changes before one iteration make one snapshot.
    sim.set_custom_speed_field(left, _room(sim), slow * 0.5)
    sim.clear_custom_speed_field(left, _room(sim))
    sim.iterate()
    expected[(left, 6)] = sim.travel_times(left)[_room(sim)].values
    writer.close()

    assert _iterations(out, left) == [0, 3, 6]
    assert _iterations(out, right) == [0]
    with jps.SqliteTrajectoryLoader(out) as loader:
        for (target, iteration), values in expected.items():
            np.testing.assert_array_equal(
                loader.load_travel_times(target.id, iteration)[0].values,
                values.astype("<f4"),
            )
        # Between snapshots the earlier one is in effect, without one the last.
        np.testing.assert_array_equal(
            loader.load_travel_times(left.id, 5)[0].values,
            expected[(left, 3)].astype("<f4"),
        )
        np.testing.assert_array_equal(
            loader.load_travel_times(left.id)[0].values,
            expected[(left, 6)].astype("<f4"),
        )
    np.testing.assert_array_equal(
        expected[(left, 0)], expected[(left, 6)]
    )  # back on the default
    assert not np.array_equal(expected[(left, 0)], expected[(left, 3)])


def test_a_default_speed_change_skips_targets_with_their_own_field(tmp_path):
    out = tmp_path / "default.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    )
    sim = _square_simulation(writer)
    own = sim.add_target(
        jps.Exit([([(0, 0), (1, 0), (1, 5), (0, 5)], _room(sim))])
    )
    default = sim.add_target(
        jps.Exit([([(4, 0), (5, 0), (5, 5), (4, 5)], _room(sim))])
    )
    sim.set_custom_speed_field(
        own, _room(sim), sim.default_speed_fields()[_room(sim)].values
    )
    sim.iterate()
    _halve_default_speed(sim)
    sim.iterate()
    # Clearing a field the target does not have changes nothing.
    sim.clear_custom_speed_field(default, _room(sim))
    sim.iterate()
    writer.close()

    assert _iterations(out, own) == [0]
    assert _iterations(out, default) == [0, 1]


def test_without_changes_no_snapshots_are_added(tmp_path):
    out = tmp_path / "static.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    )
    sim = _travel_time_simulation(writer)
    sim.iterate(5)
    writer.close()

    assert snapshot_iterations(out) == [0]


def test_every_nth_travel_time_field_keeps_the_first_and_every_nth_change(
    tmp_path,
):
    out = tmp_path / "every_nth.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out,
        every_nth_frame=1,
        write_travel_times=True,
        every_nth_travel_time_field=2,
    )
    sim = _square_simulation(writer)
    exit_ = sim.add_target(
        jps.Exit([([(4, 0), (5, 0), (5, 5), (4, 5)], _room(sim))])
    )
    sim.iterate()
    later = sim.add_target(
        jps.Exit([([(0, 0), (1, 0), (1, 5), (0, 5)], _room(sim))])
    )
    # Five changes, at iterations 1..5; the later target's first field is its own.
    base = sim.default_speed_fields()[_room(sim)].values
    for factor in [0.5, 1.0, 0.5, 1.0, 0.5]:
        sim.set_default_speed_field(_room(sim), base * factor)
        sim.iterate()
    writer.close()

    assert _iterations(out, exit_) == [0, 2, 4]
    assert _iterations(out, later) == [1, 3, 5]
    with jps.SqliteTrajectoryLoader(out) as loader:
        assert loader.load_every_nth_travel_time_field() == 2


def test_every_nth_travel_time_field_has_to_be_positive(tmp_path):
    with pytest.raises(
        jps.TrajectoryWriter.Error, match="every_nth_travel_time_field"
    ):
        jps.SqliteTrajectoryWriter(
            output_file=tmp_path / "x.sqlite", every_nth_travel_time_field=0
        )
