=======================
Custom Serialization
=======================

*JuPedSim* provides a built-in HDF5 trajectory writer (see :ref:`hdf5-writer`),
but it is also possible to write your own serializer to output trajectory data in
any format you need (CSV, JSON, a remote API, etc.).

This guide explains the serialization interface and shows how to implement a
custom writer.


How serialization works
========================

When you create a :class:`~jupedsim.simulation.Simulation`, you can pass a
``trajectory_writer`` argument. If provided, the simulation will call the
writer automatically during :meth:`~jupedsim.simulation.Simulation.iterate`:

1. **Before the first iteration** — ``begin_writing(simulation)`` is called once.
   Use this to write metadata (frame rate, geometry, column headers, etc.).

2. **Every iteration** — ``write_iteration_state(simulation)`` is called.
   The writer decides internally whether to actually write this frame based on
   the ``every_nth_frame`` interval.

You never need to call these methods yourself — the simulation handles it.

.. important::

    If your writer buffers data, you must manually flush or close it after the
    simulation loop ends. See :ref:`resource-cleanup` below.


The TrajectoryWriter interface
================================

To create a custom writer, subclass
:class:`~jupedsim.serialization.TrajectoryWriter` and implement three methods:

.. code-block:: python

    from jupedsim.serialization import TrajectoryWriter
    from jupedsim.simulation import Simulation


    class MyCustomWriter(TrajectoryWriter):
        def begin_writing(self, simulation: Simulation) -> None:
            """Called once before the first iteration.

            Use this to write headers, metadata, or set up output files.
            """
            ...

        def write_iteration_state(self, simulation: Simulation) -> None:
            """Called every iteration.

            Check the iteration count against every_nth_frame() to decide
            whether to actually write data.
            """
            ...

        def every_nth_frame(self) -> int:
            """Return the write interval.

            1 = write every frame, 5 = every 5th frame, etc.
            """
            ...


Data available from the Simulation
=====================================

Inside ``begin_writing`` and ``write_iteration_state``, the ``simulation``
argument gives you access to all required data:

.. list-table::
    :widths: 35 65
    :header-rows: 1

    * - Method / Property
      - Description

    * - ``simulation.agents()``
      - Iterator over all :class:`~jupedsim.agent.Agent` objects

    * - ``simulation.agent_locations()``
      - Ids, positions and region ids of all agents as numpy arrays; faster
        than reading ``agent.location`` per agent

    * - ``simulation.agent_count()``
      - Number of agents currently in the simulation

    * - ``simulation.iteration_count()``
      - Current iteration number (starts at 0)

    * - ``simulation.elapsed_time()``
      - Elapsed simulation time in seconds

    * - ``simulation.delta_time()``
      - Time step length in seconds

    * - ``simulation.geometry``
      - The simulation geometry; ``.regions()`` lists its regions, and a region's
        ``.polygon()`` provides its 2D polygon.

Each :class:`~jupedsim.agent.Agent` exposes:

.. list-table::
    :widths: 25 75
    :header-rows: 1

    * - Property
      - Description

    * - ``agent.id``
      - Unique numeric ID

    * - ``agent.location``
      - Where the agent stands: ``.x``, ``.y``, ``.z`` and its ``.region``

    * - ``agent.route_orientation``
      - ``(x, y)`` unit vector towards the agent's current target

    * - ``agent.state``
      - Model-specific state (speed, radius, etc.)


Example: CSV writer
=====================

Here is a complete example that writes trajectory data to a CSV file:

.. code-block:: python

    import csv
    from pathlib import Path

    from jupedsim.serialization import TrajectoryWriter
    from jupedsim.simulation import Simulation


    class CsvTrajectoryWriter(TrajectoryWriter):
        """Write trajectory data to a CSV file."""

        def __init__(self, output_file: Path, every_nth_frame: int = 1) -> None:
            if every_nth_frame < 1:
                raise TrajectoryWriter.Error("'every_nth_frame' must be > 0")

            self._output_file = output_file
            self._every_nth_frame = every_nth_frame
            self._file = None
            self._csv_writer = None

        def begin_writing(self, simulation: Simulation) -> None:
            self._file = open(self._output_file, "w", newline="")
            self._csv_writer = csv.writer(self._file)
            self._csv_writer.writerow(
                ["frame", "id", "x", "y", "z", "region_id"]
            )

        def write_iteration_state(self, simulation: Simulation) -> None:
            iteration = simulation.iteration_count()
            if iteration % self._every_nth_frame != 0:
                return

            frame = iteration // self._every_nth_frame
            # Batch read: all agent locations as numpy arrays.
            ids, xyz, region_ids = simulation.agent_locations()
            self._csv_writer.writerows(
                [frame, agent_id, x, y, z, region_id]
                for agent_id, (x, y, z), region_id in zip(
                    ids.tolist(), xyz.tolist(), region_ids.tolist()
                )
            )

        def every_nth_frame(self) -> int:
            return self._every_nth_frame

        def close(self) -> None:
            """Flush and close the CSV file."""
            if self._file:
                self._file.close()
                self._file = None


Using the custom writer is identical to using the built-in HDF5 writer:

.. code-block:: python

    import jupedsim as jps

    # Leaving the block calls close(), which flushes the remaining data
    with CsvTrajectoryWriter(
        output_file=Path("output.csv"),
        every_nth_frame=5,
    ) as writer:
        simulation = jps.Simulation(
            model=jps.CollisionFreeSpeedModel(),
            geometry=my_geometry,
            trajectory_writer=writer,
        )

        # Run the simulation — writing happens automatically
        while simulation.agent_count() > 0:
            simulation.iterate()


