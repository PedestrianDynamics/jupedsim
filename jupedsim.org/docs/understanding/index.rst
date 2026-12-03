===================================
Understanding simulation behaviour
===================================

Why do agents ignore an open passage, overlap in front of a door, or walk close to the centre of an empty corridor?
These pages start with behaviour you may see in your own runs.
Each uses a small *JuPedSim* example to explain how the behaviour arises and what you can change or measure to understand your result.

What did you observe?
=====================

.. list-table::
    :header-rows: 1
    :widths: 45 55

    * - What you observe
      - Where to look
    * - Agents take a detour although the passage is open in your geometry.
      - Plot the floor field and check whether the passage is open on the routing grid: :ref:`the-silent-case`, :ref:`check-the-floor-field`.
    * - Agents form lanes near the centre of an otherwise empty corridor.
      - Inspect the direction field and the effect of ``wall_influence_radius``: :ref:`speed-near-walls`.
    * - The bottleneck flow changes when you change ``dt``.
      - Compare the flow at ``dt`` and ``dt / 2`` over several seeds: :ref:`dt-sweep`, :ref:`choosing-dt`.
    * - The run stops with ``move_on_surface(): path hit a wall``.
      - Check when it happens.
        If agents accelerate abruptly just after they were added, inspect their initial spacing and the forces: :ref:`overlapping start <overlapping-start>`, :ref:`neighbour-repulsion`.
        Also check how far agents move in one time step: :ref:`dt-sweep`.
    * - Agents overlap each other or the walls.
      - Inspect the initial positions.
        If bodies already overlap, check the spacing used to place the agents: :ref:`overlapping start <overlapping-start>`.
        If overlaps develop during the run, check the neighbour or wall repulsion and repeat with a smaller time step: :ref:`neighbour-repulsion`, :ref:`wall-repulsion`, :ref:`dt-sweep`.
    * - With the social force model, even a single agent stops in front of a narrow door.
      - Look at the wall repulsion from the two door corners: :ref:`single-agent-door`.
    * - The flow through a door stops and does not resume.
      - Plot the number of agents through the door against time, for several seeds: :ref:`clogging`.

The pages
=========

.. list-table::
    :widths: 25 75

    * - :doc:`Floor fields <floor_field_pitfalls>`
      - How the routing grid sees the geometry: closed passages, detours, and lanes near the centre line.
    * - :doc:`Time step <time_step>`
      - What a larger ``dt`` does to overlaps, flows and thin targets, and how to choose it.
    * - :doc:`Model parameters <model_parameters>`
      - Overlaps, agents pushed into walls, single agents stuck at doors, and clogging.

.. toctree::
    :maxdepth: 1
    :hidden:

    Floor fields <floor_field_pitfalls>
    Time step <time_step>
    Model parameters <model_parameters>
