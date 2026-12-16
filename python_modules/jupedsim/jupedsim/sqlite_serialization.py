# SPDX-License-Identifier: LGPL-3.0-or-later

"""SQLite trajectory writer and loader, schema version 3.

File Layout:
```txt
    SQLite database
    ├── meta(key, value)
    │      schema_version   int   layout version, currently 3
    │      producer         text  "JuPedSim"
    │      producer_version text  JuPedSim version that wrote the file
    │      dt               real  simulation time step [s]
    │      every_nth_frame  int   iterations between two recorded frames
    │      created          text  creation time, ISO 8601 in UTC
    │      every_nth_travel_time_field
    │                       int   only with write_travel_times=True: n, see
    │                             travel_times
    ├── regions(id, wkt)
    │      One row per region: its id and its polygon as 2D WKT. This is always
    │      a projection onto x/y for connectors
    ├── arrays(name, dtype, shape, data)
    │   │  Named arrays: data is an encoded array (see below), dtype its numpy
    │   │  type and shape its dimensions as a JSON list
    │   ├─ mesh/vertices  <f4 [N, 3] all vertices of the geometry
    │   ├─ mesh/triangles <u8 [M, 3] vertex indices of each triangle
    │   └─ mesh/regions   <u8 [M]    region id of each triangle
    ├── trajectory(first_frame, frame_count, offsets, id, x, y, z, region_id)
    │      One row per block of consecutive recorded frames, so the block of
    │      frame f is the one with the largest first_frame <= f. Recorded frame
    │      f is iteration f * every_nth_frame. All but the first two columns are
    │      encoded arrays:
    │        offsets   <u8 [frame_count + 1] the agents in the i-th frame of the
    │                      block are entries offsets[i] to offsets[i + 1] of the
    │                      other arrays
    │        id        <u8 agent id
    │        x, y      <f4 position [m], x/y forms the ground plane
    │        z         <f4 position [m], z is up
    │        region_id <u8 region the agent is in, see regions
    └── travel_times(iteration, target_id, region_id, first_row, row_count,
                     origin_x, origin_y, width, height, cell_size, times,
                     directions)
           Only with write_travel_times=True. Floor field travel times to every
           target (waypoint or exit), one grid per region in every snapshot of a
           target. A target gets a snapshot when it is added and whenever its
           speed fields change, written after the next iteration (or on close);
           after the first, only every n-th change is kept. A large grid is
           split into blocks of consecutive grid rows, one table row each: SQLite
           limits a table row to 1 GB.
             iteration          iteration from which on agents are routed with
                                these travel times
             target_id          target the travel times lead to
             region_id          region the grid covers, see regions
             first_row          first grid row in this block, 0 is the lowest
             row_count          number of grid rows in this block
             origin_x, origin_y lower-left corner of cell (0, 0) of the grid [m]
             width, height      cells of the whole grid along x and y
             cell_size          edge length of a cell [m]
             times              encoded <f4 [row_count, width], lowest row first:
                                travel times [s], zero inside the target's area,
                                inf where a cell is not walkable
             directions         encoded <f4 [row_count, width, 2]: walking
                                direction (x, y) at each cell's centre, the unit
                                vector an agent there is sent along. Zero inside
                                the target's area, nan where a cell is not
                                walkable

    Encoded arrays are little-endian, in row-major order, byte-shuffled (first
    the first byte of every element, then the second byte of every element, ...)
    and compressed into one Zstandard frame. To decode one with numpy:

        raw = np.frombuffer(zstd.decompress(data), np.uint8)
        raw.reshape(dtype.itemsize, -1).T.tobytes()
```

The bytes of the last line are the array. ``zstd`` is ``compression.zstd`` of
Python 3.14, or the package ``backports.zstd`` for older versions.
"""

from __future__ import annotations

import dataclasses
import json
import sqlite3
import sys
import types
import typing
from datetime import datetime, timezone
from pathlib import Path
from typing import Final, override

import numpy as np
import numpy.typing as npt

from jupedsim.pyjupedsim import get_build_info
from jupedsim.serialization import TrajectoryWriter
from jupedsim.simulation import Simulation

if sys.version_info >= (3, 14):
    from compression import zstd
