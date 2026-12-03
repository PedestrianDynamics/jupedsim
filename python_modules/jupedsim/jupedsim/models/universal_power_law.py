# SPDX-License-Identifier: LGPL-3.0-or-later
"""Universal power law of pedestrian interactions, a community model.

Anticipatory force model of Karamouzas, Skinner and Guy (2014): the
interaction energy depends on the time to collision, not on the distance. See
:class:`UniversalPowerLawModel`.
"""

from dataclasses import dataclass, replace

import numpy as np
from jupedsim.custom_model import CustomOperationalModel


@dataclass(kw_only=True, frozen=True)
class PowerLawState:
    """Per-agent state of :class:`UniversalPowerLawModel`.

    The anticipatory parameters are those of the Supplemental Material and of
    the authors' reference code. Forces are per unit mass (accelerations).

    Attributes:
        velocity: Current velocity in m/s. Required.
        radius: Disk radius in m. Default 0.25.
        pref_speed: Preferred speed in m/s. Default 1.3.
        interaction: ``"ttc"`` for the paper's anticipatory force (Eq. S2),
            ``"distance"`` for the distance-based force of Helbing, Farkas
            and Vicsek (2000), the control case of Fig. 4 (inset), Fig. S5B
            and Fig. S6A. Default ``"ttc"``.
        self_propelled: ``False``: the preferred velocity points along the
            route orientation. ``True``: along the agent's own velocity, the
            goal-less walkers of Fig. 3(e). Default ``False``.
        k: Interaction strength ``k`` of ``E(tau) = k / tau^2
            exp(-tau / tau0)``, per unit mass, in m^2. Default 1.5.
        tau0: Interaction time horizon ``tau0`` in s. Default 3.0.
        exponent: Exponent ``m`` of the time to collision (2 in the paper),
            dimensionless. Default 2.0.
        xi: Relaxation time ``xi`` of the driving force in s. Default 0.54.
        neighbor_dist: Range in m of the anticipatory interactions with
            agents and walls. Default 10.0.
        max_accel: Bound of the total acceleration in m/s^2 (anticipatory
            force only). Default 20.0.
        sfm_a: Repulsion strength ``A`` of the distance-based force in
            m/s^2 (2000 N for 80 kg). Default 25.0.
        sfm_b: Repulsion range ``B`` of the distance-based force in m.
            Default 0.08.
        sfm_k: Body force constant ``k`` of the distance-based force in
            1/s^2 (1.2e5 kg/s^2 for 80 kg). Default 1500.0.
        sfm_kappa: Sliding friction constant ``kappa`` of the distance-based
            force in 1/(m s) (2.4e5 kg/(m s) for 80 kg). Default 3000.0.
        sfm_range: Range in m of the distance-based interactions. Default
            3.0.
    """

    velocity: tuple[float, float]
    radius: float = 0.25
    pref_speed: float = 1.3
    interaction: str = "ttc"
    self_propelled: bool = False
    k: float = 1.5
    tau0: float = 3.0
    exponent: float = 2.0
    xi: float = 0.54
    neighbor_dist: float = 10.0
    max_accel: float = 20.0
    sfm_a: float = 2000.0 / 80.0
    sfm_b: float = 0.08
    sfm_k: float = 1.2e5 / 80.0
    sfm_kappa: float = 2.4e5 / 80.0
    sfm_range: float = 3.0


