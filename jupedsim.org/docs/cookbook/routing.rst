=======
Routing
=======

These recipes send agents to targets: through waypoints, to one of several exits, or to a location you choose while the simulation runs.
How routes and floor fields work is explained in :doc:`/user_guide/routing/index`.
Each recipe shows the code that matters for its task; the full script runs on its own.

Send agents through waypoints
=============================

A route is a list of transitions between targets.
A :class:`~jupedsim.FixedTransition` always leads to the same next target.
Here agents walk to waypoint A, then to waypoint B, then to the exit:

.. literalinclude:: routing/waypoints.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

:meth:`~jupedsim.Simulation.reached_targets` reports every target an agent reaches.
Each of the three agents reaches A, B and the exit, in this order.

Full script: :download:`waypoints.py <routing/waypoints.py>`

Split agents between exits in a fixed ratio
===========================================

A :class:`~jupedsim.RoundRobinTransition` sends the agents in turn to its targets, in proportion to their weights.
With weights 2 and 1, two of every three agents take the east exit and one takes the north exit:

.. literalinclude:: routing/round_robin.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

Of the 12 agents, 8 leave through the east exit and 4 through the north exit.

Full script: :download:`round_robin.py <routing/round_robin.py>`

Send each agent to the exit fewest agents head for
==================================================

A :class:`~jupedsim.LeastTargetedTransition` picks a target when an agent joins the route: the one with the fewest agents walking to it at that moment.

.. literalinclude:: routing/least_targeted.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

All 12 agents start close to the east exit, yet 6 leave through the east exit and 6 through the west exit.

Full script: :download:`least_targeted.py <routing/least_targeted.py>`

Let agents take the nearest of several doors
============================================

A waypoint or an exit can have more than one area.
Agents walk to the area they reach soonest.
This exit has a door on the west and a door on the east side of the room:

.. literalinclude:: routing/nearest_area.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

The two agents on the left leave through the west door, the two on the right through the east door.

Full script: :download:`nearest_area.py <routing/nearest_area.py>`

Change an agent's route during the run
======================================

:meth:`Agent.update_navigation() <jupedsim.Agent.update_navigation>` puts an agent on another route while the simulation runs.
Here all agents start towards the east exit, and after 3 s they are sent to the west exit instead:

.. literalinclude:: routing/update_navigation.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]
    :dedent: 4

All three agents leave through the west exit.

Full script: :download:`update_navigation.py <routing/update_navigation.py>`

Start an agent in the middle of a route
=======================================

``first_target=`` lets an agent join a route at a later target, here at waypoint B instead of A.
:attr:`Agent.current_target <jupedsim.Agent.current_target>` tells where an agent heads now:

.. literalinclude:: routing/first_target.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

The same argument of :meth:`Agent.update_navigation() <jupedsim.Agent.update_navigation>` makes a walking agent jump ahead on its route.
In the full script, ``jumper.update_navigation(first_target=exit_)`` sends the third agent straight to the exit after 2 s.

Full script: :download:`first_target.py <routing/first_target.py>`

Steer an agent to a location without a route
============================================

``steer_to=`` sends an agent along the shortest path to a location, without a route (see :doc:`/user_guide/routing/index`).
Your code decides where it goes next.
Here the agent walks the corners of a square, one after another:

.. literalinclude:: routing/direct_steering.py
    :language: python
    :start-at: import

:meth:`~jupedsim.Simulation.reached_targets` tells when the agent arrived, and ``update_navigation(steer_to=...)`` sends it on.
A steered agent never leaves on its own; :meth:`~jupedsim.Simulation.mark_agent_for_removal` removes it.

Full script: :download:`direct_steering.py <routing/direct_steering.py>`

Make agents walk around a slow area
===================================

Agents follow the travel time to their target, computed from a grid of walking speeds.
Lowering the speeds in an area, for example where there is smoke, makes the way through it look longer, so agents walk around it.
The speed field changes only the route, not how fast the agents walk.
:meth:`~jupedsim.Simulation.set_default_speed_field` applies to every target in a region:

.. literalinclude:: routing/speed_fields.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

The agents start in front of the slow area and pass below it, up to 2.9 m off the straight line to the exit.

Full script: :download:`speed_fields.py <routing/speed_fields.py>`

Use a speed field for one target only
=====================================

:meth:`~jupedsim.Simulation.set_custom_speed_field` changes the speeds for one target; other targets keep the default speed field.
Here the middle of the room is slow on the way to the exit only:

.. literalinclude:: routing/custom_speed_field.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

The agent leaving through the exit walks around the middle, while the agent heading for the meeting point in the middle walks straight in.
:meth:`~jupedsim.Simulation.clear_custom_speed_field` goes back to the default speed field.
The script also sets the grid with :class:`~jupedsim.FloorfieldOptions`: its cell size and how far from walls agents are slowed down.

Full script: :download:`custom_speed_field.py <routing/custom_speed_field.py>`

Plot travel times
=================

Every target has a floor field: for each cell of a grid, the time it takes to walk to the target.
:meth:`~jupedsim.Simulation.travel_times` returns the grid of every region, and :meth:`~jupedsim.Simulation.travel_time` the value at one location.
``Hdf5TrajectoryWriter(write_travel_times=True)`` stores the fields in the trajectory file, where :class:`~jupedsim.Hdf5TrajectoryLoader` reads them back:

.. literalinclude:: routing/travel_times.py
    :language: python
    :start-at: import

Travel times are computed at the speeds of the speed field, up to 1 m/s, not at the agents' desired speeds.
The script writes ``travel_times.png`` and prints that the fields in the file are the same as the live ones.

Full script: :download:`travel_times.py <routing/travel_times.py>`

Find the shortest path between two points
=========================================

:class:`~jupedsim.SurfaceMeshShortestPathRoutingEngine` finds the shortest path over the walkable area of a geometry, around obstacles and across floors.
It works without a simulation:

.. literalinclude:: routing/shortest_path.py
    :language: python
    :start-at: import

The path keeps :meth:`~jupedsim.SurfaceMeshShortestPathRoutingEngine.wall_clearance` metres away from walls.
Here it leads around the obstacle in 4 points and 19.5 m.

Full script: :download:`shortest_path.py <routing/shortest_path.py>`