else:
    from backports import zstd

SCHEMA_VERSION: Final = 3

_COMPRESSION_LEVEL: Final = 3

# A block of frames is written once it holds this many rows or frames. Larger
# blocks compress better, smaller ones are faster to seek in and lose less when
# the process is killed.
_ROWS_PER_BLOCK: Final = 2**13
_FRAMES_PER_BLOCK: Final = 2**10

# A travel time grid is split into blocks of at most this many cells, but at least
# one grid row: 12 MB before compression, far below the 1 GB SQLite allows.
_CELLS_PER_BLOCK: Final = 2**20

_TABLES: Final = {
    "meta": "key TEXT PRIMARY KEY, value",
    "regions": "id INTEGER PRIMARY KEY, wkt TEXT NOT NULL",
    "arrays": (
        "name TEXT PRIMARY KEY, dtype TEXT NOT NULL, shape TEXT NOT NULL, "
        "data BLOB NOT NULL"
    ),
    "trajectory": (
        "first_frame INTEGER PRIMARY KEY, frame_count INTEGER NOT NULL, "
        "offsets BLOB NOT NULL, id BLOB NOT NULL, x BLOB NOT NULL, "
        "y BLOB NOT NULL, z BLOB NOT NULL, region_id BLOB NOT NULL"
    ),
    "travel_times": (
        "iteration INTEGER NOT NULL, target_id INTEGER NOT NULL, "
        "region_id INTEGER NOT NULL, first_row INTEGER NOT NULL, "
        "row_count INTEGER NOT NULL, origin_x REAL NOT NULL, "
        "origin_y REAL NOT NULL, width INTEGER NOT NULL, "
        "height INTEGER NOT NULL, cell_size REAL NOT NULL, "
        "times BLOB NOT NULL, directions BLOB NOT NULL, "
        "PRIMARY KEY (target_id, iteration, region_id, first_row)"
    ),
}


def _encode(array: npt.NDArray[typing.Any], dtype: str) -> bytes:
    """Byte-shuffle and compress @p array, stored as @p dtype."""
    data = np.ascontiguousarray(array, dtype=dtype).reshape(-1)
    shuffled = data.view(np.uint8).reshape(-1, data.itemsize).T
    return zstd.compress(shuffled.tobytes(), _COMPRESSION_LEVEL)


def _decode(
    data: bytes, dtype: str, shape: tuple[int, ...] = (-1,)
) -> npt.NDArray[typing.Any]:
    """The array _encode() made @p data from."""
    itemsize = np.dtype(dtype).itemsize
    raw = np.frombuffer(zstd.decompress(data), np.uint8)
    unshuffled = np.ascontiguousarray(raw.reshape(itemsize, -1).T)
    return unshuffled.reshape(-1).view(dtype).reshape(shape)


