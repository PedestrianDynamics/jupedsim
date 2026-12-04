======
Agents
======

These recipes place agents, give them their own parameters, add and remove them while the simulation runs, and find them by position or name.
How agents, their state and their handles work is explained in :doc:`/concepts/simulation`.

Place agents in an area
=======================

The ``distribute_*`` functions compute start positions: lists of ``(x, y)`` points inside a polygon that keep a minimum distance to each other and to the polygon's boundary.
Pass a ``seed`` to get the same positions on every run.
Keep the minimum distance above twice the agents' radius: with a force model, agents that start overlapping are pushed apart abruptly, see :ref:`overlapping start <overlapping-start>`.
This script runs no simulation; it plots the positions of every function:

.. literalinclude:: agents/distribute.py
    :language: python
    :start-at: import

The script writes ``distribute.png``.
Add an agent at each position with ``simulation.add_agent(region.at(*position), route=route)``.

Full script: :download:`distribute.py <agents/distribute.py>`

Give agents different desired speeds
====================================

Every agent has its own model state; :doc:`/pedestrian_models/index` lists the parameters of every model.
``desired_speed`` (m/s) is the speed an agent walks at when nothing is in its way:

.. literalinclude:: agents/desired_speed.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

The two agents with 1.5 m/s leave the corridor after 12 s, the two with 0.6 m/s after 30 s.

Full script: :download:`desired_speed.py <agents/desired_speed.py>`

Change an agent's parameters during the run
===========================================

:attr:`Agent.state <jupedsim.Agent.state>` gives read and write access to the model state of a running agent.
Here all agents walk at 0.5 m/s for 5 s; then, as if an alarm went off, they speed up:

.. literalinclude:: agents/change_state.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]
    :dedent: 4

*JuPedSim* checks an agent's parameters only when the agent is added, not when you change them later.

Full script: :download:`change_state.py <agents/change_state.py>`

Add agents during the run and remove them without an exit
=========================================================

A source adds a new agent every second while nobody stands at the entrance of a corridor.
Agents that reach the far end are removed with :meth:`~jupedsim.Simulation.mark_agent_for_removal`, and :meth:`~jupedsim.Simulation.removed_agents` reports who left:

.. literalinclude:: agents/add_and_remove.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

The far end is a waypoint, so agents stop there instead of leaving on their own.
After 20 s, 5 agents have been removed and 13 are still walking.

Full script: :download:`add_and_remove.py <agents/add_and_remove.py>`

Find agents by position or name
===============================

:meth:`~jupedsim.Simulation.agent_locations` returns the ids, positions and regions of all agents as numpy arrays, the fast way to read everyone at once.
:meth:`~jupedsim.Simulation.agents_in_range` and :meth:`~jupedsim.Simulation.agents_in_polygon` return the agents near a point or inside an area, and :meth:`~jupedsim.Simulation.agent` one agent by the name given in ``add_agent``:

.. literalinclude:: agents/query.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]
    :dedent: 4

Full script: :download:`query.py <agents/query.py>`
