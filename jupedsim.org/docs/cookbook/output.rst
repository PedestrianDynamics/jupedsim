======
Output
======

These recipes write the trajectories of a simulation to a file and read them back.

Write trajectories to HDF5 and read them back
=============================================

:class:`~jupedsim.Hdf5TrajectoryWriter` writes the trajectories while the simulation runs, and :class:`~jupedsim.Hdf5TrajectoryLoader` reads them back.
Here the trajectories are plotted on top of the walkable area:

.. literalinclude:: output/hdf5_write_and_load.py
    :language: python
    :start-at: import

With ``every_nth_frame=4`` and ``dt=0.01``, the file holds 25 frames per second.
The script writes ``hdf5_write_and_load.h5`` and ``hdf5_write_and_load.png``.

Full script: :download:`hdf5_write_and_load.py <output/hdf5_write_and_load.py>`

Write trajectories in your own format
=====================================

To write another format, subclass :class:`~jupedsim.TrajectoryWriter` and pass an instance as ``trajectory_writer`` to the simulation.
This writer produces a CSV file.
Each row holds the height ``z`` and the region besides ``(x, y)``, because on floors stacked above each other ``(x, y)`` alone does not say where an agent is:

.. literalinclude:: output/custom_writer.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

The CSV file starts with the header ``frame,id,x,y,z,region_id``.
How the simulation calls a trajectory writer is explained in :doc:`/concepts/custom_serialization`.

Full script: :download:`custom_writer.py <output/custom_writer.py>`
