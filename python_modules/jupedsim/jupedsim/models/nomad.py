# SPDX-License-Identifier: LGPL-3.0-or-later
"""NOMAD pedestrian model, a community model.

Microscopic force model of Hoogendoorn and Bovy (2003), as specified by
Campanella and in the Python implementation of Sparnaaij et al. (TU Delft). See
:class:`NomadModel`.
"""

from dataclasses import dataclass, replace

import numpy as np
from jupedsim.custom_model import CustomOperationalModel


@dataclass(kw_only=True, frozen=True)
class NomadState:
    """Per-agent state of :class:`NomadModel`.

    Defaults are those of the NOMAD reference implementation,
    https://gitlab.tudelft.nl/active-mode/nomad/-/blob/50557939a1f9bddc55b3e53c1e72c4dd15a044aa/NOMAD/nomad_pedestrian_parameters.py,
    since Campanella et al. (2014) give the equations but no parameter
    values. Forces are per unit mass (accelerations).

    Attributes:
        velocity: Current velocity in m/s. Default (0, 0).
        radius: Disk radius in m. Default 0.25.
        pref_speed: Preferred speed ``v0`` in m/s. Default 1.34.
        tau: Relaxation time of the path-following term in s. Default 0.5.
        a_0: Strength of the normal pedestrian interaction in m/s^2.
            Default 0.7.
        r_0: Range of the normal pedestrian interaction in m. Default 0.5.
        a_1: Strength of the lateral interaction with opposing pedestrians
            in m/s^2. Default 0.85.
        r_1: Range of the lateral interaction in m^2. Default 0.6.
        kappa_0: Normal body force constant per unit mass in 1/s^2.
            Default 1e5.
        kappa_1: Tangential friction constant per unit mass in 1/(m s).
            Default 10.
        a_w: Strength of the wall repulsion in m/s^2. Default 10.
        d_shy: Shy-away distance from walls in m. Default 0.2.
        r_infl: Lateral half axis of the influence area in m. Default 3.
        ie_f: Extent of the influence area in front in m. Default 3.
        ie_b: Extent of the influence area behind in m. Default 1.
        c_plus: Weight of the longitudinal distance to a pedestrian in
            front, the square of ``c0+`` in Eq. 5 of Campanella et al.
            (2014), dimensionless. Default 0.25.
        c_minus: Weight of the longitudinal distance to a pedestrian
            behind, the square of ``c0-`` in Eq. 5, dimensionless.
            Default 0.85.
        t_a: Anticipation time in s. Default 0.25.
        noise: Noise factor in m/s^2. Default 0.001.
    """

    velocity: tuple[float, float] = (0.0, 0.0)
    radius: float = 0.25
    pref_speed: float = 1.34
    tau: float = 0.5
    a_0: float = 0.7
    r_0: float = 0.5
    a_1: float = 0.85
    r_1: float = 0.6
    kappa_0: float = 1e5
    kappa_1: float = 10.0
    a_w: float = 10.0
    d_shy: float = 0.2
    r_infl: float = 3.0
    ie_f: float = 3.0
    ie_b: float = 1.0
    c_plus: float = 0.25
    c_minus: float = 0.85
    t_a: float = 0.25
    noise: float = 0.001


