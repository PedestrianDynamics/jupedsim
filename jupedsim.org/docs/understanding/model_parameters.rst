=====================================
Model parameters: what to watch for
=====================================

Every operational model has parameters that set how strongly agents repel each other and the walls, how far this repulsion reaches, and how much space an agent keeps in front of it.
The defaults give plausible motion in simple scenarios.
However, values far from the defaults can give motion that is plainly wrong, and *JuPedSim* rejects only values outside wide limits.
In this page, we show the three problems users report most often: agents that overlap, agents that leave the walkable area, and agents that clog at a door.
For each, we give the cause, how to recognise it and what to change.

All results come from one scenario: agents leave an 8 m × 8 m room through a door 2 m long into a second room, as in the clips below.
Unless stated otherwise, 30 agents start at least 1 m apart, the door is 1.2 m wide, ``dt`` is 0.01 s, and each value is the mean over 5 seeds.
We change one parameter at a time, by a factor relative to its default.

Symptoms
========

.. list-table::
    :header-rows: 1
    :widths: 40 40 20

    * - What you see
      - Likely cause
      - Section
    * - Agents overlap each other.
      - The neighbour repulsion is too weak, or the generalized centrifugal force model runs with its defaults.
      - :ref:`neighbour-repulsion`
    * - Agents move back and forth, the flow is low.
      - The neighbour repulsion is too strong.
      - :ref:`neighbour-repulsion`
    * - ``iterate()`` fails with ``move_on_surface(): path hit a wall``.
      - A force model with too strong neighbour repulsion, or a speed model without wall repulsion.
      - :ref:`neighbour-repulsion`, :ref:`wall-repulsion`
    * - Agents overlap walls.
      - The wall repulsion is too weak.
      - :ref:`wall-repulsion`
    * - A single agent stops in front of a door, or just before an exit along a wall.
      - The wall repulsion of the social force model reaches too far.
      - :ref:`single-agent-door`
    * - The flow through a door stops and does not resume.
      - Clogging: a small time gap, or a door that is narrow compared with the agents.
      - :ref:`clogging`
    * - Nothing looks wrong, but flow or evacuation time differ from data.
      - Parameters that were not calibrated for the scenario.
      - :ref:`silent-parameters`

The figures use these measures:

- **Overlap**: share of agents whose body intersects another body (or a wall), sampled every 0.1 s.
  A body is a circle with the agent radius.
  For the generalized centrifugal force model it is an ellipse with the semi-axis ``a_min`` along the walking direction and the speed-dependent semi-axis between ``b_min`` and ``b_max`` across it.
- **Backward steps**: share of steps in which an agent moves against its walking direction, given by the floor field, faster than 0.1 m/s.
  It depends on the scenario, since agents in a queue step back more often than agents walking freely; compare it only within one scenario.
- **Flow**: number of agents that passed the middle of the door, minus one, divided by the time between the first and the last passage.
- **Failed run**: ``iterate()`` raised a :class:`~jupedsim.SimulationError`.

.. _neighbour-repulsion:

Neighbour repulsion: overlaps and oscillations
==============================================

We vary ``agent_scale`` of the :class:`~jupedsim.SocialForceModel` (default 2000 N), ``strength_neighbor_repulsion`` of the :class:`~jupedsim.GeneralizedCentrifugalForceModel` (default 0.3) and ``strength_neighbor_repulsion`` of the :class:`~jupedsim.CollisionFreeSpeedModel` (default 3.34).

.. figure:: model_parameters/neighbour_repulsion.png
    :alt: Four panels against the strength of the neighbour repulsion, from 0.1 to 30 times the default, for three models: share of overlapping agents, share of backward steps, flow through the door and share of failed runs.

    Overlaps, backward steps, flow and failed runs against the strength of the neighbour repulsion.
    Mean over 5 seeds; overlaps, backward steps and flow only over runs without an error.