class SqliteTrajectoryWriter(TrajectoryWriter):
    """Write trajectory data to a SQLite file, see the module docs for the layout.

    Frames are buffered and written in compressed blocks, each in a transaction
    of its own. An interrupted run therefore leaves a valid file with the
    metadata, the geometry and all frames up to the last complete block.
    Call :meth:`close` when the simulation is done to write the remaining frames,
    or use the writer in a ``with`` block.

    Args:
        output_file: File to write to; an existing file is overwritten.
        every_nth_frame: Record every n-th iteration, 1 records all of them.
        write_travel_times: Also store the floor field travel times to every
            target (waypoint or exit): a snapshot when the
            target is added, and again whenever its speed fields change, so a
            run with dynamic speed fields can be replayed. Snapshots are
            written after the next iteration, reusing the floor fields the
            agents needed; fields no agent needed are solved for them.
            Changes after the last iteration are written by :meth:`close`,
            not by :meth:`close_after_error`.
        every_nth_travel_time_field: Of the travel times written with
            ``write_travel_times=True``, keep the first of every target and
            then every n-th change of it; 1 keeps all of them. Use it to make
            the file smaller when the speed fields change often. A skipped
            change is not in the file: agents were routed with it, but a reader
            only finds the snapshot before it, until the next one kept. The
            value is stored in the file, see
            :meth:`SqliteTrajectoryLoader.load_every_nth_travel_time_field`.
    """

    def __init__(
        self,
        *,
        output_file: Path,
        every_nth_frame: int = 4,
        write_travel_times: bool = False,
        every_nth_travel_time_field: int = 1,
    ):
        if every_nth_frame < 1:
            raise TrajectoryWriter.Error("'every_nth_frame' has to be > 0")
        if every_nth_travel_time_field < 1:
            raise TrajectoryWriter.Error(
                "'every_nth_travel_time_field' has to be > 0"
            )
        self._output_file: Path = Path(output_file)
        self._every_nth_frame: int = every_nth_frame
        self._write_travel_times: bool = write_travel_times
        self._every_nth_travel_time_field: int = every_nth_travel_time_field
        # Target id -> travel time fields seen so far, written or skipped.
        self._travel_time_fields_seen: dict[int, int] = {}
        self._simulation: Simulation | None = None
        # The frames of the next block: (ids, xyz, region_ids) of each.
        self._block: list[tuple[npt.NDArray[typing.Any], ...]] = []
        self._block_first_frame: int = 0
        self._block_rows: int = 0
        self._is_writing: bool = False

    @override
    def begin_writing(self, simulation: Simulation) -> None:
        """Begin writing trajectory data.

        This method is intended to handle all data writing that has to be done
        once before the trajectory data can be written. E.g. Meta information
        such as frame rate etc...

        Args:
            simulation: Simulation object to query for data.
        """
        if self._is_writing:
            raise TrajectoryWriter.Error("'begin_writing()' already called!")
        self._remove_output_file()
        # The simulation may run in another thread than the one closing the writer.
        # The timeout is for a loader reading the file during the simulation.
        self._db: sqlite3.Connection = sqlite3.connect(
            self._output_file, timeout=60, check_same_thread=False
        )
        try:
            self._write_header(simulation)
        except BaseException:
            # Don't leave a locked, half-written file behind.
            self._db.close()
            self._remove_output_file()
            raise
        self._block = []
        self._block_rows = 0
        self._is_writing = True
        if self._write_travel_times:
            # Kept until close, which writes the changes after the last iteration.
            self._simulation = simulation

    def _remove_output_file(self) -> None:
        """Delete the output file and what a killed process may have left next to
        it: SQLite would apply an old journal to the new file."""
        for suffix in ("", "-journal", "-wal", "-shm"):
            Path(f"{self._output_file}{suffix}").unlink(missing_ok=True)

    def _write_header(self, simulation: Simulation) -> None:
        """Create the tables and store the metadata and the geometry.

        Args:
            simulation: Simulation object to query.
        """
        meta = {
            "schema_version": SCHEMA_VERSION,
            "producer": "JuPedSim",
            "producer_version": get_build_info().library_version,
            "dt": simulation.delta_time(),
            "every_nth_frame": self._every_nth_frame,
            "created": datetime.now(timezone.utc).isoformat(),
        }
        if self._write_travel_times:
            meta["every_nth_travel_time_field"] = (
                self._every_nth_travel_time_field
            )
        geo = simulation.geometry
        arrays = {
            "mesh/vertices": ("<f4", np.asarray(geo.vertices())),
            "mesh/triangles": ("<u8", np.asarray(geo.triangles())),
            "mesh/regions": ("<u8", np.asarray(geo.region_id_per_face())),
        }
        with self._db:
            self._db.execute("BEGIN")
            for table, columns in _TABLES.items():
                if table != "travel_times" or self._write_travel_times:
                    self._db.execute(f"CREATE TABLE {table} ({columns})")
            self._db.executemany("INSERT INTO meta VALUES (?, ?)", meta.items())
            self._db.executemany(
                "INSERT INTO regions VALUES (?, ?)",
                [(r.id, r.polygon().as_wkt()) for r in geo.regions()],
            )
            self._db.executemany(
                "INSERT INTO arrays VALUES (?, ?, ?, ?)",
                [
                    (name, dtype, json.dumps(a.shape), _encode(a, dtype))
                    for name, (dtype, a) in arrays.items()
                ],
            )

    @override
    def write_iteration_state(self, simulation: Simulation) -> None:
        """Write trajectory data of one simulation iteration.

        This method is intended to handle serialization of the trajectory data
        of a single iteration.

        Args:
            simulation: Simulation object to query.
        """
        if not self._is_writing:
            raise TrajectoryWriter.Error(
                "Need to call 'begin_writing()' before calling 'write_iteration_state()'"
            )
        if self._simulation is not None:
            self._write_travel_time_changes(simulation)
        iteration = simulation.iteration_count()
        if iteration % self._every_nth_frame != 0:
            return
        if not self._block:
            self._block_first_frame = iteration // self._every_nth_frame
        ids, xyz, region_ids = simulation.agent_locations()
        self._block.append((ids, xyz.astype("<f4"), region_ids))
        self._block_rows += len(ids)
        if (
            self._block_rows >= _ROWS_PER_BLOCK
            or len(self._block) >= _FRAMES_PER_BLOCK
        ):
            self._write_block()

    def _write_block(self) -> None:
        """Write the buffered frames as one row of the trajectory table."""
        if not self._block:
            return
        ids, xyz, region_ids = map(np.concatenate, zip(*self._block))
        offsets = np.cumsum([0] + [len(frame[0]) for frame in self._block])
        row = (
            self._block_first_frame,
            len(self._block),
            _encode(offsets, "<u8"),
            _encode(ids, "<u8"),
            *(_encode(xyz[:, axis], "<f4") for axis in range(3)),
            _encode(region_ids, "<u8"),
        )
        with self._db:
            self._db.execute(
                "INSERT INTO trajectory VALUES (?, ?, ?, ?, ?, ?, ?, ?)", row
            )
        # Only now: frames that could not be written must not leave a gap.
        self._block = []
        self._block_rows = 0

    @override
    def every_nth_frame(self) -> int:
        """Returns the interval of this writer in frames between writes.

        1 indicates all frames are written, 10 indicates every 10th frame is
        written and so on.

        Returns:
            Number of frames between writes as int

        """
        return self._every_nth_frame

    @override
    def close(self) -> None:
        """Write the remaining frames and, if requested, the travel times changed
        since the last iteration, then close the file."""
        if not self._is_writing:
            return
        self._is_writing = False
        try:
            self._write_block()
            if self._simulation is not None:
                self._write_travel_time_changes(self._simulation)
        finally:
            self._simulation = None
            self._db.close()

    @override
    def close_after_error(self) -> None:
        """Write the remaining frames, but not the travel
        times changed since the last iteration: solving floor fields while an
        error propagates would delay it and could replace it with an error of
        its own. The snapshots written during the run are kept."""
        self._simulation = None
        self.close()

    def _write_travel_time_changes(self, simulation: Simulation) -> None:
        """Write a snapshot of every target whose travel times changed, see
        :meth:`~jupedsim.Simulation._take_travel_time_changes`: its first, then
        every n-th change, see ``every_nth_travel_time_field``.

        A target's travel times span all regions, so a snapshot holds a grid for
        every region. Each snapshot is one transaction, so an interrupted run
        leaves no partial ones.
        """
        for (
            target_id,
            iteration,
        ) in simulation._take_travel_time_changes().items():
            seen = self._travel_time_fields_seen.get(target_id, 0)
            self._travel_time_fields_seen[target_id] = seen + 1
            if seen % self._every_nth_travel_time_field != 0:
                continue
            grids = simulation.travel_times(simulation.target(target_id))
            with self._db:
                for region, grid in grids.items():
                    # Each access to these copies the whole grid.
                    values, directions = grid.values, grid.directions
                    step = max(1, _CELLS_PER_BLOCK // grid.width)
                    self._db.executemany(
                        "INSERT INTO travel_times VALUES "
                        "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            (
                                iteration,
                                target_id,
                                region.id,
                                first_row,
                                min(step, grid.height - first_row),
                                *grid.origin,
                                grid.width,
                                grid.height,
                                grid.cell_size,
                                _encode(
                                    values[first_row : first_row + step], "<f4"
                                ),
                                _encode(
                                    directions[first_row : first_row + step],
                                    "<f4",
                                ),
                            )
                            for first_row in range(0, grid.height, step)
                        ),
                    )