class NomadModel(CustomOperationalModel):
    """NOMAD: anisotropic, anticipating force model.

    M. Campanella, S. P. Hoogendoorn, W. Daamen: "The Nomad model: theory,
    developments and applications", Transportation Research Procedia 2,
    462-467, 2014, DOI 10.1016/j.trpro.2014.09.061 (the equations below);
    S. P. Hoogendoorn, P. H. L. Bovy: "Simulation of pedestrian flows by
    optimal control and differential games", Optimal Control Applications
    and Methods 24(3), 153-172, 2003, DOI 10.1002/oca.727;
    S. P. Hoogendoorn, P. H. L. Bovy: "Pedestrian route-choice and activity
    scheduling theory and models", Transportation Research Part B 38(2),
    169-190, 2004, DOI 10.1016/S0191-2615(03)00007-9; M. Campanella:
    "Microscopic modelling of walking behaviour", PhD thesis, TU Delft,
    2016, DOI 10.4233/uuid:b65e6e12-a85e-4846-9122-0bb9be47a762. The terms below
    follow the Python implementation of M. Sparnaaij, M. C. Campanella,
    D. C. Duives, W. Daamen, S. P. Hoogendoorn: "NOMAD: A microscopic
    pedestrian simulation model", version 1.0, 2023,
    https://gitlab.tudelft.nl/active-mode/nomad. This is a reimplementation,
    not a copy of that code.

    The acceleration of pedestrian ``i`` is::

        a_i = (v0 e_i - v_i) / tau + sum_j F_ij + sum_W F_iW + xi

    with ``e_i`` the route orientation and ``xi`` Gaussian noise.

    **Influence area.** With ``x = x_j - x_i`` split into ``x_v`` along the
    agent's walking direction ``v_i / |v_i|`` and ``x_w`` across it, ``j``
    acts on ``i`` only inside the half ellipses ``(x_v/ie_f)^2 +
    (x_w/r_infl)^2 <= 1`` in front and ``(x_v/ie_b)^2 + (x_w/r_infl)^2 <= 1``
    behind. Neighbours hidden behind a wall are ignored.

    **Anticipation.** For ``j`` in front, both agents are moved ahead by
    ``t_a`` along their velocities; if ``j`` is still in front, ``x`` is the
    vector between the anticipated positions.

    **Pedestrian forces, no contact** (gap ``d = |x| - r_i - r_j >= 0``).
    With the weighted distance ``D = sqrt(c x_v^2 + x_w^2)``, ``c = c_plus``
    in front and ``c_minus`` behind::

        F_ij = - a_0 exp(-(D - r_i - r_j) / r_0) x / |x|

    If ``j`` is in front and walks towards ``i`` (opposing), a lateral term
    is added::

        F_ij += - a_1 exp(-D |x_w| / r_1) x_w / |x_w|

    **Contact** (``d < 0``), with ``n = x / |x|`` and ``t`` its normal::

        F_ij = kappa_0 d n - kappa_1 d ((v_j - v_i) . t) t

    **Walls**, with ``d`` the gap to the wall and ``n`` the unit vector
    towards it: ``-a_w n`` for ``0 <= d <= d_shy / 2``, ``-2 a_w (1 -
    d / d_shy) n`` for ``d_shy / 2 < d <= d_shy``, and the body force and
    sliding friction ``kappa_0 d n + kappa_1 d (v_i . t) t`` for ``d < 0``.

    **Integration.** ``v += a dt``, ``x += v dt`` (semi-implicit Euler), with
    ``|a| <= max_accel`` and ``|v| <= max_speed``. A step that would cross a
    wall is cancelled and the agent stops, as in the reference code.

    **Noise.** Standard deviation ``noise (0.0056 r^2 - 0.1147 r + 1.1091)``
    with ``r = 0.1 s / dt``, the step-size correction of the reference code.

    The middle branch of the wall term is printed as ``1 - (d - d_shy) /
    d_shy`` in Eq. 4 of Campanella et al. (2014), which jumps at both ends;
    the continuous ``2 (1 - d / d_shy)`` of the reference code is used.

    Deviations from the reference implementation:

    * It runs at one fixed ``dt`` for all agents. NOMAD advances each agent
      with a step chosen from its distance to others (0.1 s, 0.02 s or
      0.01 s by default); use ``dt=0.01`` to match its finest step.
    * The reference code bounds the acceleration by comparing ``|a|^2``
      with ``max_accel`` and then scales to ``max_accel``; here ``|a|`` is
      bounded by ``max_accel``, which is the stated intent.
    * Walls are segments, not polygons. Segments that share their closest
      point (a convex corner) act once, as NOMAD applies one force per
      obstacle; counted twice, two corners of a 0.8 m wide entrance hold
      a lone agent in front of it.
    * Agents doing activities (waiting, queueing, seated) are not modelled;
      use JuPedSim stages for that.

    Args:
        max_accel: Bound of the acceleration in m/s^2. Default 10.
        max_speed: Bound of the speed in m/s. Default 3.
        sight_check: Ignore neighbours hidden behind walls. Default True.
        seed: Seed of the noise. Default 0.

    Example:
        .. code:: python

            import jupedsim as jps
            import shapely
            from jupedsim.models.nomad import NomadModel, NomadState

            builder = jps.GeometryBuilder()
            room = builder.add_region(
                polygon=shapely.box(0, 0, 20, 4), height=0.0
            )
            sim = jps.Simulation(
                model=NomadModel(), geometry=builder.build(), dt=0.01
            )
            sim.add_agent(
                room.at(1, 2), steer_to=room.at(19, 2), state=NomadState()
            )
            sim.iterate(1000)
    """

    def __init__(
        self,
        *,
        max_accel: float = 10.0,
        max_speed: float = 3.0,
        sight_check: bool = True,
        seed: int = 0,
    ):
        self.max_accel = max_accel
        self.max_speed = max_speed
        self.sight_check = sight_check
        self._rng = np.random.default_rng(seed)

    # ------------------------------------------------------------ agents
    @staticmethod
    def _contact_force(state, vel, x, dist, gap, v_other):
        n = x / dist[:, None]
        t = np.stack([-n[:, 1], n[:, 0]], axis=1)
        dv_t = np.einsum("ij,ij->i", v_other - vel, t)
        return (
            state.kappa_0 * gap[:, None] * n
            - state.kappa_1 * (gap * dv_t)[:, None] * t
        ).sum(axis=0)

    @staticmethod
    def _anticipate(state, vel, heading, x, v_other):
        """Use the anticipated relative position for neighbours in front."""
        ahead = x @ heading > 0.0
        x_ant = x + (v_other - vel) * state.t_a
        still_ahead = ahead & (x_ant @ heading > 0.0)
        return np.where(still_ahead[:, None], x_ant, x)

    @staticmethod
    def _psychological_force(state, heading, x, v_other, radii):
        dist = np.linalg.norm(x, axis=1)
        keep = dist > 0.0
        x, v_other, radii, dist = (
            x[keep],
            v_other[keep],
            radii[keep],
            dist[keep],
        )
        along = x @ heading
        x_v = along[:, None] * heading[None, :]
        x_w = x - x_v
        w_sq = np.einsum("ij,ij->i", x_w, x_w)
        front = along > 0.0
        extent = np.where(front, state.ie_f, state.ie_b)
        inside = along**2 / extent**2 + w_sq / state.r_infl**2 <= 1.0
        if not inside.any():
            return np.zeros(2)
        x, v_other, radii, dist = (
            x[inside],
            v_other[inside],
            radii[inside],
            dist[inside],
        )
        along, x_w, w_sq, front = (
            along[inside],
            x_w[inside],
            w_sq[inside],
            front[inside],
        )
        c = np.where(front, state.c_plus, state.c_minus)
        weighted = np.sqrt(c * along**2 + w_sq)
        normal = -state.a_0 * np.exp(-(weighted - radii) / state.r_0)
        force = (normal[:, None] * x / dist[:, None]).sum(axis=0)

        # Opposing: in front and walking towards the agent.
        opposing = front & (v_other @ heading < 0.0) & (w_sq > 0.0)
        if opposing.any():
            w_len = np.sqrt(w_sq[opposing])
            lateral = -state.a_1 * np.exp(
                -weighted[opposing] * w_len / state.r_1
            )
            force = force + ((lateral / w_len)[:, None] * x_w[opposing]).sum(
                axis=0
            )
        return force

    def _agent_force(self, state, step, vel):
        reach = max(state.ie_f, state.ie_b, state.r_infl) + 2.0 * state.radius
        predicate = step.no_geometry_between if self.sight_check else None
        neighbors = step.other_agents_in_range(reach, predicate)
        if not neighbors:
            return np.zeros(2)
        x = np.array([n.relative_position for n in neighbors], dtype=float)
        v_other = np.array([n.state.velocity for n in neighbors], dtype=float)
        radii = state.radius + np.array([n.state.radius for n in neighbors])
        dist = np.linalg.norm(x, axis=1)
        gap = dist - radii
        touching = (gap < 0.0) & (dist > 0.0)
        force = np.zeros(2)
        if touching.any():
            force += self._contact_force(
                state,
                vel,
                x[touching],
                dist[touching],
                gap[touching],
                v_other[touching],
            )
        free = gap >= 0.0
        if not free.any():
            return force
        speed = np.hypot(*vel)
        heading = vel / speed if speed > 1e-6 else np.zeros(2)
        x_free = self._anticipate(state, vel, heading, x[free], v_other[free])
        return force + self._psychological_force(
            state, heading, x_free, v_other[free], radii[free]
        )

    # ------------------------------------------------------------ walls
    @staticmethod
    def _wall_force(state, vel, wall):
        n = -np.array(wall.normal)  # towards the wall
        gap = wall.distance - state.radius
        if gap > state.d_shy or not n.any():
            return np.zeros(2)
        if gap < 0.0:
            t = np.array([-n[1], n[0]])
            return state.kappa_0 * gap * n + state.kappa_1 * gap * (vel @ t) * t
        if gap <= state.d_shy / 2.0:
            return -state.a_w * n
        return -2.0 * state.a_w * (1.0 - gap / state.d_shy) * n

    @staticmethod
    def _distinct_walls(step, distance):
        """Walls in range, one per closest point (corners count once)."""
        distinct = {}
        for wall in step.walls_in_range(distance):
            key = tuple(round(c, 6) for c in wall.closest_point)
            distinct.setdefault(key, wall)
        return distinct.values()

    # ------------------------------------------------------------ step
    def _noise(self, state, dt):
        ratio = 0.1 / dt
        std = state.noise * (0.0056 * ratio**2 - 0.1147 * ratio + 1.1091)
        return self._rng.normal(0.0, std, 2)

    @staticmethod
    def _clamp(vec, bound):
        norm = np.hypot(*vec)
        return vec * (bound / norm) if norm > bound else vec

    def compute_next_state(self, state: NomadState, step):
        """Compute the new velocity of one agent, see the class docstring.

        Args:
            state: The agent's current state.
            step: What the agent perceives in this step.

        Returns:
            The new state and the movement ``v_new * dt``.
        """
        vel = np.array(state.velocity, dtype=float)
        desired = state.pref_speed * np.array(step.route_orientation)
        acc = (desired - vel) / state.tau
        acc = acc + self._agent_force(state, step, vel)
        for wall in self._distinct_walls(step, state.radius + state.d_shy):
            acc = acc + self._wall_force(state, vel, wall)
        acc = self._clamp(acc + self._noise(state, step.dt), self.max_accel)
        new_vel = self._clamp(vel + acc * step.dt, self.max_speed)
        movement = new_vel * step.dt
        if not step.no_geometry_between((movement[0], movement[1])):
            new_vel = np.zeros(2)
            movement = np.zeros(2)
        return (
            replace(state, velocity=(float(new_vel[0]), float(new_vel[1]))),
            (float(movement[0]), float(movement[1])),
        )
