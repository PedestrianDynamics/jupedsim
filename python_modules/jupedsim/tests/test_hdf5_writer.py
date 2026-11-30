# SPDX-License-Identifier: LGPL-3.0-or-later
"""Round-trip tests for Hdf5TrajectoryWriter."""

import pathlib

import h5py
import jupedsim as jps
import numpy as np
import pytest
import shapely


@pytest.fixture
def square_simulation(tmp_path: pathlib.Path):
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        polygon=shapely.Polygon([(0, 0), (10, 0), (10, 10), (0, 10)]),
        height=0.0,
    )
    out_filename = tmp_path / "traj.h5"
    writer = jps.Hdf5TrajectoryWriter(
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
    with h5py.File(square_simulation, "r") as hf:
        data = hf["trajectory"][:]
        offsets = hf["frame_offsets"][:]

    assert data.dtype.names == ("frame", "id", "x", "y", "z", "region_id")
    assert [data.dtype[name].str for name in data.dtype.names] == [
        "<u8",
        "<u8",
        "<f4",
        "<f4",
        "<f4",
        "<u8",
    ]

    # Iteration 0 plus 50 iterations, each recorded (every_nth_frame=1),
    # with all 3 agents still on their way to the exit.
    frame_count = 51
    assert data.shape == (frame_count * 3,)

    # frame_offsets holds the start row of every frame plus a final end marker.
    assert offsets.shape == (frame_count + 1,)
    assert offsets[0] == 0
    assert offsets[-1] == data.shape[0]
    for frame in range(frame_count):
        rows = data[offsets[frame] : offsets[frame + 1]]
        assert (rows["frame"] == frame).all()
        assert sorted(rows["id"]) == sorted(data[:3]["id"])

    assert (data["id"] > 0).all()
    assert (0 <= data["x"]).all() and (data["x"] <= 10).all()
    assert (0 <= data["y"]).all() and (data["y"] <= 10).all()
    assert (data["z"] == 0.0).all()
    assert (data["region_id"] == 0).all()


def test_rows_match_the_agents_across_buffer_flushes(
    tmp_path, u_stair_geometry
):
    out_filename = tmp_path / "traj.h5"
    writer = jps.Hdf5TrajectoryWriter(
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

    def rows(frame):
        return [
            (frame, a.id, *a.location.xy, a.location.z, a.location.region_id)
            for a in sim.agents()
        ]

    # 4 agents do not divide the buffer, so frames straddle its flushes.
    assert writer._records_to_cache % 4 != 0
    frame_count = writer._records_to_cache // 4 + 10
    expected = rows(0)
    for frame in range(1, frame_count):
        sim.iterate()
        expected += rows(frame)
    writer.close()

    with h5py.File(out_filename, "r") as hf:
        data = hf["trajectory"][:]
    assert data.shape == (frame_count * 4,)
    expected = np.array(expected, dtype=writer.trajectory_dtype())
    by_frame_and_id = ["frame", "id"]
    assert (
        np.sort(data, order=by_frame_and_id)
        == np.sort(expected, order=by_frame_and_id)
    ).all()


def test_metadata_attributes(square_simulation):
    with h5py.File(square_simulation, "r") as hf:
        for key in (
            "schema_version",
            "producer",
            "dt",
            "every_nth_frame",
            "created",
        ):
            assert key in hf.attrs, f"missing root attribute '{key}'"
        assert hf.attrs["producer"] == "JuPedSim"
        assert hf.attrs["schema_version"] == 2


def test_close_is_idempotent(tmp_path):
    surface = jps.GeometryBuilder()
    surface.add_region(
        polygon=shapely.Polygon([(0, 0), (5, 0), (5, 5), (0, 5)]), height=0.0
    )
    out = tmp_path / "empty.h5"
    writer = jps.Hdf5TrajectoryWriter(output_file=out, every_nth_frame=1)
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
    """Closing an unused writer must not raise (no /trajectory dataset)."""
    out = tmp_path / "untouched.h5"
    writer = jps.Hdf5TrajectoryWriter(output_file=out, every_nth_frame=1)
    writer.close()
    assert not out.exists()


def test_mesh(square_simulation):
    # The 10x10 square is triangulated into 2 triangles over its 4 corners.
    with h5py.File(square_simulation, "r") as hf:
        assert hf["mesh/vertices"].shape == (4, 3)
        assert hf["mesh/triangles"].shape == (2, 3)
        assert hf["mesh/regions"].shape == (2,)
        assert (hf["mesh/regions"][:] == 0).all()


def test_regions_round_trip(tmp_path):
    """Two floors joined by stairs are written to /regions and read back."""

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

    out = tmp_path / "regions.h5"
    writer = jps.Hdf5TrajectoryWriter(output_file=out, every_nth_frame=1)
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=surface.build(),
        trajectory_writer=writer,
        dt=0.01,
    )
    sim.iterate()
    writer.close()

    with h5py.File(out, "r") as hf:
        regions = hf["regions"][:]
        triangle_regions = hf["mesh/regions"][:]

    assert regions.dtype.names == ("id", "wkt")
    read = {
        int(row["id"]): shapely.from_wkt(row["wkt"].decode()) for row in regions
    }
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
    out = tmp_path / "with.h5"
    with jps.Hdf5TrajectoryWriter(output_file=out, every_nth_frame=1) as writer:
        assert isinstance(writer, jps.Hdf5TrajectoryWriter)
        sim = _square_simulation(writer)
        for _ in range(3):
            sim.iterate()

    # The frame index is only written on close: frames 0..3 plus end marker.
    with h5py.File(out, "r") as hf:
        assert hf["frame_offsets"].shape == (5,)
    writer.close()  # closing again after the block must not raise


def test_with_block_closes_writer_on_exception(tmp_path):
    out = tmp_path / "raised.h5"
    with pytest.raises(RuntimeError, match="boom"):
        with jps.Hdf5TrajectoryWriter(
            output_file=out, every_nth_frame=1
        ) as writer:
            sim = _square_simulation(writer)
            sim.iterate()
            raise RuntimeError("boom")

    with h5py.File(out, "r") as hf:
        assert hf["frame_offsets"].shape == (3,)


def test_travel_times_round_trip(tmp_path):
    """Every waypoint and exit gets one grid per region."""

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

    out = tmp_path / "travel_times.h5"
    writer = jps.Hdf5TrajectoryWriter(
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

    with h5py.File(out, "r") as hf:
        grids = hf["travel_times/grids"][:]
        values = hf["travel_times/values"][:]
        directions = hf["travel_times/directions"][:]

    assert grids.dtype.names == (
        "iteration",
        "target_id",
        "region_id",
        "origin_x",
        "origin_y",
        "width",
        "height",
        "cell_size",
        "offset",
    )
    region_count = sim.geometry.region_count()
    # The exit was added before the first iteration, the waypoint after it.
    assert [
        (int(g["iteration"]), int(g["target_id"]), int(g["region_id"]))
        for g in grids
    ] == [
        (iteration, target, region)
        for iteration, target in [(0, exit_.id), (1, waypoint.id)]
        for region in range(region_count)
    ]
    assert values.dtype.str == "<f4"
    assert values.shape == ((grids["width"] * grids["height"]).sum(),)
    assert directions.dtype.str == "<f4"
    assert directions.shape == (values.shape[0], 2)

    for g in grids:
        expected = sim.travel_times(sim.target(int(g["target_id"])))[
            sim.geometry.region(int(g["region_id"]))
        ]
        assert (g["origin_x"], g["origin_y"]) == expected.origin
        assert (g["width"], g["height"]) == (expected.width, expected.height)
        assert g["cell_size"] == expected.cell_size
        stored = values[g["offset"] : g["offset"] + g["width"] * g["height"]]
        np.testing.assert_array_equal(
            stored.reshape(g["height"], g["width"]),
            expected.values.astype("<f4"),
        )
        stored_directions = directions[
            g["offset"] : g["offset"] + g["width"] * g["height"]
        ]
        np.testing.assert_array_equal(
            stored_directions.reshape(g["height"], g["width"], 2),
            expected.directions.astype("<f4"),
        )


def test_travel_times_are_not_written_by_default(square_simulation):
    with h5py.File(square_simulation, "r") as hf:
        assert "travel_times" not in hf


def test_travel_times_without_targets(tmp_path):
    out = tmp_path / "no_targets.h5"
    writer = jps.Hdf5TrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    )
    sim = _square_simulation(writer)
    sim.iterate()
    writer.close()

    with h5py.File(out, "r") as hf:
        assert hf["travel_times/grids"].shape == (0,)
        assert hf["travel_times/values"].shape == (0,)
        assert hf["travel_times/directions"].shape == (0, 2)


def _travel_time_simulation(writer):
    sim = _square_simulation(writer)
    sim.add_target(jps.Exit([([(4, 0), (5, 0), (5, 5), (4, 5)], _room(sim))]))
    return sim


def test_changes_after_the_last_iteration_are_skipped_when_the_with_block_fails(
    tmp_path,
):
    out = tmp_path / "failed.h5"
    with pytest.raises(RuntimeError, match="boom"):
        with jps.Hdf5TrajectoryWriter(
            output_file=out, every_nth_frame=1, write_travel_times=True
        ) as writer:
            sim = _travel_time_simulation(writer)
            sim.iterate()
            _halve_default_speed(sim)
            raise RuntimeError("boom")

    with h5py.File(out, "r") as hf:
        # Only the snapshot from the start: the change came after iteration 1.
        assert hf["travel_times/grids"]["iteration"].tolist() == [0]
        # The trajectory is complete: frames 0 and 1 plus the end marker.
        assert hf["frame_offsets"].shape == (3,)


def test_closing_the_simulation_writes_travel_times_before_freeing_them(
    tmp_path,
):
    out = tmp_path / "nested.h5"
    with jps.Hdf5TrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    ) as writer:
        with _travel_time_simulation(writer) as sim:
            sim.iterate()
            _halve_default_speed(sim)

    with h5py.File(out, "r") as hf:
        assert hf["travel_times/grids"]["iteration"].tolist() == [0, 1]


