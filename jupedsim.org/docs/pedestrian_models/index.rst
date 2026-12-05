=================
Pedestrian Models
=================

.. toctree::
   :hidden:

   motivation_collision_free_speed_model

JuPedSim allows creating pedestrian simulations with different microscopic
models. Below is a list of all the models that are currently available. Please
refer to the links in the respective section for a detailed discussion of the
respective model. To write a model of your own in Python, see
:doc:`/cookbook/models`.


**************************
Collision Free Speed Model
**************************

The collision-free speed model is a mathematical approach designed for
pedestrian dynamics, emphasizing the prevention of collisions among agents. The
direction in which an agent moves is determined through a combination of
exponential repulsion from nearby agents. The strength of this repulsion is
influenced by the proximity to others within their surroundings; in the
published model all directions count equally. Agents adjust their
speed according to the nearest neighbor in their headway, allowing them to
navigate through congested areas without overlapping or obstructing each other.
The collision-free speed model takes into account the length of the agent,
which determines the required space for movement, and the maximum achievable
speed of the agent. This simplified and computationally efficient model aims to
mirror real-world pedestrian behaviors while maintaining smooth movement
dynamics.

The collision-free speed model is available in three variants in JuPedSim:

- :class:`~jupedsim.CollisionFreeSpeedModel` is the default and recommended
  variant. Its repulsion parameters are per-agent. It keeps improving with
  fixes and tuning.
- :class:`~jupedsim.CollisionFreeSpeedModelTordeux2016` is the model as
  published by `Tordeux et al. (2016) <https://arxiv.org/abs/1512.05597>`__.
  Its repulsion parameters (``strength_neighbor_repulsion``,
  ``range_neighbor_repulsion``, ``strength_geometry_repulsion``,
  ``range_geometry_repulsion``) are model-level constructor arguments shared
  by all agents. It is kept unchanged so that results stay reproducible
  against the paper.
- :class:`~jupedsim.MotivationCollisionFreeSpeedModel` is the model as
  published by `Üsten et al. (2026) <https://arxiv.org/abs/2604.26858>`__. It
  uses a different steering approach (rotational steering with heading
  relaxation) and is also kept unchanged.

:class:`~jupedsim.CollisionFreeSpeedModel` differs from the published model in
three ways. First, ``neighbor_repulsion_anisotropy`` :math:`\lambda` adds a
vision factor like that of the Generalized Centrifugal Force Model: the
repulsion of a neighbor is weighted by
:math:`1 - \lambda + \lambda \max(0, \cos\theta)`, where :math:`\theta` is
its angle to the desired direction. With :math:`\lambda = 1` neighbors behind
are ignored, with the default 0.5 they count half, and 0 restores the
isotropic repulsion of the paper. This reduces deadlocks in front of narrow
bottlenecks. Second, its default parameters come
from a joint calibration on the Hermes bottleneck and the CrowdQueue gate
experiments, described in the article `How the CollisionFreeSpeedModel
defaults were calibrated </articles/collision-free-speed-model-defaults.html>`__. The desired speed
keeps its default of 1.2 m/s.

Third, agents cannot stay stuck forever. In the published model the speed is
the free spacing ahead divided by the time gap, so two agents in contact, each
in the other's way, both get speed 0 and never move again; walls pressing them
together at a narrow entrance make this likely. An agent slower than 0.03 m/s
first tries its route direction and walks along it if it is not stuck there
too and stays its radius away from walls. Otherwise it may yield: it steps back against its route for 0.5 s, at most
0.1 m/s and never closer than its radius to a wall behind. Of two agents that
block each other, the one heading more directly into the other yields; a
neighbor heading away is waited for instead. If the neighbor in front has been
yielding for 0.3 s and the agent is still stuck, the agent yields too, so a
yield passes back through a jam until someone has room. These moves keep the
spacing check along the direction moved and approach no neighbor by more than
half of their gap, so two agents moving at the same time do not overlap.

The per-agent parameters are set when adding an agent (via
:class:`~jupedsim.CollisionFreeSpeedModelTordeux2016State`,
:class:`~jupedsim.CollisionFreeSpeedModelState` or
:class:`~jupedsim.MotivationCollisionFreeSpeedModelState`) and can be changed at any
time through the agent handle.

In :class:`~jupedsim.MotivationCollisionFreeSpeedModel` the same per-agent base
parameters are available (via
:class:`~jupedsim.MotivationCollisionFreeSpeedModelState`), plus rotational steering controls
(``range_x_scale``, ``range_y_scale``, ``theta_max_upper_bound``)
and ``agent_buffer``.
It also uses temporal heading relaxation to damp rapid left-right turning
changes and a tiny deterministic reverse-speed floor to help unblock contact
situations.

