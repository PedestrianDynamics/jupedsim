=============================
Time step: what to watch for
=============================

Every call of :meth:`~jupedsim.Simulation.iterate` advances the simulation by the time step ``dt``, 0.01 s by default:

.. code:: python

    simulation = jps.Simulation(model=model, geometry=geometry, dt=0.01)

Each iteration costs about the same, so the run time grows with ``1 / dt``: doubling ``dt`` halves the run time.
That makes a larger ``dt`` tempting.
But ``dt`` is also the resolution of the numerical method that moves the agents, and a step that is too long gives results that are wrong, sometimes without any warning.
This page explains why, which symptoms to look for, and how to choose ``dt``.

How a step works
================

The operational models describe how agents move as differential equations.
*JuPedSim* solves them with the simplest method, a first-order Euler step:

- The **speed models** (:class:`~jupedsim.CollisionFreeSpeedModel`, :class:`~jupedsim.CollisionFreeSpeedModelTordeux2016`, :class:`~jupedsim.AnticipationVelocityModel`, :class:`~jupedsim.WarpDriverModel`) compute a velocity from the current positions and move each agent by velocity × ``dt``.
- The **force models** (:class:`~jupedsim.SocialForceModel`, :class:`~jupedsim.GeneralizedCentrifugalForceModel`) compute forces from the current positions, update the velocity first, and then move the agent with the new velocity.

Between two steps, nothing happens: an agent jumps from one position to the next.
The length of that jump is what to compare with the geometry and with the distances a model keeps:

.. list-table::
    :header-rows: 1

    * - ``dt``
      - Step at 1.2 m/s
    * - 0.01 s (default)
      - 1.2 cm
    * - 0.02 s
      - 2.4 cm
    * - 0.05 s
      - 6 cm
    * - 0.1 s
      - 12 cm

For comparison: agents have a radius of 12 cm to 30 cm, the wall repulsion of the collision-free speed model decays within about 5 cm (``range_geometry_repulsion=0.052``), and the anticipation velocity model keeps agents 10 cm from walls (``wall_buffer_distance=0.1``).

Symptoms
========

.. list-table::
    :header-rows: 1
    :widths: 40 35 25

    * - What you see
      - Cause
      - Section
    * - ``iterate()`` fails with ``move_on_surface(): path hit a wall``.
      - With a force model, one step carried an agent through a wall.
      - :ref:`dt-sweep`
    * - Agents overlap walls or each other, more so with a larger ``dt``.
      - A step is longer than the distance the model keeps.
      - :ref:`dt-sweep`
    * - Flow or evacuation time change when you change ``dt``.
      - The results have not converged.
      - :ref:`dt-sweep`, :ref:`choosing-dt`
    * - An agent moves back and forth around a waypoint and never reaches it, without an error.
      - A step is longer than the waypoint is wide.
      - :ref:`thin-targets`
    * - A social force agent steered to a point keeps moving around it instead of stopping.
      - The step overshoots the point every time.
      - :ref:`thin-targets`
    * - The trajectory file has fewer frames per second than before.
      - The writer records every n-th iteration, not every n-th second.
      - :ref:`output-rate`

.. _dt-sweep:

What a larger time step does
============================

The figure shows 40 agents walking through a 1.2 m wide bottleneck with each built-in model and its default parameters, for time steps from 0.0025 s to 0.1 s and five seeds each.
The agents start 0.85 m apart, so that no model starts with agents in contact.
The smallest time step serves as the reference.

.. figure:: time_step/dt_sweep.png
    :width: 100%
    :align: center

    Flow through the bottleneck relative to the reference, run time, and overlaps with walls and between agents, against ``dt``.
    Agents are circles with their model's default radius; positions are checked every 0.1 s of simulated time.
    Flow: mean and standard deviation over the seeds.
    Left: smallest clearance or gap over all checks and seeds (below zero: overlap), the worst moment.
    Right: share of all checked agent positions that overlap, how often it happens.
    Flow and run time leave out runs that failed with an error; a missing point means all five failed.
    The generalized centrifugal force model uses elliptical agents, so no clearance is shown for it.
    The dotted line marks the default of 0.01 s.

What changes with ``dt``:

- **Results.**
  The flow of the collision-free speed model decreases with ``dt``: by 2 % at 0.005 s, 4 % at 0.01 s, 7 % at 0.02 s, 15 % at 0.075 s and 22 % at 0.1 s.
  At the reference, its standard deviation between seeds is 7 %, so the decrease at the default is about half a standard deviation.
  The flow of the 2016 variant stays within 3 % of the reference up to 0.02 s, and is 8 % lower at 0.05 s and 14 % at 0.1 s.
  The flow of the WarpDriver model changes by at most 4 %, that of the social force model by at most 5 % up to 0.05 s.
  At 0.075 s, two agents of the social force model did not pass the door in every run.
  The flow of the generalized centrifugal force model is 6 % lower at 0.01 s and 10 % at 0.02 s.
  The flow of the anticipation velocity model changes by at most 6 %; at the reference, one of five runs stopped with 30 of 40 agents through.
  This model can clog at a door with any time step, so a single stuck run does not show an effect of ``dt``.
