========
Cookbook
========

The cookbook answers questions of the form *How do I ...?*, for example *How do I split agents between two exits?*
Each recipe solves one task in a short script that you can download and run.
It is for users who have worked through :doc:`Getting started </notebooks/getting_started>` and want to do one specific thing.

Every recipe uses the simplest setting for everything it does not show: a rectangular room, the collision-free speed model and one exit.
The page shows the code that matters for the task and the result to expect; the full script runs on its own and writes its output to the current directory.

.. list-table::
    :widths: 25 75

    * - :doc:`Basics <basics>`
      - A minimal simulation, the time step and output rate, log messages and errors.
    * - :doc:`Geometry <geometry>`
      - Walkable areas with obstacles, from WKT files, and with several floors.
    * - :doc:`Agents <agents>`
      - Start positions, desired speeds, changing parameters during the run, adding and removing agents, and finding them.
    * - :doc:`Routing <routing>`
      - Waypoints, splitting agents between exits, navigation updates, direct steering, speed fields, travel times and shortest paths.
    * - :doc:`Movement models <models>`
      - Your own movement model in Python.
    * - :doc:`Output <output>`
      - Trajectories in HDF5 and in your own format.

.. toctree::
    :maxdepth: 1
    :hidden:

    Basics <basics>
    Geometry <geometry>
    Agents <agents>
    Routing <routing>
    Movement models <models>
    Output <output>
