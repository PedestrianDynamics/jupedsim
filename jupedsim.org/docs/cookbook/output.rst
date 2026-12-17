======
Output
======

These recipes write the trajectories of a simulation to a file and read them back.

Write Trajectories to SQLite and Read Them Back
===============================================

:class:`~jupedsim.SqliteTrajectoryWriter` writes the trajectories while the simulation runs, and :class:`~jupedsim.SqliteTrajectoryLoader` reads them back.
Here the trajectories are plotted on top of the walkable area:

.. literalinclude:: output/sqlite_write_and_load.py
    :language: python
    :start-at: import

With ``every_nth_frame=4`` and ``dt=0.01``, the file holds 25 frames per second.
The script writes ``sqlite_write_and_load.sqlite`` and ``sqlite_write_and_load.png``.

Full script: :download:`sqlite_write_and_load.py <output/sqlite_write_and_load.py>`

Write Trajectories in Your Own Format
=====================================

To write another format, subclass :class:`~jupedsim.TrajectoryWriter` and pass an instance as ``trajectory_writer`` to the simulation.
This writer produces a CSV file.
Each row holds the height ``z`` and the region besides ``(x, y)``, because on floors stacked above each other ``(x, y)`` alone does not say where an agent is:

.. literalinclude:: output/custom_writer.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

The CSV file starts with the header ``frame,id,x,y,z,region_id``.
How the simulation calls a trajectory writer is explained in :doc:`/user_guide/output`.

Full script: :download:`custom_writer.py <output/custom_writer.py>`