In a force-based model the repulsion has to do two things.
It keeps agents apart, and it must not push them backward.
These two requirements conflict [#chraibi2013]_.
A repulsion strong enough to prevent overlaps makes agents oscillate, and a repulsion weak enough to avoid oscillations lets them overlap.
The figure shows this for the social force model.
At 0.1 times the default, 12.2 % of the agents overlap another agent.
At the default, no agent overlaps.
However, 7.4 % of all steps go backward, and at 30 times the default 10.8 %.
At the same time, the flow drops from 0.48 /s to 0.28 /s.

.. raw:: html

    <video controls muted playsinline preload="metadata" width="100%" src="../_static/model_parameters/duality.mp4"></video>

The generalized centrifugal force model overlaps already at its defaults: 23.8 % of the agents overlap another one.
The flow is 0.44 /s.
The default ellipse of a standing agent is 0.8 m wide (``b_max=0.4``), so two slow agents do not fit side by side into the 1.2 m door.
However, the width is not the main reason for the low flow: with ``b_max=0.2`` the overlaps drop to 10.4 %, but the flow rises only to 0.53 /s.
At 3 times the default strength, no agent overlaps.
However, only 16 of 30 agents pass the door within 90 s.
At 10 times the default, all 5 runs stop after 0.97 s on average with ``path hit a wall``.
The repulsion between the starting positions throws agents against the walls, as the clip shows.

.. raw:: html

    <video controls muted playsinline preload="metadata" width="100%" src="../_static/model_parameters/strong_repulsion.mp4"></video>

In *JuPedSim* 1.x such agents crossed the walls and left the walkable area.
Since 2.0, an agent's centre cannot cross a wall.
Instead, the run stops with ``move_on_surface(): path hit a wall``.
However, the body of an agent can still overlap a wall, see :ref:`wall-repulsion`.

.. _overlapping-start:

The social force model shows the same failure with its default parameters, when the agents start too close.
We place 80 agents at least 0.5 m apart.
With the default radius of 0.3 m, many bodies overlap at the start, and :meth:`~jupedsim.Simulation.add_agent` accepts them (see :ref:`model-checks`).
The contact force between overlapping bodies (``body_force``, 120000 N/m) accelerates the agents.
Within a few steps, the speeds grow to up to 310 m/s, i.e. 3 m per step (5 seeds; 248 m/s in the run of the clip).
All 5 runs stop after 0.05 s to 0.08 s with ``path hit a wall``.
In the clip, the black lines show the next step of the fast agents, which reaches through the walls.

.. raw:: html

    <video controls muted playsinline preload="metadata" width="100%" src="../_static/model_parameters/sfm_overlapping_start.mp4"></video>

With half the time step, the runs do not stop.
However, the agents still reach 25 m/s.
A smaller time step therefore removes the error, but not its cause.
The remedy is a start without overlaps: with a radius of 0.26 m at the same positions, no agent is faster than 2 m/s.
The speed models have no contact force and do not show this failure.

The collision-free speed model shows no overlaps at any strength, since an agent stops before it touches the agent in front of it.
However, backward steps increase from 1.1 % at the default to 15.4 % at 30 times the default, and the flow drops from 2.16 /s to 1.56 /s.
At 0.1 times the default, agents stop in front of the door for good in 4 of 5 runs, and only 19 of 30 pass within 90 s on average.

.. _wall-repulsion:

Wall repulsion: agents leave the area or get stuck
==================================================

We vary ``obstacle_scale`` of the social force model (default 2000 N), ``strength_wall_repulsion`` of the generalized centrifugal force model (default 0.2) and ``strength_geometry_repulsion`` of the collision-free speed model (default 5.77).

.. figure:: model_parameters/wall_repulsion.png
    :alt: Three panels against the strength of the wall repulsion, from 0 to 10 times the default, for three models: share of agents overlapping a wall, flow through the door and share of failed runs.

    Wall overlaps, flow and failed runs against the strength of the wall repulsion (mean over 5 seeds).

Without wall repulsion, nothing keeps an agent of the collision-free speed model away from a wall.
All 5 runs stop after 4.7 s on average with ``path hit a wall``.
At 0.1 times the default, the runs complete.
However, 0.27 % of the agents overlap a wall, and the flow rises from 2.16 /s to 2.37 /s, since the door is effectively wider.
The social force model does not stop without wall repulsion.
Instead, 20.0 % of its agents overlap a wall, and 5.5 % at 0.1 times the default.
The wall repulsion of the generalized centrifugal force model has little effect up to 3 times its default.

.. raw:: html

    <video controls muted playsinline preload="metadata" width="100%" src="../_static/model_parameters/no_wall_repulsion.mp4"></video>

Too much wall repulsion makes the door narrower.
At 10 times the default, only 24 of 30 agents of the social force model pass within 90 s, and the flow drops from 0.48 /s to 0.34 /s.

.. _single-agent-door:

Why does a single agent stop in front of an open door?
------------------------------------------------------

Try the same door with one agent.
In the social force model, repulsion from the two corners can stop the agent before it enters the opening.
This happens even with the default values.
The wall force is ``obstacle_scale`` × exp((``radius`` − *d*) / ``force_distance``), with *d* the distance of the agent's centre from the wall.
It reaches beyond the body.
An agent walking towards a wall stops where this force equals its driving force ``mass`` × ``desired_speed`` / ``reaction_time``, i.e. 128 N with the defaults.
That is 0.52 m from the wall, 0.22 m in front of its body.
Therefore, an exit area along a wall must reach further than 0.52 m from that wall, otherwise the agent never enters it.
The two corners of a door push back in the same way.
From the balance of forces we estimate that a single agent with default values cannot enter a door narrower than 0.92 m.
In the simulation it gets stuck at 0.88 m and passes at 0.90 m.
With 3 times ``obstacle_scale``, the limit rises to 1.09 m (simulation: stuck at 1.04 m, passes at 1.08 m), and a 1 m door is closed:

.. raw:: html

    <video controls muted playsinline preload="metadata" width="100%" src="../_static/model_parameters/door_corners.mp4"></video>

A smaller ``obstacle_scale`` lowers this limit.
However, it lets agents overlap walls, as shown above.

The collision-free speed model has the same limit at a smaller scale: the repulsion of the two corners turns the agent away from the door.
With its defaults, a single agent with a body 0.24 m wide passes a door of 0.37 m and stops in front of narrower ones.
With the default ``cell_size`` of 0.2 m, the floor field already closes doors narrower than 0.4 m (see :doc:`floor_field_pitfalls`), so this limit only shows with a finer grid or with direct steering.

.. _clogging:

Clogging at narrow doors
========================

Xu et al. [#xu2021]_ studied prolonged clogs in bottleneck simulations with a velocity-based model.
Clogs became more frequent with a smaller time gap, a narrower door and a smaller ratio of door width to agent radius.
The time step and the update scheme had no effect.
For the time gap, the door width and the agent radius, the anticipation velocity model of *JuPedSim* shows the same; we did not vary the time step here.
In this section, 80 agents start at least 0.5 m apart, and we run 10 seeds for 150 s.
We call a run stalled when no agent has passed the door for 30 s while agents are left.

.. figure:: model_parameters/clogging.png
    :alt: Left: number of agents through the door against time for 10 runs each of the anticipation velocity model and the collision-free speed model at 0.8 m and 1.2 m doors; the anticipation velocity model at 0.8 m levels off early in every run. Right: positions after 150 s, two agents block each other in front of the 0.8 m door.

    Left: agents through the door over time, 10 runs per model and door width.
    Right: one run of the anticipation velocity model with a 0.8 m door after 150 s.

The :class:`~jupedsim.AnticipationVelocityModel` with its default values (radius 0.2 m, time gap 1.06 s) stalls in 10 of 10 runs at a 0.8 m door, i.e. at a ratio of door width to radius of 4.
Between 4 and 54 of the 80 agents pass before the flow stops.
Two agents stand side by side in front of the door and block each other.
After 150 s, the fastest agent moves at about 1 cm/s.
At a 1.2 m door, no run stalls.
However, with a time gap of 0.3 s, 3 of 20 runs stall at the 1.2 m door.

.. raw:: html

    <video controls muted playsinline preload="metadata" width="100%" src="../_static/model_parameters/clogging.mp4"></video>

The collision-free speed model with its defaults (radius 0.119 m) does not stall in any of the 10 runs at either door.
With the radius and time gap of Xu et al. (0.2 m and 0.3 s), it does not stall either, and all 80 agents pass at the 0.8 m door in every run.
Its forces keep agents from locking each other here.
Once two agents lock each other, however, they stay where they are, as in the anticipation velocity model: neither model has a mechanism that frees them.

A clog does not raise an error.
The simulation runs on with agents at rest until it reaches the end time.
To detect it, plot the number of agents that passed the door against time and look for a plateau while agents are still waiting.
Since clogs are random, check several seeds: at the 0.8 m door between 4 and 54 agents passed, depending on the seed.

.. _silent-parameters:

Parameters that change the result without a symptom
===================================================

Most parameters change the result without any visible problem.
For example, the time gap of the collision-free speed model sets the flow.
At the 1.2 m door with 80 agents, the flow is 2.29 ± 0.07 /s with the default of 1.01 s, 4.02 ± 0.17 /s with 0.5 s and 5.57 ± 0.13 /s with 0.3 s (mean ± standard deviation over 10 seeds).
That is a factor of 2, and every run looks plausible.
Therefore, choose such parameters on the basis of data for your scenario, for example flows through bottlenecks or the relation between speed and density.
A match with the same data used for the choice does not validate the model.
For that, compare with data not used for the calibration.

.. _model-checks:

What *JuPedSim* checks
======================

When an agent is added, :meth:`~jupedsim.Simulation.add_agent` checks its state once.
It raises a :class:`~jupedsim.SimulationError` when the agent starts too close to another agent or to a wall, or when a parameter is outside the limits of its model.
The start checks differ between the models:

- the collision-free speed models and the anticipation velocity model reject an agent whose body overlaps another body, or whose centre is closer to a wall than its radius;
- the social force model and the WarpDriver model reject an agent whose centre is closer to another centre than its own radius, or closer to a wall than half its radius.
  Therefore, they accept agents whose bodies overlap each other or a wall;
- the generalized centrifugal force model rejects overlapping ellipses, and centres closer to a wall than half of the larger of ``a_min`` and ``b_max``.

The parameter limits are, for example:

.. list-table::
    :header-rows: 1

    * - Model
      - Limits
    * - :class:`~jupedsim.CollisionFreeSpeedModel`
      - radius in (0, 2] m, desired speed in [0, 10] m/s, ``time_gap`` in [0.1, 10] s, anisotropy in [0, 1], strengths ≥ 0, ranges > 0
    * - :class:`~jupedsim.AnticipationVelocityModel`
      - radius in (0, 2] m, ``strength_neighbor_repulsion`` in [0, 20], ``range_neighbor_repulsion`` in (0, 5] m, ``wall_buffer_distance`` in [0, 1] m, ``time_gap`` in (0, 10] s, ``reaction_time`` in (0, 1] s
    * - :class:`~jupedsim.GeneralizedCentrifugalForceModel`
      - ``mass`` in [1, 100], ``tau`` in [0.1, 10] s, ``a_min`` and ``b_min`` in [0.1, 1] m, ``b_max`` in [``b_min``, 2] m
    * - :class:`~jupedsim.SocialForceModel`
      - ``mass`` > 0, ``reaction_time`` > 0, desired speed ≥ 0, radius ≥ 0

These limits are wide.
All values used on this page pass them, including a wall repulsion of zero, which stops every run of the collision-free speed model.
Changes made later through the agent's state are not checked: setting ``time_gap=0.01`` and ``radius=5`` on a running agent of the collision-free speed model raises no error.

Recommendations
===============

1. **Start from the defaults** and change one parameter at a time.
   Place agents at least one body width apart, since the social force and WarpDriver models accept overlapping bodies at the start.
2. **Watch overlaps and backward motion together** when you change a repulsion.
   With a force model, removing one of them tends to bring the other.
3. **Keep the wall repulsion above zero.**
   With the social force model, keep exit areas deeper than 0.52 m from a wall, and doors wider than about 0.9 m for single agents.
4. **Plot the passages against time** at every bottleneck, for several seeds, to see clogs.
5. **Calibrate** parameters such as the time gap against data, and validate with other data.
6. **Repeat the run with half the time step** and inspect the same agents again.
   In the overlapping-start example, the smaller step lets the run finish, but agents still reach 25 m/s.

The figures, clips and numbers on this page come from
`make_figures.py <https://github.com/PedestrianDynamics/jupedsim/blob/master/jupedsim.org/docs/understanding/model_parameters/make_figures.py>`__,
next to the source of this page.
They were computed with *JuPedSim* at commit `4519e27 <https://github.com/PedestrianDynamics/jupedsim/commit/4519e27e5>`__.
To reproduce them, run it from the root of the repository with a build of *JuPedSim* on the path:

.. code:: bash

    PYTHONPATH=<build-dir>/stage uv run jupedsim.org/docs/understanding/model_parameters/make_figures.py

The script prints the numbers, writes the figures next to itself and the clips to ``_static/model_parameters``.
It reuses the sweep results stored in ``sweeps.csv``; add ``--sweep`` to run the sweeps again, which takes a few minutes, and ``--clips`` to write the clips again.

.. rubric:: References

.. [#chraibi2013] M. Chraibi, A. Schadschneider, A. Seyfried, *On force-based modeling of pedestrian dynamics*, in: S. Ali et al. (eds.), Modeling, Simulation and Visual Analysis of Crowds, Springer (2013), `doi:10.1007/978-1-4614-8483-7_2 <https://doi.org/10.1007/978-1-4614-8483-7_2>`__.
.. [#xu2021] Q. Xu, M. Chraibi, A. Seyfried, *Prolonged clogs in bottleneck simulations for pedestrian dynamics*, Physica A 573, 125934 (2021), `doi:10.1016/j.physa.2021.125934 <https://doi.org/10.1016/j.physa.2021.125934>`__.
