=================
Pedestrian models
=================

The built-in models and their parameters are described in :doc:`/pedestrian_models/index`.
This recipe adds a model of your own.

Write your own movement model in Python
=======================================

Subclass :class:`~jupedsim.CustomOperationalModel` and implement ``compute_next_state``.
It receives an agent's state and what the agent perceives in this step, and returns a new state and the movement ``(dx, dy)`` of the agent in this step.
Keep the state immutable, for example as a frozen dataclass, and return a new one with ``dataclasses.replace``.

This model walks towards the target at the desired speed and stops while another agent stands close ahead:

.. literalinclude:: models/custom_python.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

In the full script, a fast agent starts behind a slow one in a narrow corridor and stops whenever it catches up.
Python models are much slower than the built-in ones.

Full script: :download:`custom_python.py <models/custom_python.py>`
