# SPDX-License-Identifier: LGPL-3.0-or-later
"""SqliteTrajectoryLoader unit tests."""

import contextlib
import sqlite3
import sys

import jupedsim as jps
import numpy as np
import pandas as pd
import pytest

if sys.version_info >= (3, 14):
    from compression import zstd
else:
    from backports import zstd

WKT = "POLYGON ((0 0, 10 0, 10 10, 0 10, 0 0))"


def encode(values, dtype):
    """An array as the module docs describe it, not using the writer's code."""
    data = np.array(values, dtype=dtype).tobytes()
    size = np.dtype(dtype).itemsize
    return zstd.compress(b"".join(data[i::size] for i in range(size)))


@contextlib.contextmanager
def edit(path):
    """The database at @p path, to change it without the writer."""
    with contextlib.closing(sqlite3.connect(path)) as db, db:
        yield db


@pytest.fixture
def sample(tmp_path):
    """A file with the frames 0 to 4 in two blocks. Agent 7 is in region 1337 in
    all of them, agent 8 from frame 2 on and in region 1338 in frame 4."""
    path = tmp_path / "sample.sqlite"
    with edit(path) as db:
        db.execute("CREATE TABLE meta (key, value)")
        db.executemany(
            "INSERT INTO meta VALUES (?, ?)",
            [
                ("producer", "JuPedSim"),
                ("schema_version", 3),
                ("dt", 0.01),
                ("every_nth_frame", 5),
            ],
        )
        db.execute("CREATE TABLE regions (id, wkt)")
        db.executemany(
            "INSERT INTO regions VALUES (?, ?)", [(1337, WKT), (1338, WKT)]
        )
        db.execute("CREATE TABLE arrays (name, dtype, shape, data)")
        db.execute(
            "INSERT INTO arrays VALUES (?, ?, ?, ?)",
            (
                "mesh/vertices",
                "<f4",
                "[2, 3]",
                encode([0, 1, 2, 3, 4, 5], "<f4"),
            ),
        )
        db.execute(
            "CREATE TABLE trajectory "
            "(first_frame, frame_count, offsets, id, x, y, z, region_id)"
        )
        for first_frame, offsets, ids, x, region_ids in [
            (0, [0, 1, 2, 4], [7, 7, 7, 8], [0, 1, 2, 12], [1337] * 4),
            (3, [0, 2, 4], [7, 8, 7, 8], [3, 13, 4, 14], [1337] * 3 + [1338]),
        ]:
            db.execute(
                "INSERT INTO trajectory VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    first_frame,
                    len(offsets) - 1,
                    encode(offsets, "<u8"),
                    encode(ids, "<u8"),
                    encode(x, "<f4"),
                    encode([5.5] * len(x), "<f4"),
                    encode([3] * len(x), "<f4"),
                    encode(region_ids, "<u8"),
                ),
            )
    return path


@pytest.mark.parametrize(
    "statement, message",
    [
        (
            "DELETE FROM meta WHERE key = 'schema_version'",
            "Metadata 'schema_version' missing",
        ),
        (
            "UPDATE meta SET value = 's' WHERE key = 'schema_version'",
            "Metadata 'schema_version' cannot be cast",
        ),
        (
            "UPDATE meta SET value = 1 WHERE key = 'schema_version'",
            "Unexpected schema version in file",
        ),
        (
            "DELETE FROM meta WHERE key = 'producer'",
            "Metadata 'producer' missing",
        ),
        (
            "UPDATE meta SET value = 'JuPedZim' WHERE key = 'producer'",
            "Not a JuPedSim SQLite file",
        ),
        ("DELETE FROM meta WHERE key = 'dt'", "Metadata 'dt' missing"),
        (
            "UPDATE meta SET value = 0 WHERE key = 'dt'",
            "Metadata 'dt' has to be > 0",
        ),
        (
            "DELETE FROM meta WHERE key = 'every_nth_frame'",
            "Metadata 'every_nth_frame' missing",
        ),
        (
            "UPDATE meta SET value = 0 WHERE key = 'every_nth_frame'",
            "Metadata 'every_nth_frame' has to be > 0",
        ),
        # What a file of JuPedSim 1.x looks like to the loader.
        ("ALTER TABLE meta RENAME TO metadata", "written by JuPedSim 1.x"),
        ("DROP TABLE trajectory", "Table 'trajectory' missing"),
        ("DROP TABLE regions", "Table 'regions' missing"),
        ("DROP TABLE arrays", "Table 'arrays' missing"),
        (
            "ALTER TABLE trajectory DROP COLUMN z",
            "Table 'trajectory' has wrong columns",
        ),
        (
            "ALTER TABLE regions ADD COLUMN height",
            "Table 'regions' has wrong columns",
        ),
    ],
)
def test_loading_fails_nicely(sample, statement, message) -> None:
    with edit(sample) as db:
        db.execute(statement)
    with pytest.raises(jps.SqliteTrajectoryLoader.Error, match=message):
        jps.SqliteTrajectoryLoader(sample)
    # Fails on Windows if the loader left its handle open.
    sample.unlink()