- **Overlaps.**
  The collision-free speed model overlaps walls only at 0.1 s, when a step (12 cm) is more than twice the 5 cm within which its wall repulsion decays.
  The 2016 variant overlaps walls already at 0.01 s, and the overlap grows with ``dt`` to 11 cm at 0.1 s, about one step.
  How often grows as well: at 0.02 s, 0.22 % of the checked positions of the 2016 variant overlapped a wall, at 0.1 s 4.7 %; for the collision-free speed model 0.067 % at 0.1 s.
  The anticipation velocity model lets agents overlap each other from 0.02 s, the WarpDriver model at 0.005 s and from 0.05 s; these overlaps are rare, at most 0.56 % of the positions.
- **Errors.**
  The generalized centrifugal force model failed with ``move_on_surface(): path hit a wall`` in all runs from 0.05 s on, the social force model in four of five runs at 0.1 s.
  Their forces are stiff: a step that is too long turns a small overlap into a large push.
- **Run time** halves with every doubling of ``dt``.

With the default of 0.01 s, no run failed and only the 2016 variant overlapped walls, by 6 mm.
At 0.02 s, the flow of the collision-free speed model was 7 % lower than at the reference, 3 % lower than at the default.
Discussion `#1306 <https://github.com/PedestrianDynamics/jupedsim/discussions/1306>`__ found the same direction for the collision-free speed model of *JuPedSim* 1.x: 2.42/s to 2.57/s at 0.01 s against 2.31/s to 2.38/s at 0.02 s.

Numerical or model?
-------------------

Not every problem comes from ``dt``.
To tell the two apart, compare with a smaller ``dt``: an effect that shrinks with ``dt`` is numerical, one that stays is the model's or its parameters', and a smaller ``dt`` does not remove it.
In the sweep, the wall overlaps of both collision-free speed models are numerical: they appear and grow with the step.

The generalized centrifugal force model shows both.
With its defaults, its flow is low, 0.42 /s to 0.46 /s, at every ``dt`` up to 0.02 s, within 10 % of the reference.
The low flow therefore comes from the model and its parameters, not from ``dt``.
From 0.05 s on, every run fails, which is numerical.