def test_changes_after_the_last_iteration_are_skipped_when_the_simulation_with_block_fails(
    tmp_path,
):
    out = tmp_path / "nested_failed.h5"
    writer = jps.Hdf5TrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    )
    with pytest.raises(RuntimeError, match="boom"):
        with _travel_time_simulation(writer) as sim:
            sim.iterate()
            _halve_default_speed(sim)
            raise RuntimeError("boom")

    with h5py.File(out, "r") as hf:
        assert hf["travel_times/grids"]["iteration"].tolist() == [0]
        assert hf["frame_offsets"].shape == (3,)


def test_an_interrupted_snapshot_leaves_a_loadable_file(tmp_path, monkeypatch):
    out = tmp_path / "partial.h5"
    writer = jps.Hdf5TrajectoryWriter(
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

    with jps.Hdf5TrajectoryLoader(out) as loader:
        assert loader.load_travel_time_iterations(first.id) == [0, 1]
        assert loader.load_travel_time_iterations(second.id) == [0]
    with h5py.File(out, "r") as hf:
        assert hf["frame_offsets"].shape == (3,)


def _halve_default_speed(sim):
    grid = sim.default_speed_fields()[_room(sim)]
    sim.set_default_speed_field(_room(sim), grid.values * 0.5)


def _iterations(path, target):
    with jps.Hdf5TrajectoryLoader(path) as loader:
        return loader.load_travel_time_iterations(target.id)


def test_travel_times_are_recorded_when_speed_fields_change(tmp_path):
    out = tmp_path / "dynamic.h5"
    writer = jps.Hdf5TrajectoryWriter(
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
    with jps.Hdf5TrajectoryLoader(out) as loader:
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
    out = tmp_path / "default.h5"
    writer = jps.Hdf5TrajectoryWriter(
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
    out = tmp_path / "static.h5"
    writer = jps.Hdf5TrajectoryWriter(
        output_file=out, every_nth_frame=1, write_travel_times=True
    )
    sim = _travel_time_simulation(writer)
    sim.iterate(5)
    writer.close()

    with h5py.File(out, "r") as hf:
        assert hf["travel_times/grids"].shape == (1,)


def test_every_nth_travel_time_field_keeps_the_first_and_every_nth_change(
    tmp_path,
):
    out = tmp_path / "every_nth.h5"
    writer = jps.Hdf5TrajectoryWriter(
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
    with h5py.File(out, "r") as hf:
        assert hf["travel_times"].attrs["every_nth_travel_time_field"] == 2
    with jps.Hdf5TrajectoryLoader(out) as loader:
        assert loader.load_every_nth_travel_time_field() == 2


def test_every_nth_travel_time_field_has_to_be_positive(tmp_path):
    with pytest.raises(
        jps.TrajectoryWriter.Error, match="every_nth_travel_time_field"
    ):
        jps.Hdf5TrajectoryWriter(
            output_file=tmp_path / "x.h5", every_nth_travel_time_field=0
        )