def test_loading_a_file_of_another_format(tmp_path) -> None:
    path = tmp_path / "sample.h5"
    path.write_bytes(b"\x89HDF\r\n\x1a\n" + bytes(1000))
    with pytest.raises(
        jps.SqliteTrajectoryLoader.Error, match="not a database"
    ):
        jps.SqliteTrajectoryLoader(path)


def test_loading_a_missing_file_does_not_create_it(tmp_path) -> None:
    path = tmp_path / "missing.sqlite"
    with pytest.raises(FileNotFoundError):
        jps.SqliteTrajectoryLoader(path)
    assert not path.exists()


def test_loading_context_manager_closes_file(sample) -> None:
    with jps.SqliteTrajectoryLoader(sample) as loader:
        assert loader.load_region_ids() == [1337, 1338]
    loader.close()  # closing again must not raise
    with pytest.raises(sqlite3.ProgrammingError):
        loader.load_region_ids()


def test_loading_unknown_region_reports_id(sample) -> None:
    with (
        jps.SqliteTrajectoryLoader(sample) as loader,
        pytest.raises(
            jps.SqliteTrajectoryLoader.Error, match="No region with id=42"
        ),
    ):
        loader.load_region_trajectory(42)


def test_loading_create_pd_dataframe(sample) -> None:
    with jps.SqliteTrajectoryLoader(sample) as loader:
        res = loader.load_region_trajectory(1337)
        other = loader.load_region_trajectory(1338)
    columns = ["id", "frame", "x", "y"]
    assert res["frame"]["columns"] == columns
    assert res["frame"]["data"].dtype.names == tuple(columns)
    frame = pd.DataFrame(**res["frame"])
    assert list(frame.columns) == columns
    assert frame.to_numpy().tolist() == [
        [7, 0, 0, 5.5],
        [7, 1, 1, 5.5],
        [7, 2, 2, 5.5],
        [8, 2, 12, 5.5],
        [7, 3, 3, 5.5],
        [8, 3, 13, 5.5],
        [7, 4, 4, 5.5],
    ]
    assert res["wkt"] == WKT
    assert res["fps"] == 20
    assert other["frame"]["data"].tolist() == [(8, 4, 14, 5.5)]


def test_loading_frames(sample) -> None:
    with jps.SqliteTrajectoryLoader(sample) as loader:
        assert loader.delta_time() == 0.01
        assert loader.every_nth_frame() == 5
        assert loader.load_frame_count() == 5
        assert loader.load_frame(4).tolist() == [
            (7, 4, 5.5, 3, 1337),
            (8, 14, 5.5, 3, 1338),
        ]
        assert loader.load_frame(0).tolist() == [(7, 0, 5.5, 3, 1337)]
        # A caller may change what it got.
        loader.load_frame(0)["x"] = 99
        assert loader.load_frame(0)["x"].tolist() == [0]
        for frame in (-1, 5):
            with pytest.raises(
                jps.SqliteTrajectoryLoader.Error,
                match=f"No frame {frame}, the file holds 5 frames",
            ):
                loader.load_frame(frame)


def test_loading_the_mesh(sample) -> None:
    with jps.SqliteTrajectoryLoader(sample) as loader:
        with pytest.raises(
            jps.SqliteTrajectoryLoader.Error,
            match="Array 'mesh/triangles' missing",
        ):
            loader.load_mesh()
        with edit(sample) as db:
            db.executemany(
                "INSERT INTO arrays VALUES (?, ?, ?, ?)",
                [
                    (
                        "mesh/triangles",
                        "<u8",
                        "[1, 3]",
                        encode([0, 1, 0], "<u8"),
                    ),
                    ("mesh/regions", "<u8", "[1]", encode([1337], "<u8")),
                ],
            )
        mesh = loader.load_mesh()
    assert mesh.vertices.tolist() == [[0, 1, 2], [3, 4, 5]]
    assert mesh.triangles.tolist() == [[0, 1, 0]]
    assert mesh.region_ids.tolist() == [1337]


def _rectangle(p1, p2):
    return [p1, (p1[0], p2[1]), p2, (p2[0], p1[1])]


@pytest.fixture
def travel_time_file(tmp_path):
    """Two floors joined by a seam, an exit upstairs and a waypoint downstairs,
    written with travel times. Returns the file, the simulation and the ids of
    the targets."""
    surface = jps.GeometryBuilder()
    ground_floor = surface.add_region(
        boundary=_rectangle((0, 0), (5, 5)), height=0.0
    )
    upper_floor = surface.add_region(
        boundary=_rectangle((10, 0), (15, 5)), height=3.0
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
        jps.Exit([(_rectangle((14, 0), (15, 5)), upper_floor)])
    )
    waypoint = sim.add_target(
        jps.Waypoint([(_rectangle((1, 1), (2, 2)), ground_floor)])
    )
    sim.iterate()
    writer.close()
    return out, sim, sorted([exit_.id, waypoint.id])


