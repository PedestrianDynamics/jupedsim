========
JuPedSim
========

.. toctree::
   :maxdepth: 1
   :hidden:

   Quickstart <notebooks/getting_started>
   User guide <user_guide/index>
   Cookbook <cookbook/index>
   Examples <notebooks/index>
   API reference <api/jupedsim/index>
   Debugging <debugging/index>
   Cite JuPedSim <citation/citation>
   History <history>
   Disclaimer <disclaimer>

*JuPedSim*, the Jülich Pedestrian Simulator, is an open-source library for the microscopic simulation of pedestrian dynamics.
It combines a C++ core, which runs the simulation efficiently, with a Python API for setting up scenarios: the walkable area, the routes of the agents and the pedestrian model that moves them.
Trajectories are written to HDF5, ready for analysis with `PedPy <https://pedpy.readthedocs.io>`__.
*JuPedSim* was initiated at the Institute for Civil Safety (IAS-7) of Forschungszentrum Jülich and is developed together with a community of contributors.

.. code:: sh

    pip install jupedsim

*JuPedSim* supports Python 3.12 to 3.14.

Where to go
===========

.. list-table::
   :widths: 25 75

   * - :doc:`Quickstart <notebooks/getting_started>`
     - Simulate a bottleneck experiment and compare the flow with the measurement.
   * - :doc:`User guide <user_guide/index>`
     - How *JuPedSim* describes and runs a scenario, and why a simulation behaves as it does.
   * - :doc:`Cookbook <cookbook/index>`
     - Short, runnable answers to *How do I ...?*
   * - :doc:`Examples <notebooks/index>`
     - Complete scenarios with analysis: bottlenecks, corners, lane formation, model comparison.
   * - :doc:`Understanding simulation behaviour <understanding/index>`
     - A result looks wrong? Symptoms, their causes and what to check.
   * - :doc:`API reference <api/jupedsim/index>`
     - Every class and function.

What *JuPedSim* offers
======================

- **Pedestrian models:** collision-free speed models, the anticipation velocity model, the generalized centrifugal force model, the social force model and the warp driver model, or your own model written in Python.
- **Geometry:** walkable areas from shapely polygons, split into regions; floors at different heights joined by stairs.
- **Routing:** routes through waypoints to exits, with transitions that choose the next target always the same, in turn or by load.
  Floor fields lead agents around obstacles; speed fields change the path they take.
  Direct steering sends a single agent to any location.
- **Output:** trajectories and travel times in HDF5.

`PyPI <https://pypi.org/project/jupedsim/>`__ |
`Source <https://github.com/PedestrianDynamics/jupedsim>`__ |
`Issues <https://github.com/PedestrianDynamics/jupedsim/issues>`__ |
`Discussions <https://github.com/PedestrianDynamics/jupedsim/discussions>`__
