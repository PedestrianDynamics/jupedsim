======
Basics
======

These recipes cover what every simulation needs: setting it up, running it for a given time, receiving its log messages and handling its errors.
Each recipe shows the complete script.
How a simulation runs is explained in :doc:`/concepts/simulation`.

Run a minimal simulation
========================

The smallest complete simulation has a room, an exit, a route to the exit and some agents.
It runs until every agent has left and writes the trajectories to an HDF5 file:

.. literalinclude:: basics/minimal_simulation.py
    :language: python
    :start-at: import

The 20 agents have left the room after about 9 s.
Every other recipe changes one thing in this script.

Full script: :download:`minimal_simulation.py <basics/minimal_simulation.py>`

Set the time step and the output rate, and stop after a fixed time
==================================================================

``dt`` is the length of one iteration in seconds; keep its default of 0.01 s unless you have a reason to change it.
``every_nth_frame`` of :class:`~jupedsim.Hdf5TrajectoryWriter` writes only every n-th iteration, which keeps trajectory files small.
The loop stops after a fixed simulated time instead of waiting for all agents to leave:

.. literalinclude:: basics/time_and_output.py
    :language: python
    :start-at: import

The run stops at 5 s after 500 iterations, with all 4 agents still in the room.
With ``every_nth_frame=10`` the file holds 10 frames per simulated second.
What a larger ``dt`` does to the results is explained in :doc:`/understanding/time_step`; how the writer records, in :doc:`/concepts/output`.

Full script: :download:`time_and_output.py <basics/time_and_output.py>`

Receive log messages
====================

The C++ core of *JuPedSim* reports debug, info, warning and error messages through callbacks.
Here they go to Python's :mod:`logging` module, so they appear with the rest of your program's output and you can filter them by level:

.. literalinclude:: basics/log_messages.py
    :language: python
    :start-at: import

Full script: :download:`log_messages.py <basics/log_messages.py>`

Catch errors
============

Invalid input raises a :class:`~jupedsim.SimulationError` with a message that says what is wrong: an agent too close to a wall, a location outside its region or a parameter out of range.
The ``distribute_*`` functions raise their own errors, for example :class:`~jupedsim.AgentNumberError` when not all agents fit:

.. literalinclude:: basics/errors.py
    :language: python
    :start-at: import

A failed :meth:`~jupedsim.Simulation.add_agent` leaves the simulation unchanged: after the four errors, the simulation holds 0 agents.

Full script: :download:`errors.py <basics/errors.py>`
