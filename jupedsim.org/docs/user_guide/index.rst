==========
User Guide
==========

A simulation in *JuPedSim* combines a geometry, agents, a movement model, and routing.

- The **geometry** defines where pedestrians can walk.
- **Agents** represent the pedestrians.
- Their **movement model** determines how they move and respond to other agents and walls.
- **Routing** determines their targets and guides agents toward them.

.. admonition:: Customize Your Simulation
   :class: tip

   You can write your own movement models and control routing in detail.
   See :doc:`agents/python_models` and
   :doc:`routing/advanced_navigation`.

The user guide explains how *JuPedSim* works and how to use it. The guide covers the following sections:

.. list-table::
    :widths: 30 70

    * - :doc:`Simulation <simulation>`
      - How a simulation is set up and how it runs.
    * - :doc:`Geometry <geometry/index>`
      - The area agents walk on: floors, obstacles, stairs and ramps.
    * - :doc:`Agents and Models <agents/index>`
      - Adding, changing and removing agents, and the pedestrian models that calculate their movement.
    * - :doc:`Routing <routing/index>`
      - How agents find their way: targets, routes and floor fields.
    * - :doc:`Output <output>`
      - Write trajectories and read them back.
    * - :doc:`Debugging </debugging/index>`
      - Measure and profile a simulation.
    * - :doc:`Common Problems </understanding/index>`
      - Behaviour you may see in your own runs, and how it arises.

.. toctree::
    :maxdepth: 1
    :hidden:

    Simulation <simulation>
    Geometry <geometry/index>
    Agents and Models <agents/index>
    Routing <routing/index>
    Output <output>
    Debugging </debugging/index>
    Common Problems </understanding/index>