class UniversalPowerLawModel(CustomOperationalModel):
    """Anticipatory power-law force model.

    I. Karamouzas, B. Skinner, S. J. Guy: "Universal Power Law Governing
    Pedestrian Interactions", Physical Review Letters 113, 238701, 2014.
    DOI 10.1103/PhysRevLett.113.238701.

    Two pedestrians interact through an energy that depends on their time to
    collision ``tau`` (Eq. 2)::

        E(tau) = k / tau^m exp(-tau / tau0),   m = 2

    and the force is its spatial gradient (Eq. 3). With ``x = x_i - x_j``,
    ``v = v_i - v_j``, ``R = r_i + r_j``, ``a = |v|^2``, ``b = -x.v``,
    ``c = |x|^2 - R^2`` and ``d = b^2 - a c``, the time to collision is
    ``tau = (b - sqrt(d)) / a``, and the force on ``i`` is (Supplemental
    Material, Eq. S2)::

        F_ij = - k exp(-tau / tau0) / (a tau^m) (m / tau + 1 / tau0)
               * ( v - (a x - (x.v) v) / sqrt(d) )

    It is zero if the two do not collide in the future (``d <= 0`` or
    ``tau <= 0``). Each pedestrian also gets the driving force
    ``(v_pref - v_i) / xi`` with ``v_pref = pref_speed * e`` (``e`` the
    route orientation), and walls repel with the same energy, using the time
    to collision with the wall segment. The agent moves with semi-implicit
    Euler: ``v += F dt``, ``x += v dt``.

    The details follow the authors' reference implementation
    (``Agent::computeForces``, http://motion.cs.umn.edu/PowerLaw/), to which
    the Supplemental Material refers for the complete model:

    * unit mass, and the total acceleration bounded by ``max_accel``;
    * an already overlapping pair uses ``R - |x|`` instead of ``R``, which
      keeps ``tau`` defined during contact;
    * the wall force uses the time to collision with the wall segment
      widened to a capsule of the agent's radius, and is left out while the
      agent moves away from the wall.

    With ``interaction="distance"`` the agents use the distance-based force
    of Helbing, Farkas and Vicsek (2000) instead (repulsion
    ``A exp((R - d) / B)``, body force and sliding friction on contact),
    the control case of the paper.

    The model has no parameters of its own; every parameter is per agent,
    see :class:`PowerLawState`.

    Beyond the paper and the reference code: JuPedSim stops the simulation
    when a step crosses a wall, and the reference model has no contact force
    (an agent already touching a wall gets no wall force). The part of a
    step that would bring the agent closer than ``WALL_MARGIN`` (0.05 m) to
    a wall is therefore removed. It only acts on agents already touching a
    wall.

    Known limitations, from a validation against the paper's scenarios
    (https://github.com/ThoChat/A_bunch_of_models/tree/main/Universal_Power_Law):

    * Anticipation is reproduced: in a head-on encounter the agents start
      to avoid about 5 m apart, agents walking side by side do not interact,
      and the simulated trajectories give back the ``tau^-2`` energy of the
      paper's analysis. Arching at a narrow exit, lanes in a hallway and the
      vortex of goal-less walkers appear.
    * In the bidirectional hallway the speed stays near 1.1 m/s up to 2.5
      agents/m^2, where Weidmann's fundamental diagram and the paper drop.
    * The callback runs in Python; the paper's 750 goal-less walkers in
      40 m x 40 m were too slow to simulate (a quarter of the area was).

    Example:
        .. code:: python

            import jupedsim as jps
            import shapely
            from jupedsim.models.universal_power_law import (
                PowerLawState,
                UniversalPowerLawModel,
            )

            builder = jps.GeometryBuilder()
            room = builder.add_region(
                polygon=shapely.box(-15, -10, 15, 10), height=0.0
            )
            sim = jps.Simulation(
                model=UniversalPowerLawModel(),
                geometry=builder.build(),
                dt=0.01,
            )
            for start, goal, vx in [
                ((-8.0, -0.1), (14.0, -0.1), 1.3),
                ((8.0, 0.1), (-14.0, 0.1), -1.3),
            ]:
                sim.add_agent(
                    room.at(*start),
                    steer_to=room.at(*goal),
                    state=PowerLawState(velocity=(vx, 0.0)),
                )
            sim.iterate(1000)
    """

    WALL_MARGIN = 0.05

    # ------------------------------------------------------------ agents
    @staticmethod
    def _ttc_agent_force(state, w, v_rel, radii):
        """Eq. S2, vectorized over neighbours.

        w: (n, 2) positions of neighbours relative to the agent (x_j - x_i),
        v_rel: (n, 2) relative velocities v_i - v_j, radii: (n,) r_i + r_j.
        Written with w = -x as in the reference code, so that b = w.v.
        """
        dist_sq = np.einsum("ij,ij->i", w, w)
        radius_sq = radii**2
        keep = dist_sq != radius_sq
        overlap = dist_sq < radius_sq
        # Reference code: overlapping pairs use their overlap depth as radius.
        radius_sq = np.where(
            overlap, (radii - np.sqrt(dist_sq)) ** 2, radius_sq
        )
        a = np.einsum("ij,ij->i", v_rel, v_rel)
        b = np.einsum("ij,ij->i", w, v_rel)
        c = dist_sq - radius_sq
        discr = b * b - a * c
        valid = keep & (discr > 0.0) & (np.abs(a) > 1e-5)
        if not valid.any():
            return np.zeros(2)
        w, v_rel, a, b, discr = (
            w[valid],
            v_rel[valid],
            a[valid],
            b[valid],
            discr[valid],
        )
        sq = np.sqrt(discr)
        tau = (b - sq) / a
        pos = tau > 0.0
        if not pos.any():
            return np.zeros(2)
        w, v_rel, a, b, sq, tau = (
            w[pos],
            v_rel[pos],
            a[pos],
            b[pos],
            sq[pos],
            tau[pos],
        )
        m = state.exponent
        mag = (
            state.k
            * np.exp(-tau / state.tau0)
            / (a * tau**m)
            * (m / tau + 1.0 / state.tau0)
        )
        direction = v_rel - (b[:, None] * v_rel - a[:, None] * w) / sq[:, None]
        return -(mag[:, None] * direction).sum(axis=0)

    @staticmethod
    def _distance_agent_force(state, w, v_rel, radii):
        """Helbing, Farkas & Vicsek (2000) pedestrian interaction, per unit mass.

        w: (n, 2) = x_j - x_i. Repulsion A exp((R - d)/B) plus body force
        k (R - d) and sliding friction kappa (R - d) dv_t on contact.
        """
        d = np.linalg.norm(w, axis=1)
        d = np.maximum(d, 1e-6)
        n = -w / d[:, None]  # from neighbour to agent
        overlap = np.clip(radii - d, 0.0, None)
        f_n = (
            state.sfm_a * np.exp((radii - d) / state.sfm_b)
            + state.sfm_k * overlap
        )
        t = np.stack([-n[:, 1], n[:, 0]], axis=1)
        dv_t = np.einsum("ij,ij->i", -v_rel, t)  # (v_j - v_i) . t
        f_t = state.sfm_kappa * overlap * dv_t
        return (f_n[:, None] * n + f_t[:, None] * t).sum(axis=0)

    # ------------------------------------------------------------ walls
    @staticmethod
    def _ttc_wall_force(state, vel, p1, p2):
        """Reference code's anticipatory wall force; agent sits at the origin."""
        seg = p2 - p1
        seg_len_sq = seg @ seg
        if seg_len_sq < 1e-12:
            closest = p1
        else:
            s = np.clip(-(p1 @ seg) / seg_len_sq, 0.0, 1.0)
            closest = p1 + s * seg
        d_w = closest @ closest
        r = state.radius
        if vel @ closest < 0 or d_w == r * r or d_w > state.neighbor_dist**2:
            return np.zeros(2)
        radius = np.sqrt(d_w) if d_w < r * r else r
        a = vel @ vel
        if a < 1e-5:
            return np.zeros(2)

        t_min = np.inf
        disc_hit = None
        # Time to collision with the two end caps (discs) of the capsule.
        for end in (p1, p2):
            b = end @ vel
            c = end @ end - radius * radius
            discr = b * b - a * c
            if discr > 0.0:
                sq = np.sqrt(discr)
                t = (b - sq) / a
                if 0.0 < t < t_min:
                    t_min, disc_hit = t, (end, b, sq)
        # Time to collision with the two long sides of the capsule.
        seg_hit = None
        if seg_len_sq >= 1e-12:
            normal = np.array([-seg[1], seg[0]]) / np.sqrt(seg_len_sq)
            for sign in (1.0, -1.0):
                o1 = p1 + sign * radius * normal
                det_vo = vel[0] * seg[1] - vel[1] * seg[0]
                if det_vo != 0.0:
                    rel = -o1  # agent position (origin) minus o1
                    t = (seg[0] * rel[1] - seg[1] * rel[0]) / det_vo
                    s = (vel[0] * rel[1] - vel[1] * rel[0]) / det_vo
                    if t > 0.0 and 0.0 <= s <= 1.0 and t < t_min:
                        t_min, seg_hit, disc_hit = t, det_vo, None
        if not np.isfinite(t_min):
            return np.zeros(2)
        m = state.exponent
        scale = (
            state.k
            * np.exp(-t_min / state.tau0)
            / t_min**m
            * (m / t_min + 1.0 / state.tau0)
        )
        if disc_hit is not None:
            end, b, sq = disc_hit
            return -scale * (vel - (b * vel - a * end) / sq) / a
        return scale / seg_hit * np.array([-seg[1], seg[0]])

    @staticmethod
    def _distance_wall_force(state, vel, wall):
        d = wall.distance
        n = np.array(wall.normal)
        overlap = max(state.radius - d, 0.0)
        f_n = (
            state.sfm_a * np.exp((state.radius - d) / state.sfm_b)
            + state.sfm_k * overlap
        )
        t = np.array([-n[1], n[0]])
        f_t = -state.sfm_kappa * overlap * (vel @ t)
        return f_n * n + f_t * t

    def _wall_guard(self, state, walls, movement):
        """JuPedSim-specific extension (see class docstring): never step
        into a wall. Only the wall-normal component of the step is cut, and
        only for walls closer than radius + step length."""
        for wall in walls:
            n = np.array(wall.normal)
            if not n.any():
                continue
            toward = -(movement @ n)
            if toward <= 0.0:
                continue
            allowed = max(wall.distance - self.WALL_MARGIN, 0.0)
            if toward > allowed:
                movement = movement + (toward - allowed) * n
        return movement

    # ------------------------------------------------------------ step
    def compute_next_state(self, state: PowerLawState, step):
        """Compute the new velocity of one agent, see the class docstring.

        Args:
            state: The agent's current state.
            step: What the agent perceives in this step.

        Returns:
            The new state and the movement ``v_new * dt``.
        """
        vel = np.array(state.velocity, dtype=float)
        if state.self_propelled:
            speed = np.hypot(*vel)
            heading = vel / speed if speed > 1e-9 else np.zeros(2)
            v_pref = state.pref_speed * heading
        else:
            v_pref = state.pref_speed * np.array(step.route_orientation)

        force = (v_pref - vel) / state.xi

        rng = (
            state.neighbor_dist
            if state.interaction == "ttc"
            else state.sfm_range
        )
        neighbors = step.other_agents_in_range(rng)
        if neighbors:
            w = np.array([n.relative_position for n in neighbors], dtype=float)
            v_other = np.array(
                [n.state.velocity for n in neighbors], dtype=float
            )
            radii = state.radius + np.array([n.state.radius for n in neighbors])
            v_rel = vel[None, :] - v_other
            if state.interaction == "ttc":
                force = force + self._ttc_agent_force(state, w, v_rel, radii)
            else:
                force = force + self._distance_agent_force(
                    state, w, v_rel, radii
                )

        walls = step.walls_in_range(rng)
        for wall in walls:
            if state.interaction == "ttc":
                p1, p2 = (np.array(p, dtype=float) for p in wall.segment)
                force = force + self._ttc_wall_force(state, vel, p1, p2)
            else:
                force = force + self._distance_wall_force(state, vel, wall)

        if state.interaction == "ttc":
            # Reference code clamps the total acceleration (unit mass).
            mag = np.hypot(*force)
            if mag > state.max_accel:
                force = force * (state.max_accel / mag)

        new_vel = vel + force * step.dt
        movement = new_vel * step.dt
        near = [
            wl
            for wl in walls
            if wl.distance < state.radius + np.hypot(*movement)
        ]
        if near:
            guarded = self._wall_guard(state, near, movement)
            if not np.array_equal(guarded, movement):
                movement = guarded
                new_vel = movement / step.dt
        return (
            replace(state, velocity=(float(new_vel[0]), float(new_vel[1]))),
            (float(movement[0]), float(movement[1])),
        )