class SqliteTrajectoryLoader:
    """SQLite trajectory loader.

    Loads files written by :class:`SqliteTrajectoryWriter`. The file is opened
    on construction and validated against the schema; use
    :meth:`close` or a ``with`` block to release it. Travel times are only in
    files written with ``write_travel_times=True``, see
    :meth:`has_travel_times`.
    """

    class Error(Exception):
        """Type for all errors raised while loading a trajectory from a SQLite file."""

    @dataclasses.dataclass(frozen=True)
    class Mesh:
        """Triangle mesh of the geometry."""

        vertices: npt.NDArray[np.float32]
        """Vertex positions in metres, shape ``(n, 3)``."""
        triangles: npt.NDArray[np.uint64]
        """Vertex indices of each triangle, shape ``(m, 3)``."""
        region_ids: npt.NDArray[np.uint64]
        """Region id of each triangle, shape ``(m,)``."""

    @dataclasses.dataclass(frozen=True)
    class TravelTimeGrid:
        """Travel times and walking directions to one target over the floor field
        grid of one region.

        Has the fields of :class:`~jupedsim.TravelTimeGrid`, so code written
        against :meth:`~jupedsim.Simulation.travel_times` works on a loaded file
        too. Values and directions are stored as 32-bit floats.
        """

        origin: tuple[float, float]
        """Lower-left corner of cell (0, 0) in metres."""
        width: int
        """Number of cells along x."""
        height: int
        """Number of cells along y."""
        cell_size: float
        """Edge length of a cell in metres."""
        values: npt.NDArray[np.float32]
        """Travel times in seconds, shape ``(height, width)``; row 0 is the
        lowest. Zero inside the target's area, ``inf`` where a cell is not
        walkable."""
        directions: npt.NDArray[np.float32]
        """Walking direction at each cell's centre, shape ``(height, width, 2)``.
        Zero inside the target's area, ``nan`` where a cell is not walkable."""

        @property
        def extent(self) -> tuple[float, float, float, float]:
            """``(x_min, x_max, y_min, y_max)`` of the grid in metres, as
            matplotlib's ``extent`` expects it."""
            x, y = self.origin
            return (
                x,
                x + self.width * self.cell_size,
                y,
                y + self.height * self.cell_size,
            )

    def __init__(self, path: Path) -> None:
        """Opens and validates a SQLite trajectory file.

        Args:
            path: path to the file to load.

        Raises:
            FileNotFoundError: if there is no file at ``path``.
            SqliteTrajectoryLoader.Error: if the file does not follow the schema.
        """
        if not Path(path).is_file():
            # SQLite would create an empty database.
            raise FileNotFoundError(f"No trajectory file at {path}")
        # Not opened with mode=ro: SQLite then refuses a file whose writer was
        # killed during a transaction, instead of rolling that one back.
        self._db: sqlite3.Connection = sqlite3.connect(
            path, check_same_thread=False
        )
        # The block load_frame() read last: its first frame, the offsets of its
        # frames and its rows.
        self._block: tuple[
            int, npt.NDArray[typing.Any], npt.NDArray[typing.Any]
        ] = (0, np.zeros(1, dtype=np.int64), np.zeros(0))
        try:
            self._validate()
        except sqlite3.DatabaseError as e:
            self._db.close()
            raise SqliteTrajectoryLoader.Error(
                f"Cannot read {path} as a JuPedSim SQLite file: {e}"
            ) from e
        except BaseException:
            # Don't leak the open handle on failure.
            self._db.close()
            raise

    def _validate(self) -> None:
        self._db.execute("PRAGMA query_only = ON")
        if not self._columns("meta"):
            raise SqliteTrajectoryLoader.Error(
                "Not a JuPedSim SQLite file, or one written by JuPedSim 1.x: Table 'meta' missing."
            )
        self._meta: dict[str, typing.Any] = dict(
            self._db.execute("SELECT key, value FROM meta")
        )
        producer = self._read_meta("producer", str)
        if producer != "JuPedSim":
            raise SqliteTrajectoryLoader.Error(
                f"Not a JuPedSim SQLite file. Found producer={producer}"
            )

        schema_version = self._read_meta("schema_version", int)
        if schema_version != SCHEMA_VERSION:
            raise SqliteTrajectoryLoader.Error(
                f"Unexpected schema version in file. Encountered {schema_version}, expected {SCHEMA_VERSION}"
            )

        self._dt: float = self._read_meta("dt", float)
        if self._dt <= 0:
            raise SqliteTrajectoryLoader.Error(
                f"Metadata 'dt' has to be > 0, found {self._dt}"
            )
        self._every_nth_frame: int = self._read_positive_int("every_nth_frame")

        for table, definition in _TABLES.items():
            columns = self._columns(table)
            if not columns:
                if table == "travel_times":
                    continue
                raise SqliteTrajectoryLoader.Error(f"Table '{table}' missing.")
            expected = [
                column.split()[0]
                for column in definition.split(", PRIMARY KEY (")[0].split(", ")
            ]
            if columns != expected:
                raise SqliteTrajectoryLoader.Error(
                    f"Table '{table}' has wrong columns: {columns}, expected {expected}"
                )
        self._has_travel_times: bool = bool(self._columns("travel_times"))
        if self._has_travel_times:
            self._every_nth_travel_time_field: int = self._read_positive_int(
                "every_nth_travel_time_field"
            )

    def _columns(self, table: str) -> list[str]:
        """Names of the columns of @p table, empty if there is no such table."""
        return [
            name
            for (name,) in self._db.execute(
                "SELECT name FROM pragma_table_info(?)", (table,)
            )
        ]

    def _read_meta[T](
        self, name: str, cast: typing.Callable[[typing.Any], T]
    ) -> T:
        if name not in self._meta:
            raise SqliteTrajectoryLoader.Error(f"Metadata '{name}' missing.")
        try:
            return cast(self._meta[name])
        except Exception as e:
            raise SqliteTrajectoryLoader.Error(
                f"Metadata '{name}' cannot be cast to {cast.__name__}: {e}"
            ) from e

    def _read_positive_int(self, name: str) -> int:
        value = self._read_meta(name, int)
        if value < 1:
            raise SqliteTrajectoryLoader.Error(
                f"Metadata '{name}' has to be > 0, found {value}"
            )
        return value

    def close(self) -> None:
        """Closes the underlying SQLite file. Safe to call more than once."""
        self._db.close()

    def __enter__(self) -> typing.Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: types.TracebackType | None,
    ) -> None:
        self.close()

    def delta_time(self) -> float:
        """Returns the time step of the simulation in seconds."""
        return self._dt

    def every_nth_frame(self) -> int:
        """Returns the number of iterations between two recorded frames."""
        return self._every_nth_frame

    def load_mesh(self) -> SqliteTrajectoryLoader.Mesh:
        """Loads the triangle mesh of the geometry.

        Raises:
            SqliteTrajectoryLoader.Error: if the file holds no mesh.
        """
        return SqliteTrajectoryLoader.Mesh(
            vertices=self._load_array("mesh/vertices"),
            triangles=self._load_array("mesh/triangles"),
            region_ids=self._load_array("mesh/regions"),
        )

    def _load_array(self, name: str) -> npt.NDArray[typing.Any]:
        row = self._db.execute(
            "SELECT data, dtype, shape FROM arrays WHERE name = ?", (name,)
        ).fetchone()
        if row is None:
            raise SqliteTrajectoryLoader.Error(f"Array '{name}' missing.")
        data, dtype, shape = row
        return _decode(data, dtype, tuple(json.loads(shape)))

    def load_frame_count(self) -> int:
        """Returns the number of recorded frames."""
        row = self._db.execute(
            "SELECT first_frame + frame_count FROM trajectory ORDER BY first_frame DESC LIMIT 1"
        ).fetchone()
        return 0 if row is None else row[0]

    def load_frame(self, frame: int) -> npt.NDArray[typing.Any]:
        """Loads the agents of one recorded frame.

        Reads only the block of frames around it and keeps that one, so a
        recording of any size can be replayed frame by frame.

        Args:
            frame: index of the recorded frame, from 0 to
                :meth:`load_frame_count` - 1. It was recorded at iteration
                ``frame * every_nth_frame``.

        Returns:
            A structured array with one entry per agent and the fields ``id``,
            ``x``, ``y``, ``z`` and ``region_id``.

        Raises:
            SqliteTrajectoryLoader.Error: if ``frame`` is not in the file.
        """
        first_frame, offsets, rows = self._block
        if not first_frame <= frame < first_frame + len(offsets) - 1:
            block = self._db.execute(
                "SELECT first_frame, offsets, id, x, y, z, region_id FROM trajectory "
                "WHERE first_frame <= ? ORDER BY first_frame DESC LIMIT 1",
                (frame,),
            ).fetchone()
            if block is None or frame >= self.load_frame_count():
                raise SqliteTrajectoryLoader.Error(
                    f"No frame {frame}, the file holds {self.load_frame_count()} frames"
                )
            first_frame = block[0]
            offsets = _decode(block[1], "<u8").astype(np.int64)
            rows = np.empty(
                offsets[-1],
                dtype=[
                    ("id", "<u8"),
                    ("x", "<f4"),
                    ("y", "<f4"),
                    ("z", "<f4"),
                    ("region_id", "<u8"),
                ],
            )
            for name, data in zip(rows.dtype.names, block[2:]):
                rows[name] = _decode(data, rows.dtype[name].str)
            self._block = (first_frame, offsets, rows)
        i = frame - first_frame
        return rows[offsets[i] : offsets[i + 1]].copy()

    def load_region_ids(self) -> list[int]:
        """Returns the ids of all regions stored in the file."""
        return [
            region_id
            for (region_id,) in self._db.execute(
                "SELECT id FROM regions ORDER BY id"
            )
        ]

    def load_region_trajectory(self, region_id: int) -> dict[str, typing.Any]:
        """Loads the trajectory of all agents while inside one region.

        Args:
            region_id: id of the region, see :meth:`load_region_ids`.

        Returns:
            A dict with keys ``wkt`` (the region polygon as WKT string),
            ``fps`` (recorded frames per second) and ``frame``, a dict with
            ``columns`` (``["id", "frame", "x", "y"]``) and ``data`` (a
            structured array with exactly these fields) suitable for
            ``pandas.DataFrame(**result["frame"])``.

        Raises:
            SqliteTrajectoryLoader.Error: if ``region_id`` is not in the file.
        """
        region = self._db.execute(
            "SELECT wkt FROM regions WHERE id = ?", (region_id,)
        ).fetchone()
        if region is None:
            raise SqliteTrajectoryLoader.Error(
                f"No region with id={region_id} in the file"
            )
        dtype = np.dtype(
            [("id", "<u8"), ("frame", "<u8"), ("x", "<f4"), ("y", "<f4")]
        )
        blocks = [np.empty(0, dtype=dtype)]
        for first_frame, offsets, ids, x, y, region_ids in self._db.execute(
            "SELECT first_frame, offsets, id, x, y, region_id FROM trajectory "
            "ORDER BY first_frame"
        ):
            inside = _decode(region_ids, "<u8") == region_id
            rows = np.empty(np.count_nonzero(inside), dtype=dtype)
            counts = np.diff(_decode(offsets, "<u8").astype(np.int64))
            frames = first_frame + np.arange(len(counts))
            rows["frame"] = np.repeat(frames, counts)[inside]
            rows["id"] = _decode(ids, "<u8")[inside]
            rows["x"] = _decode(x, "<f4")[inside]
            rows["y"] = _decode(y, "<f4")[inside]
            blocks.append(rows)
        return {
            "wkt": region[0],
            "fps": 1 / (self._dt * self._every_nth_frame),
            "frame": {
                "columns": list(dtype.names or ()),
                "data": np.concatenate(blocks),
            },
        }

    def has_travel_times(self) -> bool:
        """Whether the file holds travel times, i.e. was written with
        ``write_travel_times=True``."""
        return self._has_travel_times

    def load_travel_time_target_ids(self) -> list[int]:
        """Returns the ids of all targets with travel times in the file, ascending.

        Raises:
            SqliteTrajectoryLoader.Error: if the file holds no travel times.
        """
        self._require_travel_times()
        return [
            target_id
            for (target_id,) in self._db.execute(
                "SELECT DISTINCT target_id FROM travel_times ORDER BY target_id"
            )
        ]

    def load_every_nth_travel_time_field(self) -> int:
        """Returns the ``every_nth_travel_time_field`` the file was written with:
        of the changes of a target's travel times, the first and then every n-th
        one was kept. 1 means every change is in the file.

        Raises:
            SqliteTrajectoryLoader.Error: if the file holds no travel times.
        """
        self._require_travel_times()
        return self._every_nth_travel_time_field

    def load_travel_time_iterations(self, target_id: int) -> list[int]:
        """Returns the iterations at which the travel times to one target were
        recorded, ascending: when the target was added, and whenever its speed
        fields changed. Agents were routed with a snapshot from its iteration
        until the target's next change. If the file was written with
        :meth:`load_every_nth_travel_time_field` 1, that is the next snapshot;
        with n > 1 the changes in between are not in the file, and agents were
        routed with travel times the file does not hold.

        Args:
            target_id: id of the target, see :meth:`load_travel_time_target_ids`.

        Raises:
            SqliteTrajectoryLoader.Error: if the file holds no travel times, or
                none for ``target_id``.
        """
        self._require_travel_times()
        iterations = [
            iteration
            for (iteration,) in self._db.execute(
                "SELECT DISTINCT iteration FROM travel_times WHERE target_id = ? "
                "ORDER BY iteration",
                (target_id,),
            )
        ]
        if not iterations:
            raise SqliteTrajectoryLoader.Error(
                f"No travel times for target_id={target_id}"
            )
        return iterations

    def load_travel_times(
        self, target_id: int, iteration: int | None = None
    ) -> dict[int, SqliteTrajectoryLoader.TravelTimeGrid]:
        """Loads the travel times to one target, the counterpart of
        :meth:`~jupedsim.Simulation.travel_times`.

        Args:
            target_id: id of the target, see :meth:`load_travel_time_target_ids`.
            iteration: iteration whose travel times to load: the last snapshot
                recorded at or before it, see :meth:`load_travel_time_iterations`.
                With :meth:`load_every_nth_travel_time_field` n > 1, a change
                between that snapshot and ``iteration`` may be missing from the
                file, so these need not be the travel times agents were routed
                with at ``iteration``.
                The frame ``f`` of the trajectory is iteration
                ``f * every_nth_frame``. ``None`` loads the last snapshot.

        Returns:
            The grid of every region by region id, in ascending order.

        Raises:
            SqliteTrajectoryLoader.Error: if the file holds no travel times, none
                for ``target_id``, or none recorded at or before ``iteration``.
        """
        iterations = self.load_travel_time_iterations(target_id)
        if iteration is None:
            snapshot = iterations[-1]
        elif iteration < iterations[0]:
            raise SqliteTrajectoryLoader.Error(
                f"No travel times for target_id={target_id} at iteration {iteration}, the first are from iteration {iterations[0]}"
            )
        else:
            snapshot = max(i for i in iterations if i <= iteration)
        grids: dict[int, SqliteTrajectoryLoader.TravelTimeGrid] = {}
        for (
            region_id,
            first_row,
            row_count,
            origin_x,
            origin_y,
            width,
            height,
            cell_size,
            times,
            directions,
        ) in self._db.execute(
            "SELECT region_id, first_row, row_count, origin_x, origin_y, width, "
            "height, cell_size, times, directions FROM travel_times "
            "WHERE target_id = ? AND iteration = ? ORDER BY region_id, first_row",
            (target_id, snapshot),
        ):
            if region_id not in grids:
                grids[region_id] = SqliteTrajectoryLoader.TravelTimeGrid(
                    origin=(origin_x, origin_y),
                    width=width,
                    height=height,
                    cell_size=cell_size,
                    values=np.empty((height, width), dtype="<f4"),
                    directions=np.empty((height, width, 2), dtype="<f4"),
                )
            grid = grids[region_id]
            rows = slice(first_row, first_row + row_count)
            grid.values[rows] = _decode(times, "<f4", (row_count, width))
            grid.directions[rows] = _decode(
                directions, "<f4", (row_count, width, 2)
            )
        return grids

    def _require_travel_times(self) -> None:
        if not self._has_travel_times:
            raise SqliteTrajectoryLoader.Error(
                "File holds no travel times; write it with write_travel_times=True."
            )