For the social force model in general, Köster et al. [#koster2013]_ show that oscillations and collisions near targets come from the equations, which are not smooth there, and occur even with very small time steps.

Limits from the model parameters
--------------------------------

For some models, the parameters give an indication of the largest ``dt``:

- **Collision-free speed model.**
  For the model of Tordeux et al. (:class:`~jupedsim.CollisionFreeSpeedModelTordeux2016`), agents stay apart in discrete time if
  :math:`\Delta t \le \min\{T/2,\ \ell(\sqrt{2}-1)/(v_0\sqrt{2})\}`,
  with the time gap :math:`T`, the agent's diameter :math:`\ell` and its desired speed :math:`v_0` [#cfsm]_.
  With its defaults (:math:`T` = 1 s, :math:`\ell` = 0.4 m, :math:`v_0` = 1.2 m/s) this gives 0.098 s, and its agents overlapped each other in the sweep only at 0.1 s, just above that bound.
  For :class:`~jupedsim.CollisionFreeSpeedModel` it gives 0.058 s (:math:`T` = 1.01 s, :math:`\ell` = 0.24 m), as an indication only, since that model differs from the 2016 one; its agents did not overlap each other in the sweep, even above that bound.
  The bound says nothing about walls: the 2016 variant overlapped walls well below it.
- **Social force model.**
  When two agents touch, ``body_force`` acts as a spring on the agent's ``mass``.
  The velocity-first Euler step of a spring is stable only for :math:`\Delta t < 2\sqrt{m/k}`, about 0.05 s for the defaults (:math:`m` = 80 kg, :math:`k` = 120,000 kg/s²).
  This is an estimate for a single contact; in the sweep, runs failed only at 0.1 s.
  A larger ``body_force`` or a smaller ``mass`` lowers the limit.
- **Anticipation velocity model.**
  The walking direction follows the desired direction with the ``reaction_time`` (0.3 s); the step should be well below it.

These are limits for a stable step, not for accurate results.
The results can change well below them.

.. _thin-targets:

Targets shorter than a step
===========================

An agent reaches a stage, such as a waypoint or an exit, when it stands in the stage's area after a step.
An agent steered to a point reaches it when its last step passed within 5 cm of the point.
If a step is longer than the target is wide, the agent can jump over it, then turn back, jump over it again, and so on.
There is no error: the agent simply never arrives.

.. figure:: time_step/skipped_waypoint.png
    :width: 100%
    :align: center

    Position of an agent walking at 1.2 m/s towards a 0.2 m wide waypoint (red band); each marker is the position after one step.
    With ``dt=0.1`` the step is 0.12 m and a position falls inside the waypoint, so the agent passes.
    With ``dt=0.3`` the step is 0.36 m: the positions land just before and just behind the waypoint, never inside, and the agent turns back after every step.

With direct steering to a point, the social force model shows the problem described by Köster et al. [#koster2013]_: the agent overshoots the point in every step and keeps moving around it.
With ``dt=0.5`` a step passes over the point, so the agent counts as having reached it after 1.0 s, but it keeps jumping 34 cm across the point at full speed; with ``dt=0.1`` it still moves around the point at 0.43 m/s after 20 s; with the default ``dt`` it comes to rest.

.. figure:: time_step/orbit.png
    :width: 100%
    :align: center

    A social force agent steered to a point (x), starting 1 m away and moving sideways.
    With ``dt=0.5`` it jumps back and forth across the point at full speed.

Keep targets wider than a step, and keep the step short compared with the smallest target.

.. _output-rate:

Trajectory output
=================

:class:`~jupedsim.SqliteTrajectoryWriter` records every ``every_nth_frame``-th iteration (4 by default), not a fixed time interval.
With ``dt=0.01`` that is 25 frames per second, with ``dt=0.05`` only 5.
When you change ``dt``, change ``every_nth_frame`` with it, so that ``dt * every_nth_frame`` stays the same.
The same applies to your own loops that count iterations instead of reading :meth:`~jupedsim.Simulation.elapsed_time`.

.. _choosing-dt:

Choosing the time step
======================

Recommendations:

1. **Keep the default of 0.01 s** unless run time is a problem.
2. **Check before you go larger.**
   Run your scenario with ``dt`` and with ``dt / 2``, with several seeds, and compare the quantities you report, such as flow, evacuation time or densities.
   If the difference is within the scatter between seeds, ``dt`` is small enough for your question.
3. **Do not go above 0.01 s without such a check.**
   At 0.02 s the flow of the collision-free speed model was 7 % lower than at the reference, and from 0.05 s on the sweep above shows errors, overlaps or shifted results for most models.
4. **Keep the step short** compared with the agent radius, the distance the model keeps from walls and the width of the smallest target: at 1.2 m/s, every 0.01 s of ``dt`` adds 1.2 cm to the step.
5. **Use a smaller** ``dt`` **for stiffer force models**, for example a larger ``body_force`` or a smaller ``mass`` in the social force model, and for studies of physical contact between agents.
   Contact forces act on a much shorter time scale than walking; such studies need their own convergence check (see discussion `#1632 <https://github.com/PedestrianDynamics/jupedsim/discussions/1632>`__).
6. **Adjust the trajectory output** when you change ``dt``, see :ref:`output-rate`.

Discussion `#1306 <https://github.com/PedestrianDynamics/jupedsim/discussions/1306>`__ shows such a check for the collision-free speed model of *JuPedSim* 1.x in three scenarios.

The figures and the numbers on this page come from
`make_figures.py <https://github.com/PedestrianDynamics/jupedsim/blob/master/jupedsim.org/docs/understanding/time_step/make_figures.py>`__,
next to the source of this page.
They were computed with *JuPedSim* at commit `4519e27 <https://github.com/PedestrianDynamics/jupedsim/commit/4519e27e5>`__.
To reproduce them, run it from the root of the repository with a build of *JuPedSim* on the path:

.. code:: bash

    PYTHONPATH=<build-dir>/stage uv run jupedsim.org/docs/understanding/time_step/make_figures.py

The script prints the numbers and writes the figures next to itself.
It reuses the sweep results stored in ``dt_sweep.csv``; add ``--sweep`` to run the sweep again, which takes a few minutes.

.. rubric:: References

.. [#koster2013] G. Köster, F. Treml, M. Gödel, *Avoiding numerical pitfalls in social force models*, Phys. Rev. E 87, 063305 (2013), `doi:10.1103/PhysRevE.87.063305 <https://doi.org/10.1103/PhysRevE.87.063305>`__.
.. [#cfsm] `The collision-free speed model <https://pedestriandynamics.org/models/collision_free_speed_model/#balancing-collision-avoidance-with-performance-selecting-the-appropriate-time-step>`__, pedestriandynamics.org.