.. note::

    Every ``TrajectoryWriter`` is a context manager: leaving the ``with``
    block calls ``close()``, or ``close_after_error()`` when the simulation
    raises. Without a ``with`` block, call ``close()`` yourself when the
    simulation is done.


.. _resource-cleanup:

Tips for custom writers
========================

- **Frame skipping**: Always check ``iteration % every_nth_frame`` in
  ``write_iteration_state`` — the simulation calls this method every iteration
  regardless of your interval setting.

- **Buffering**: For performance, consider buffering writes in memory and
  flushing periodically, as the built-in HDF5 writer does.

- **Resource cleanup**: Override ``close()`` if your writer buffers data or
  opens files, connections, or other resources. It is called when leaving a
  ``with`` block and must be safe to call more than once.

- **Closing after an error**: When a ``with`` block ends on an exception,
  ``close_after_error()`` runs instead of ``close()``. It calls ``close()``
  by default; override it to skip expensive finishing work, such as the
  travel times the HDF5 writer leaves out then.

- **Error handling**: Raise ``TrajectoryWriter.Exception`` for writer-specific
  errors to keep error reporting consistent.


.. _hdf5-writer:

Built-in HDF5 writer
======================

JuPedSim provides a built-in HDF5 trajectory writer at
:class:`jupedsim.Hdf5TrajectoryWriter`. It stores one row per recorded
agent and frame in a simple table. Additionally geometry is stored
as 2D regions for easy analysis with pedpy and as full 3D mesh.

Usage::

    import jupedsim as jps
    from pathlib import Path

    with jps.Hdf5TrajectoryWriter(
        output_file=Path("traj.h5"),
        every_nth_frame=4,
    ) as writer:
        sim = jps.Simulation(
            model=..., geometry=..., trajectory_writer=writer, dt=0.01,
        )
        while sim.agent_count() > 0:
            sim.iterate()

The last buffered rows and the frame index are only written when the
writer is closed, i.e. when leaving the ``with`` block. Without a ``with``
block, call ``writer.close()`` once the simulation is done.

Reading the file
----------------

:class:`jupedsim.Hdf5TrajectoryLoader` reads the files back. Trajectories are
loaded per region; the result plugs straight into
`PedPy <https://pedpy.readthedocs.io>`_::

    import jupedsim as jps
    import pandas as pd
    import pedpy
    from pathlib import Path

    with jps.Hdf5TrajectoryLoader(Path("traj.h5")) as loader:
        (region_id,) = loader.load_region_ids()  # single-region geometry
        result = loader.load_region_trajectory(int(region_id))

    trajectory = pedpy.TrajectoryData(
        data=pd.DataFrame(**result["frame"]), frame_rate=result["fps"]
    )
    walkable_area = pedpy.WalkableArea(result["wkt"])

``result["frame"]["data"]`` is a structured array with the columns ``id``,
``frame``, ``x`` and ``y`` holding only the rows recorded while the agent was
inside that region.

Travel times
------------

With ``write_travel_times=True`` the writer also stores the floor field travel
times and walking directions to every waypoint and exit when it is
closed. The loader returns them per target in the same form as
:meth:`jupedsim.Simulation.travel_times`, one grid per region::

    import matplotlib.pyplot as plt
    import numpy as np

    with jps.Hdf5TrajectoryLoader(Path("traj.h5")) as loader:
        target_id = loader.load_travel_time_target_ids()[0]
        grids = loader.load_travel_times(target_id)

    for region_id, grid in grids.items():
        plt.imshow(
            np.ma.masked_invalid(grid.values), origin="lower", extent=grid.extent
        )

Each grid has ``origin``, ``width``, ``height``, ``cell_size``, ``extent``,
``values`` (seconds, shape ``(height, width)``) and ``directions`` (shape
``(height, width, 2)``), stored as 32-bit floats. The arrays are read into
memory, so they stay usable after the loader is closed.
:meth:`~jupedsim.Hdf5TrajectoryLoader.has_travel_times` tells whether a file
holds travel times at all.

File layout
-----------

- Root attributes ``schema_version`` (currently ``2``), ``producer``,
  ``producer_version``, ``dt``, ``every_nth_frame`` and ``created``
  (ISO 8601, UTC).
- ``/trajectory``: compound dataset with the columns ``frame``, ``id``
  (``uint64``), ``x``, ``y``, ``z`` (``float32``, metres) and
  ``region_id`` (``uint64``), ordered by frame.
- ``/frame_offsets``: the row in ``/trajectory`` at which each recorded
  frame starts, followed by the total row count. The rows of frame ``i``
  are ``trajectory[frame_offsets[i]:frame_offsets[i + 1]]``.
- ``/regions``: one row per region with its ``id`` and its polygon as
  ``wkt``.
- ``/mesh/vertices``, ``/mesh/triangles`` and ``/mesh/regions``: the
  triangulated walkable area and the region of each triangle.

``/trajectory`` and ``/frame_offsets`` are compressed with Zstandard via
`hdf5plugin <https://github.com/silx-kit/hdf5plugin>`_. Import it before
reading the file with h5py::

    import h5py
    import hdf5plugin  # registers the Zstd filter

    with h5py.File("traj.h5", "r") as f:
        traj = f["trajectory"][:]
        offsets = f["frame_offsets"][:]
        first_frame = traj[offsets[0] : offsets[1]]
