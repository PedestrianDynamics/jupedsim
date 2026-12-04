========
Examples
========

Each example is a complete scenario: it sets up a simulation, runs it and analyses the result, mostly with `PedPy <https://pedpy.readthedocs.io>`__.
Every page is a notebook that you can download and run.

Bottlenecks and corners
=======================

.. list-table::
    :widths: 35 65

    * - :doc:`double-bottleneck`
      - A crowd passes two bottlenecks in a row: where does the jam form?
    * - :doc:`corner`
      - Speed and paths of agents walking around a corner.

Collective phenomena
====================

.. list-table::
    :widths: 35 65

    * - :doc:`lane-formation`
      - Lanes form in bidirectional flow.
    * - :doc:`single-file`
      - Single-file movement and its fundamental diagram.

Models
======

.. list-table::
    :widths: 35 65

    * - :doc:`model-comparison`
      - Four models in the same scenarios: navigation, obstacle avoidance and evacuation times.
    * - :doc:`motivation`
      - Three groups in a narrow corridor, one of them more motivated, modelled by the time gap of the collision-free speed model.

Routes and steering
===================

.. list-table::
    :widths: 35 65

    * - :doc:`routing`
      - Two groups on different routes to the same exit, and the effect on evacuation times.
    * - :doc:`journey`
      - Different routes around a corner, set by waypoints and transitions.
    * - :doc:`direct_steering`
      - A leader walks through waypoints; the followers are steered to the leader's current position.

.. toctree::
    :maxdepth: 1
    :hidden:

    double-bottleneck
    corner
    lane-formation
    single-file
    model-comparison
    motivation
    routing
    journey
    direct_steering
