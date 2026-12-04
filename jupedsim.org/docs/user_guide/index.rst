==========
User guide
==========

The user guide explains how *JuPedSim* describes a scenario and runs it.
Read it in order for the full picture, or go to the chapter you need.
For short solutions to single tasks, see the :doc:`/cookbook/index`.

.. list-table::
    :widths: 25 75

    * - :doc:`Geometry </concepts/geometry>`
      - The walkable area: regions, obstacles and the requirements on polygons.
    * - :doc:`Routing </concepts/routing>`
      - Targets, routes and transitions, and how agents find their way: floor fields and direct steering.
    * - :doc:`Pedestrian models </pedestrian_models/index>`
      - The models that move the agents, and their parameters.
    * - :doc:`Output </concepts/custom_serialization>`
      - Writing trajectories: the HDF5 writer, its file layout and writers of your own.
    * - :doc:`Understanding simulation behaviour </understanding/index>`
      - Behaviour you may see in your runs, how it arises and what to change.

.. toctree::
    :maxdepth: 1
    :hidden:

    Geometry </concepts/geometry>
    Routing </concepts/routing>
    Pedestrian models </pedestrian_models/index>
    Output </concepts/custom_serialization>
    Understanding simulation behaviour </understanding/index>