See the `MotivationCollisionFreeSpeedModel specification
<motivation_collision_free_speed_model.html>`_ for full details.

A `detailed description
<https://pedestriandynamics.org/models/collision_free_speed_model/>`__ is
available on `PedestrianDynamics`_.

The original publication can be found at https://arxiv.org/abs/1512.05597

How the repulsion and the time gap change overlaps, flows and clogging is shown
in :doc:`/understanding/model_parameters`.

.. rubric:: Example

The following script lets 20 agents leave a room through a door with this
model. The model-wide parameters go to :class:`~jupedsim.CollisionFreeSpeedModel`, the
parameters of each agent to :class:`~jupedsim.CollisionFreeSpeedModelState`, so agents can differ:

.. literalinclude:: collision_free_speed.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

Full script: :download:`collision_free_speed.py <collision_free_speed.py>`

***************************
Anticipation Velocity Model
***************************
The anticipation velocity model (AVM) is a mathematical approach for pedestrian
dynamics that prevents collisions through anticipatory behavior. The model divides
anticipation into three components: situation perception, future prediction, and
strategy selection.
Building upon the collision-free speed model (CSM), AVM determines agent movement
through exponential repulsion from nearby agents. Unlike CSM, the influence
direction is orthogonal to the agent's desired direction.
Repulsion strength is affected by agents within the perception field -
specifically, those in the union of two half-planes where the agent moves or
intends to move. Agents adjust their speed based on anticipated distance to the
nearest neighbor in their headway, enabling navigation through congested areas
without overlap.
The model incorporates a reaction time factor to adjust the turning process rate
from the current to the new direction.

**Wall Influence**

Walls are treated as gliding surfaces, meaning that agents adjust their movement
to avoid collisions while maintaining smooth trajectories along wall boundaries.
The influence of walls on an agent's movement is determined based on their distance
to the wall and the direction of their movement.
The following rules govern the behavior:

1. **Critical Wall Distance**:
    - A critical wall distance is defined as the sum of the agent's radius and
      a configurable buffer distance (`wall_buffer_distance`).
    - If an agent comes within this critical distance to a wall,
      their direction is adjusted to ensure a minimum distance is maintained.

2. **Influence Start Distance**:
    - An influence start distance is set at twice the critical wall distance to
      allow for smoother adjustments as the agent approaches the wall.

3. **Direction Adjustment**:
    - When an agent is within the critical wall distance and moving toward the wall:
        - The direction is projected parallel to the wall to ensure no penetration occurs.
        - A small outward component is added to maintain the minimum distance from the wall.
    - When an agent is between the critical wall distance and the influence start distance:
        - If moving toward the wall, their direction is adjusted with a smooth transition
          factor to gradually reduce components moving perpendicular to the wall.

4. **Wall Direction Handling**:
    - The agent's movement direction is decomposed into parallel and perpendicular
      components relative to the wall surface.
    - Adjustments are applied only to the perpendicular component, ensuring the parallel
      component remains intact for smooth movement along the wall.

In summary, walls do not affect the speed of agents, only their direction.
Agents glide along walls by adjusting their direction while maintaining the
desired movement as much as possible. When necessary, the influence transitions smoothly
as the agent moves closer to or farther from the wall.

The anticipation velocity model takes into account the length of the agent,
which determines the required space for movement, and the maximum achievable
speed of the agent. This simplified and computationally efficient model aims to
mirror real-world pedestrian behaviors while maintaining smooth movement
dynamics.

The parameters of the anticipation velocity model can be defined per-agent.

In :class:`~jupedsim.AnticipationVelocityModel` neighbor and wall
parameters are per-agent parameters that can be set individually via
:class:`~jupedsim.AnticipationVelocityModelState` and can be
changed at any time.

For an in-depth explanation of the model, refer to the 
`detailed description <https://pedestriandynamics.org/models/anticipation_velocity_model/>`__ 
available on the `PedestrianDynamics`_ website.

The original research is published in 
`Transportation Research Part C <https://doi.org/10.1016/j.trc.2021.103464>`_.

Why agents of this model can block each other at narrow doors is shown in
:ref:`clogging`.

.. rubric:: Example

The following script lets 20 agents leave a room through a door with this
model. The model-wide parameters go to :class:`~jupedsim.AnticipationVelocityModel`, the
parameters of each agent to :class:`~jupedsim.AnticipationVelocityModelState`, so agents can differ:

.. literalinclude:: anticipation_velocity.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

Full script: :download:`anticipation_velocity.py <anticipation_velocity.py>`

***********************************
Generalized Centrifugal Force Model
***********************************