def test_loading_travel_times_round_trip(
    travel_time_file,
) -> None:
    path, sim, target_ids = travel_time_file
    with jps.SqliteTrajectoryLoader(path) as loader:
        assert loader.has_travel_times()
        assert loader.load_travel_time_target_ids() == target_ids
        loaded = {
            target: loader.load_travel_times(target) for target in target_ids
        }

    for target in target_ids:
        expected = sim.travel_times(sim.target(target))
        assert list(loaded[target]) == [region.id for region in expected]
        for region_id, grid in loaded[target].items():
            want = expected[sim.geometry.region(region_id)]
            assert grid.origin == want.origin
            assert (grid.width, grid.height) == (want.width, want.height)
            assert grid.cell_size == want.cell_size
            assert grid.extent == pytest.approx(want.extent)
            assert grid.values.dtype.str == "<f4"
            np.testing.assert_array_equal(
                grid.values, want.values.astype("<f4")
            )
            np.testing.assert_array_equal(
                grid.directions, want.directions.astype("<f4")
            )


def test_loading_without_travel_times(sample) -> None:
    with jps.SqliteTrajectoryLoader(sample) as loader:
        assert not loader.has_travel_times()
        with pytest.raises(
            jps.SqliteTrajectoryLoader.Error, match="holds no travel times"
        ):
            loader.load_travel_time_target_ids()
        with pytest.raises(
            jps.SqliteTrajectoryLoader.Error, match="holds no travel times"
        ):
            loader.load_travel_times(0)


def test_loading_travel_times_unknown_target_reports_id(
    travel_time_file,
) -> None:
    path, _, target_ids = travel_time_file
    # Target ids are counted across all simulations of the process.
    unknown = max(target_ids) + 1
    with (
        jps.SqliteTrajectoryLoader(path) as loader,
        pytest.raises(
            jps.SqliteTrajectoryLoader.Error,
            match=rf"No travel times for target_id={unknown}$",
        ),
    ):
        loader.load_travel_times(unknown)


def test_loading_travel_times_before_the_first_snapshot(
    travel_time_file,
) -> None:
    path, sim, target_ids = travel_time_file
    with jps.SqliteTrajectoryLoader(path) as loader:
        assert loader.load_travel_time_iterations(target_ids[0]) == [0]
        assert list(loader.load_travel_times(target_ids[0], 7)) == [
            region.id for region in sim.travel_times(sim.target(target_ids[0]))
        ]
        unknown = max(target_ids) + 1
        with pytest.raises(
            jps.SqliteTrajectoryLoader.Error,
            match=rf"No travel times for target_id={unknown}$",
        ):
            loader.load_travel_time_iterations(unknown)


def test_loading_travel_times_of_a_target_added_later(
    tmp_path,
) -> None:
    surface = jps.GeometryBuilder()
    room = surface.add_region(boundary=_rectangle((0, 0), (5, 5)), height=0.0)
    out = tmp_path / "later.sqlite"
    writer = jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    )
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=surface.build(),
        trajectory_writer=writer,
        dt=0.01,
    )
    sim.iterate(2)
    exit_ = sim.add_target(jps.Exit([(_rectangle((4, 0), (5, 5)), room)]))
    sim.iterate()
    writer.close()
    with jps.SqliteTrajectoryLoader(out) as loader:
        assert loader.load_travel_time_iterations(exit_.id) == [2]
        assert list(loader.load_travel_times(exit_.id, 2)) == [room.id]
        with pytest.raises(
            jps.SqliteTrajectoryLoader.Error,
            match=rf"No travel times for target_id={exit_.id} at iteration 1, the first are from iteration 2",
        ):
            loader.load_travel_times(exit_.id, 1)


@pytest.mark.parametrize(
    "statement, message",
    [
        (
            "ALTER TABLE travel_times DROP COLUMN directions",
            "Table 'travel_times' has wrong columns",
        ),
        (
            "DELETE FROM meta WHERE key = 'every_nth_travel_time_field'",
            "Metadata 'every_nth_travel_time_field' missing",
        ),
        (
            "UPDATE meta SET value = 0 "
            "WHERE key = 'every_nth_travel_time_field'",
            "Metadata 'every_nth_travel_time_field' has to be > 0",
        ),
    ],
)
def test_loading_rejects_broken_travel_times(
    travel_time_file, statement, message
) -> None:
    path, _, _ = travel_time_file
    with edit(path) as db:
        db.execute(statement)
    with pytest.raises(jps.SqliteTrajectoryLoader.Error, match=message):
        jps.SqliteTrajectoryLoader(path)
