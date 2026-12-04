==========
User guide
==========

The user guide explains how *JuPedSim* describes a scenario and runs it.
Read it in order for the full picture, or go to the chapter you need.
For short solutions to single tasks, see the :doc:`/cookbook/index`.

.. list-table::
    :widths: 25 75

    * - :doc:`Geometry </concepts/geometry>`
      - The walkable area: regions, obstacles, and floors joined by stairs.
    * - :doc:`Simulation and agents </concepts/simulation>`
      - Setting up and running a simulation; adding agents, their state and handles; leaving, records and errors.
    * - :doc:`Routing </concepts/routing>`
      - Targets, routes and transitions; rerouting and direct steering; way finding with floor fields.
    * - :doc:`Pedestrian models </pedestrian_models/index>`
      - The models that move the agents, and their parameters.
    * - :doc:`Output </concepts/output>`
      - Writing and reading trajectories and travel times, the HDF5 file format, writers of your own.
    * - :doc:`Understanding simulation behaviour </understanding/index>`
      - Behaviour you may see in your runs, how it arises and what to change.

.. toctree::
    :maxdepth: 1
    :hidden:

    Geometry </concepts/geometry>
    Simulation and agents </concepts/simulation>
    Routing </concepts/routing>
    Pedestrian models </pedestrian_models/index>
    Output </concepts/output>
    Understanding simulation behaviour </understanding/index>