The Generalized Centrifugal Force Model is a force-based model that defines
the movement of pedestrians through the combination of small-range forces. This
model represents the spatial requirement of pedestrians, including their body
asymmetry, in an elliptical shape with two axes dependent on speed. The
semi-axis representing the dynamic space requirement in the direction of motion
increases proportionally as speed increases. Conversely, the semi-axis along
the shoulder direction decreases with higher velocities.

A `detailed description
<https://pedestriandynamics.org/models/generalized_centrifugal_force_model/>`__
is available on `PedestrianDynamics`_.

.. note::
   The implementation does not allow to modify all parameters described.
   Espcially the following parameters are defined constant as:

   * :math:`r'_c = r_c - r_{eps}`
   * :math:`s_0 = \tilde{l} - r_{eps}`
   * :math:`\tilde{l} = 0.5`

The original publication can be found at https://arxiv.org/abs/1008.4297

Overlaps of the ellipses at the default values, and agents thrown against the
walls by a strong repulsion, are shown in :ref:`neighbour-repulsion`.

.. rubric:: Example

The following script lets 20 agents leave a room through a door with this
model. The model-wide parameters go to :class:`~jupedsim.GeneralizedCentrifugalForceModel`, the
parameters of each agent to :class:`~jupedsim.GeneralizedCentrifugalForceModelState`, so agents can differ:

.. literalinclude:: generalized_centrifugal_force.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

Full script: :download:`generalized_centrifugal_force.py <generalized_centrifugal_force.py>`

******************
Social Force Model
******************

The Social Force Model [1] is a force-based model that defines the movement of
pedestrians by the combination of different social forces affecting an
individual. The model defines forces that affect an individual:

* A driving force
* A repulsive force
* An obstacle force

The driving force represents a person’s desire to move in a certain direction,
independent of other people and obstacles. The repulsive force is caused by the
interaction between the individuals and causes them to avoid each other in
order to avoid collisions. The obstacle force acts in a similar way to the
person force to avoid collisions with obstacles in the environment.

A `detailed description
<https://pedestriandynamics.org/models/social_force_model/>`__ is available on
`PedestrianDynamics`_.

What happens when agents start with overlapping bodies is shown in
:ref:`overlapping start <overlapping-start>`, and why a single agent can stop in
front of a narrow door in :ref:`single-agent-door`.

.. rubric:: Example

The following script lets 20 agents leave a room through a door with this
model. The model-wide parameters go to :class:`~jupedsim.SocialForceModel`, the
parameters of each agent to :class:`~jupedsim.SocialForceModelState`, so agents can differ:

.. literalinclude:: social_force.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

Full script: :download:`social_force.py <social_force.py>`

****************
WarpDriver Model
****************

The WarpDriver model computes collision-free velocities using probabilistic
collision fields. Each agent projects its trajectory forward in time, evaluates
the collision probability with every neighbor via a warped intrinsic field, and
adjusts its velocity through gradient descent on the resulting probability
landscape. The model is based on Wolinski, Lin, and Pettré (2016).

The pipeline per agent per timestep:
**Setup** (project trajectory) → **Perceive** (warp + sample intrinsic field
per neighbor) → **Solve** (gradient descent via integrals over the collision
probability landscape).

Key features:

* Probabilistic collision prediction via precomputed intrinsic fields
* Five composable warp operators for coordinate transforms between agents
* Gradient-based velocity correction (speed model, not force-based)
* Stuck detection with lateral detour to break narrow-passage deadlocks

The parameters of the WarpDriver model include model-level parameters (shared
by all agents: ``sigma``, ``time_horizon``, ``step_size``,
``time_uncertainty``, ``velocity_uncertainty_x``, ``velocity_uncertainty_y``,
``num_samples`` and ``rng_seed``, passed to
:class:`~jupedsim.WarpDriverModel`) and per-agent parameters
(``desired_speed`` and ``radius``, set via
:class:`~jupedsim.WarpDriverModelState`) that can be modified at runtime.

See the `full WarpDriver model documentation <warp_driver_model.html>`_ for
a detailed description of the algorithm, equations, warp operators, and
parameters.

The original publication: Wolinski, D., Lin, M. C., and Pettré, J. (2016).
*WarpDriver: Context-Aware Probabilistic Motion Prediction for Crowd
Simulation*. IEEE Transactions on Visualization and Computer Graphics, 22(12),
2466–2480.

.. rubric:: Example

The following script lets 20 agents leave a room through a door with this
model. The model-wide parameters go to :class:`~jupedsim.WarpDriverModel`, the
parameters of each agent to :class:`~jupedsim.WarpDriverModelState`, so agents can differ:

.. literalinclude:: warp_driver.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

Full script: :download:`warp_driver.py <warp_driver.py>`

.. toctree::
   :hidden:

   warp_driver_model

.. _PedestrianDynamics: https://PedestrianDynamics.org/
