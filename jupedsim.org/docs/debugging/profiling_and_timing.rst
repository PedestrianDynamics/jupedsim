.. _profiling_and_timing:

====================
Profiling and Timing
====================

*JuPedSim* provides two complementary instrumentation systems that work on both
the C++ core and from Python:

* **Timer** — lightweight wall-clock measurement that accumulates elapsed time
  per part of the simulation.  Useful for comparing the relative cost of
  simulation subsystems.
* **Profiler** — Perfetto-based tracing that records a full timeline of events
  to a ``.pftrace`` file.  Useful for visual inspection in `Perfetto UI
  <https://ui.perfetto.dev>`_.

Both systems are available through the ``jupedsim`` public API, so no C++
knowledge is required to use them.

-------
Timings
-------

How It Works
============

Every :class:`~jupedsim.Simulation` instance owns a timer, backed by the C++
``Timer`` class which uses ``std::chrono::high_resolution_clock``.  The time
spent in each part of the simulation is summed over the whole run.

Timer Log Levels
================

Each part of the simulation that is timed has a level.  The simulation's
*timer log level* acts as a filter: only parts with a level **≤** the
simulation's log level are recorded.

+-------+------------+
| Value | Meaning    |
+=======+============+
|   1   | General    |
+-------+------------+
|   2   | Detailed   |
+-------+------------+
|   3   | Debug      |
+-------+------------+

Pass ``timer_log_level`` when creating the simulation:

.. code:: python

    import jupedsim as jps

    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=geometry,
        timer_log_level=3,   # record everything including debug probes
    )

The default is ``1`` (General).

Built-in Timer Keys
===================

The simulation records these timers if their level is at most the timer log level:

========  =================================  ===============================
Level     Key                                Recorded in
========  =================================  ===============================
always    ``"Total Simulation Time"``        (total time since creation of the simulation)
General   ``"Total Iteration"``              ``iterate()``
General   ``"Strategical Decision System"``  ``iterate()``
General   ``"Tactical Decision System"``     ``iterate()``
General   ``"Operational Decision System"``  ``iterate()``
Detailed  ``"Agent Removal System"``         ``iterate()``
Detailed  ``"Neighborhood Search"``          ``iterate()``
Detailed  ``"Add Target"``                   ``add_target()``
Detailed  ``"Add Route"``                    ``add_route()``
Detailed  ``"Add Agent"``                    ``add_agent()``
Debug     ``"Agents in Range"``              ``agents_in_range()``
Debug     ``"Agents in Polygon"``            ``agents_in_polygon()``
========  =================================  ===============================

Timing Report
=============

:attr:`Simulation.timer <jupedsim.Simulation.timer>` gives the timer.

Converting the timer to a string prints a human-readable table.
Entries below 0.01 % of total time are suppressed:

.. code:: python

    print(sim.timer)

Example output::

    JuPedSim Timings:
    -----------------------------------------------------
    Total Iteration               |    12.34 s (98.72%)
    Operational Decision System   |     8.10 s (64.82%)
    Strategical Decision System   |     0.02 s ( 0.16%)
    -----------------------------------------------------
    Total Simulation Time         |    12.50 s

--------
Tracing
--------

How It Works
============

The Profiler records a timeline of named events using
`Perfetto <https://perfetto.dev>`_.  When enabled, events from both the C++
core and from Python code are written continuously to a temporary
``.pftrace`` file on disk.  Calling :func:`~jupedsim.dump_traces` stops the
session and moves the temporary file to the path you specify.

Traces can be inspected visually at `ui.perfetto.dev <https://ui.perfetto.dev>`_
by loading the saved file.

.. note::
   The Profiler is a process-wide singleton.  Enabling it adds overhead to
   every instrumented C++ function.  Leave it disabled for production
   benchmarks.

Python Profiler API
===================

All profiler functions are available directly from ``jupedsim``:

.. code:: python

    import jupedsim as jps

Enabling and Disabling
----------------------

.. code:: python

    jps.enable_tracing()

    # ... run your simulation ...

    jps.disable_tracing()   # discards the trace without saving

Saving the Trace
----------------

:func:`~jupedsim.dump_traces` stops the session, saves the trace, and resets
the profiler so a new session can be started:

.. code:: python

    jps.enable_tracing()

    while sim.agent_count() > 0:
        sim.iterate()

    jps.dump_traces("simulation.pftrace")

Open ``simulation.pftrace`` at `ui.perfetto.dev <https://ui.perfetto.dev>`_
to view the full timeline.

Checking Whether Tracing Is Active
------------------------------------

.. code:: python

    if jps.is_tracing_enabled():
        print("tracing is on")

Manual Event Spans
------------------

Bracket any code region with explicit begin/end calls:

.. code:: python

    jps.start_trace_event("agent-spawning")
    for pos in positions:
        sim.add_agent(...)
    jps.end_trace_event()

Events nest correctly — each ``end_trace_event()`` closes the most recently
opened event on the calling thread.

Decorator Usage
---------------

Decorate a function to wrap every call in a trace event:

.. code:: python

    @jps.trace_event
    def spawn_agents():
        for pos in positions:
            sim.add_agent(...)

    spawn_agents()   # recorded as "spawn_agents()" in the timeline

Override the displayed name:

.. code:: python

    @jps.trace_event(name="agent-init")
    def spawn_agents():
        ...

Context-Manager Usage
---------------------

.. code:: python

    with jps.trace_event("route-computation"):
        for agent_id in agent_ids:
            routing.compute_waypoints(...)

Saving Mid-Run on Interrupt
-----------------------------

Use a ``try / except`` around the simulation loop so traces are always
preserved even when the user presses :kbd:`Ctrl-C`:

.. code:: python

    import sys
    import jupedsim as jps

    jps.enable_tracing()
    try:
        while sim.agent_count() > 0:
            sim.iterate()
    except KeyboardInterrupt:
        print("Interrupted — saving partial trace")
        jps.dump_traces("partial_trace.pftrace")
        sys.exit(1)

    jps.dump_traces("full_trace.pftrace")

----------------------------
Combining Timing and Tracing
----------------------------

Both systems can be active simultaneously.  The timer gives you numbers;
the profiler gives you a visual timeline with the same event boundaries.

.. code:: python

    import jupedsim as jps

    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=geometry,
        timer_log_level=2,
    )

    jps.enable_tracing()

    @jps.trace_event
    def spawn_agents():
        for pos in initial_positions:
            sim.add_agent(...)

    spawn_agents()

    while sim.agent_count() > 0:
        sim.iterate()

    # save visual trace
    jps.dump_traces("simulation.pftrace")

    # print timing table
    print(sim.timer)