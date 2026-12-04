# SPDX-License-Identifier: LGPL-3.0-or-later
"""PLEdestrians, a least-effort community model.

Velocity selection of Guy et al. (2010): among the collision-free velocities,
each agent takes the one that minimises its estimated biomechanical energy to
reach its goal. See :class:`PLEdestriansModel`.

Needs scipy, which JuPedSim itself does not depend on.
"""

from dataclasses import dataclass, replace

import numpy as np
from jupedsim.custom_model import CustomOperationalModel

try:
    from scipy.optimize import linprog
except ImportError as error:
    raise ImportError(
        "jupedsim.models.pledestrians needs scipy: pip install scipy"
    ) from error

EPS = 1e-9
ES = 2.23
"""Standing cost e_s in J/(kg s) (footnote to Eq. 1 of the paper)."""
EW = 1.26
"""Speed-dependent cost e_w in J s/(kg m^2) (footnote to Eq. 1)."""


@dataclass(kw_only=True, frozen=True)
class PLEState:
    """Per-agent state of :class:`PLEdestriansModel`.

    Attributes:
        velocity: Current velocity in m/s. Default ``(0.0, 0.0)``.
        position: The agent's position in m. Required: set it to the
            location the agent is added at. The step gives only the
            direction to the target, but the effort estimate needs the
            distance too, so the model integrates the position itself
            (``position += movement``, which JuPedSim applies unchanged).
        goal: The agent's goal in m. Required. Steer the agent to the same
            location (``steer_to=``).
        radius: Disk radius in m. Default 0.3 ("a hard disk with radius of
            at least 0.3m", Sec. 6).
        es: Standing cost ``e_s`` in J/(kg s). Default 2.23.
        ew: Speed-dependent cost ``e_w`` in J s/(kg m^2). Default 1.26. The
            energy-optimal speed is ``sqrt(es / ew)``, 1.33 m/s by default.
        tau: Look-ahead ``tau`` in s of the greedy effort estimate (Eq. 4):
            the new velocity is assumed to be held for ``tau``. The paper
            gives no value. Default 0.5.
        time_horizon: Time horizon in s of the agent-agent constraints.
            Default 2.0.
        time_horizon_obst: Time horizon in s of the wall constraints.
            Default 0.5.
        max_speed: Maximum speed in m/s. Default 2.0.
        neighbor_dist: Range in m within which other agents are avoided.
            Default 5.0.
        max_neighbors: Number of nearest neighbours taken into account
            ("we may only consider the closest neighboring agents", Sec.
            4.4). Default 10.
        pv_empty: Whether no velocity was collision-free in the last step.
            Written by the model, for diagnostics.
    """

    velocity: tuple[float, float] = (0.0, 0.0)
    position: tuple[float, float]
    goal: tuple[float, float]
    radius: float = 0.3
    es: float = ES
    ew: float = EW
    tau: float = 0.5
    time_horizon: float = 2.0
    time_horizon_obst: float = 0.5
    max_speed: float = 2.0
    neighbor_dist: float = 5.0
    max_neighbors: int = 10
    pv_empty: bool = False


def _det(a, b):
    """2-D cross product a x b on (..., 2) arrays."""
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def energy_rate(v, es=ES, ew=EW):
    """Metabolic power per unit mass of walking at velocity v (Eq. 1).

    Args:
        v: Velocity in m/s, shape (..., 2).
        es: Standing cost in J/(kg s).
        ew: Speed-dependent cost in J s/(kg m^2).

    Returns:
        ``es + ew |v|^2`` in W/kg.
    """
    return es + ew * np.einsum("...i,...i->...", v, v)


def min_energy(length, es=ES, ew=EW):
    """Least energy per unit mass to walk a distance (Corollary 1).

    Args:
        length: Distance in m.
        es: Standing cost in J/(kg s).
        ew: Speed-dependent cost in J s/(kg m^2).

    Returns:
        ``2 length sqrt(es ew)`` in J/kg.
    """
    return 2.0 * length * np.sqrt(es * ew)


class PLEdestriansModel(CustomOperationalModel):
    """PLEdestrians: least-effort velocity selection.

    S. J. Guy, J. Chhugani, S. Curtis, P. Dubey, M. Lin, D. Manocha:
    "PLEdestrians: A Least-Effort Approach to Crowd Simulation", Eurographics
    / ACM SIGGRAPH Symposium on Computer Animation (SCA), pp. 119-128, 2010.
    DOI 10.2312/SCA/SCA10/119-128.

    Walking at velocity ``v`` costs the metabolic power per unit mass
    (Eq. 1)::

        P / m = e_s + e_w |v|^2

    which is least per metre at the speed ``sqrt(e_s / e_w)`` (Lemma 1), and
    walking a distance ``L`` costs at least ``2 L sqrt(e_s e_w)``
    (Corollary 1). Every step, agent ``A`` at position ``p_A`` with goal
    ``G_A`` picks, among its permissible velocities ``PV_A``, the one that
    minimises the greedy effort estimate (Eq. 4, per unit mass)::

        f(v) = tau (e_s + e_w |v|^2) + 2 sqrt(e_s e_w) |G_A - p_A - tau v|

    i.e. the energy of holding ``v`` for ``tau`` seconds plus the least
    energy of then walking straight to the goal. ``PV_A`` (Sec. 4.1) is the
    ORCA set of van den Berg et al. (2011): one half-plane per neighbour, in
    which the neighbour takes the other half of the avoidance, one per wall,
    and the disc ``|v| <= max_speed``. The agent moves by ``v_new * dt``.

    ``f`` and ``PV_A`` are convex, so the minimum is the unconstrained
    optimum (speed ``sqrt(e_s / e_w)`` towards the goal, or ``(G_A - p_A) /
    tau`` once the goal is nearer than that), or it lies on the boundary of
    ``PV_A``. The boundary is searched as in the paper's Steps 1-3 (Sec.
    4.3): every constraint line is clipped to the other constraints and the
    disc, and ``f`` is minimised on each piece. The paper solves the 1-D
    problem with a quartic (Eqs. 7, 8); here its unique root is found with a
    safeguarded Newton iteration, which gives the same minimiser.

    Around obstacles the goal direction is JuPedSim's route orientation and
    the distance is the straight-line distance to the goal. In an open space
    this is exactly ``G_A - p_A``.

    Args:
        pref_noise: Magnitude in m/s of a random shift of the unconstrained
            optimum each step, to break exact symmetries. Default 0.0 (off).
        seed: Seed of the random generator used for ``pref_noise``. Default
            0.

    Attributes:
        n_pv_empty: Number of agent steps with no collision-free velocity so
            far.

    The per-agent parameters are in :class:`PLEState`.

    Beyond the paper:

    * Empty ``PV_A``. The paper does not cover dense crowds where the
      half-planes have no common point. As ORCA does (Sec. 5.3 of van den
      Berg et al.), the velocity that minimises the largest violation of the
      agent half-planes is then taken, keeping walls hard, solved as a small
      linear program (this needs scipy).
    * Symmetry breaking (``pref_noise``). In an exactly symmetric crossing
      the optimum lies on the axis of symmetry and all agents brake into a
      ring that never resolves. As the authors' RVO2 code does, the goal
      vector is shifted by ``tau * xi`` with ``|xi| <= pref_noise``.
    * Overlapping pairs and walls. ORCA's construction is undefined there;
      the half-plane that separates them within one step is used instead.

    Known limitations, from a validation against the paper's scenarios
    (https://github.com/ThoChat/A_bunch_of_models/tree/main/PLEdestrians):

    * Small encounters are reproduced: two agents swapping places spend
      within 1 % of the analytical minimum energy (33.1 J/kg against the
      paper's 33.3 J/kg), and the 10-agent circle matches the paper's energy
      and time.
    * Identical agents in an exactly symmetric circle deadlock; they resolve
      with desired speeds that differ by about 10 % or with ``pref_noise``.
    * The crowd-scale effects of the paper do not appear with the model as
      specified: faster lanes at the edges of a long corridor, the free-flow
      speed-density relation and the wake behind a narrow passage. The
      congestion avoidance (cluster constraints, Sec. 4.4) and the dynamic
      roadmap are not published in enough detail and not implemented.
    * The callback runs in Python: about 1.3 ms per agent and step.

    Example:
        .. code:: python

            import jupedsim as jps
            import shapely
            from jupedsim.models.pledestrians import (
                PLEdestriansModel,
                PLEState,
            )

            builder = jps.GeometryBuilder()
            room = builder.add_region(
                polygon=shapely.box(-8, -3, 8, 3), height=0.0
            )
            sim = jps.Simulation(
                model=PLEdestriansModel(), geometry=builder.build(), dt=0.05
            )
            for start, goal in [((-5, 0.2), (5, 0.2)), ((5, -0.2), (-5, -0.2))]:
                sim.add_agent(
                    room.at(*start),
                    steer_to=room.at(*goal),
                    state=PLEState(position=start, goal=goal),
                )
            sim.iterate(200)
    """

    def __init__(self, pref_noise: float = 0.0, seed: int = 0):
        self.pref_noise = pref_noise
        self._rng = np.random.default_rng(seed)
        self.n_pv_empty = 0

    # --------------------------------------------------------- PV_A (ORCA)
    @staticmethod
    def agent_halfplanes(state, v, rel_pos, vel_other, rad_other, dt):
        """ORCA_A|B half-planes, as (point, direction): allowed = left of
        direction, i.e. det(direction, point - v) <= 0."""
        rel_vel = v[None, :] - vel_other
        dist_sq = np.einsum("ij,ij->i", rel_pos, rel_pos)
        comb_r = state.radius + rad_other
        inv_tau = 1.0 / state.time_horizon
        n = len(rel_pos)
        dirs = np.empty((n, 2))
        u = np.empty((n, 2))

        # Vector from the cut-off circle's centre (rel_pos / tau) to rel_vel.
        w = rel_vel - inv_tau * rel_pos
        w_sq = np.einsum("ij,ij->i", w, w)
        dot1 = np.einsum("ij,ij->i", w, rel_pos)
        colliding = dist_sq <= comb_r**2
        on_cutoff = ~colliding & (dot1 < 0.0) & (dot1**2 > comb_r**2 * w_sq)
        on_legs = ~colliding & ~on_cutoff

        if on_cutoff.any():
            w_len = np.sqrt(w_sq[on_cutoff])
            unit_w = w[on_cutoff] / w_len[:, None]
            dirs[on_cutoff] = np.stack([unit_w[:, 1], -unit_w[:, 0]], axis=1)
            u[on_cutoff] = (comb_r[on_cutoff] * inv_tau - w_len)[
                :, None
            ] * unit_w

        if on_legs.any():
            p, r, d2 = rel_pos[on_legs], comb_r[on_legs], dist_sq[on_legs]
            leg = np.sqrt(d2 - r * r)
            left = _det(p, w[on_legs]) > 0.0
            d_left = np.stack(
                [p[:, 0] * leg - p[:, 1] * r, p[:, 0] * r + p[:, 1] * leg], 1
            )
            d_right = -np.stack(
                [p[:, 0] * leg + p[:, 1] * r, -p[:, 0] * r + p[:, 1] * leg], 1
            )
            d = np.where(left[:, None], d_left, d_right) / d2[:, None]
            rv = rel_vel[on_legs]
            dirs[on_legs] = d
            u[on_legs] = np.einsum("ij,ij->i", rv, d)[:, None] * d - rv

        if colliding.any():
            # Beyond the paper (see class docstring): separate within dt.
            wc = rel_vel[colliding] - rel_pos[colliding] / dt
            wc_len = np.maximum(np.linalg.norm(wc, axis=1), 1e-12)
            unit_w = wc / wc_len[:, None]
            dirs[colliding] = np.stack([unit_w[:, 1], -unit_w[:, 0]], axis=1)
            u[colliding] = (comb_r[colliding] / dt - wc_len)[:, None] * unit_w

        return v[None, :] + 0.5 * u, dirs

    @staticmethod
    def wall_halfplanes(state, closest, dist, dt):
        """Walls: v . c_hat <= (d - r) / tau_obst, c_hat = unit vector to the
        segment's closest point. This is the tangent of the truncated VO of
        the segment at its point closest to the origin (vdBGLM09 Sec. 5.4
        with optimisation velocity 0); exact for a straight wall. When
        already touching (d <= r), push out within one step instead."""
        c_hat = closest / np.maximum(dist, 1e-12)[:, None]
        horizon = np.where(dist > state.radius, state.time_horizon_obst, dt)
        points = c_hat * ((dist - state.radius) / horizon)[:, None]
        dirs = np.stack([-c_hat[:, 1], c_hat[:, 0]], axis=1)
        return points, dirs

    # ------------------------------------------------------------ Eq. 4
    @staticmethod
    def effort(v, a, state):
        """Eq. 4 per unit mass, for v of shape (..., 2)."""
        tau = state.tau
        rest = np.linalg.norm(a - tau * v, axis=-1)
        return (
            tau * energy_rate(v, state.es, state.ew)
            + 2.0 * np.sqrt(state.es * state.ew) * rest
        )

    @staticmethod
    def unconstrained_optimum(a, state):
        """Minimiser of Eq. 4 without constraints: v_des = sqrt(es/ew) toward
        the goal (paper's case 1), or a / tau once the goal is closer than
        tau * v_des (then f's kink at tau v = a is the minimum)."""
        v_des = np.sqrt(state.es / state.ew)
        dist = np.linalg.norm(a)
        if dist < 1e-12:
            return np.zeros(2)
        if dist >= state.tau * v_des:
            return v_des * a / dist
        return a / state.tau

    @staticmethod
    def boundary_candidates(points, dirs, radius, a, state):
        """Steps 1-2 of Sec. 4.3: minimiser of Eq. 4 on every boundary
        segment of PV_A. Returns an (m, 2) array (m may be 0)."""
        # Disc clip: |p + t d| <= R.
        pd = np.einsum("ij,ij->i", points, dirs)
        disc = pd**2 + radius**2 - np.einsum("ij,ij->i", points, points)
        ok = disc >= 0.0
        sq = np.sqrt(np.clip(disc, 0.0, None))
        lo, hi = -pd - sq, -pd + sq

        # Clip line i by every other line j: det(d_j, p_j - p_i - t d_i) <= 0
        # <=> t * den >= num.
        num = _det(dirs[None, :, :], points[None, :, :] - points[:, None, :])
        den = _det(dirs[None, :, :], dirs[:, None, :])
        np.fill_diagonal(num, -1.0)
        np.fill_diagonal(den, 0.0)
        par = np.abs(den) <= EPS
        ok &= ~np.any(par & (num > EPS), axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            t = num / den
        lo = np.maximum(lo, np.max(np.where(den > EPS, t, -np.inf), axis=1))
        hi = np.minimum(hi, np.min(np.where(den < -EPS, t, np.inf), axis=1))
        ok &= lo <= hi + 1e-12
        if not ok.any():
            return np.empty((0, 2))
        p, d, lo, hi = points[ok], dirs[ok], lo[ok], hi[ok]

        # Along v = p + t d (|d| = 1), with q = a - tau p, c = det(d, q) and
        # u = tau t - q.d, Eq. 4's stationarity condition divided by tau is
        #   phi(u) = 2 ew (p.d + (u + q.d) / tau) + k u / sqrt(u^2 + c^2) = 0,
        # which is the paper's quartic (Eq. 7) before squaring. phi is
        # strictly increasing, so its root is unique and lies where the
        # bounded term k u / sqrt(.) in [-k, k] allows. g is convex along the
        # line, so the minimiser on the segment is that root clipped to it.
        tau, ew = state.tau, state.ew
        k = 2.0 * np.sqrt(state.es * ew)
        q = a[None, :] - tau * p
        pd, qd, c2 = (
            np.einsum("ij,ij->i", p, d),
            np.einsum("ij,ij->i", q, d),
            _det(d, q) ** 2,
        )
        alpha, beta = 2.0 * ew / tau, 2.0 * ew * (pd + qd / tau)
        u_lo, u_hi = (-beta - k) / alpha, (-beta + k) / alpha
        u = 0.5 * (u_lo + u_hi)
        for _ in range(60):  # safeguarded Newton; typically 5-10 iterations
            root = np.sqrt(u * u + c2 + 1e-30)
            phi = alpha * u + beta + k * u / root
            u_lo = np.where(phi < 0.0, u, u_lo)
            u_hi = np.where(phi > 0.0, u, u_hi)
            newton = u - phi / (alpha + k * c2 / root**3)
            inside = (newton > u_lo) & (newton < u_hi)
            u_new = np.where(inside, newton, 0.5 * (u_lo + u_hi))
            if np.max(np.abs(u_new - u)) < 1e-12:
                u = u_new
                break
            u = u_new
        t_best = np.clip((u + qd) / tau, lo, hi)
        return p + t_best[:, None] * d

    @staticmethod
    def least_penetration(points, dirs, n_hard, radius):
        """Beyond the paper (see class docstring): ORCA Sec. 5.3. Minimise the
        largest violation s of the agent half-planes, walls hard, inside a
        64-gon inscribed in the speed disc. Variables (vx, vy, s)."""
        # det(d, p - v) = det(d, p) - (d_x v_y - d_y v_x) <= s
        #   <=>  d_y v_x - d_x v_y - s <= -det(d, p)
        rhs = -_det(dirs, points)
        rows = np.column_stack([dirs[:, 1], -dirs[:, 0], -np.ones(len(points))])
        rows[:n_hard, 2] = 0.0  # walls: no slack
        ang = np.linspace(0, 2 * np.pi, 64, endpoint=False)
        disc = np.column_stack([np.cos(ang), np.sin(ang), np.zeros(64)])
        a_ub = np.vstack([rows, disc])
        b_ub = np.concatenate([rhs, np.full(64, radius)])
        res = linprog(
            [0.0, 0.0, 1.0],
            A_ub=a_ub,
            b_ub=b_ub,
            bounds=[(None, None), (None, None), (0.0, None)],
            method="highs",
        )
        if res.status != 0:
            # Walls alone infeasible (deep in a corner after a fallback
            # step): relax them too.
            a_ub[:n_hard, 2] = -1.0
            res = linprog(
                [0.0, 0.0, 1.0],
                A_ub=a_ub,
                b_ub=b_ub,
                bounds=[(None, None), (None, None), (0.0, None)],
                method="highs",
            )
        return res.x[:2] if res.status == 0 else np.zeros(2)

    # --------------------------------------------------------------- step
    def compute_next_state(self, state: PLEState, step):
        """Choose the new velocity of one agent, see the class docstring.

        Args:
            state: The agent's current state.
            step: What the agent perceives in this step.

        Returns:
            The new state and the movement ``v_new * dt``.
        """
        dt = step.dt
        v = np.array(state.velocity, dtype=float)
        a = np.array(state.goal) - np.array(state.position)
        # Around obstacles the goal is not in line of sight. The paper then
        # aims at "the next intermediary node along the guiding path"
        # (Sec. 4.1); the step exposes only JuPedSim's route orientation,
        # not a distance. So: direction from JuPedSim's router, length =
        # straight-line distance to the goal. In an open scene both
        # directions coincide and this is exactly G_A - p_A.
        route_dir = np.array(step.route_orientation, dtype=float)
        if route_dir @ route_dir > 0.5:
            a = np.linalg.norm(a) * route_dir
        if self.pref_noise > 0.0 and np.linalg.norm(a) > 1e-6:
            # Beyond the paper: symmetry breaking (see class docstring).
            ang = self._rng.uniform(0.0, 2.0 * np.pi)
            mag = self._rng.uniform(0.0, self.pref_noise)
            a = a + state.tau * mag * np.array([np.cos(ang), np.sin(ang)])

        # Walls first (hard in the fallback), then agents.
        wall_range = state.radius + state.max_speed * state.time_horizon_obst
        walls = step.walls_in_range(wall_range)
        if walls:
            closest = np.array([w.closest_point for w in walls], dtype=float)
            dist = np.array([w.distance for w in walls], dtype=float)
            w_pts, w_dirs = self.wall_halfplanes(state, closest, dist, dt)
        else:
            w_pts = w_dirs = np.empty((0, 2))

        neighbors = step.other_agents_in_range(state.neighbor_dist)
        if neighbors:
            rel_pos = np.array(
                [n.relative_position for n in neighbors], dtype=float
            )
            order = np.argsort(
                np.einsum("ij,ij->i", rel_pos, rel_pos), kind="stable"
            )
            order = order[: state.max_neighbors]
            nstates = [neighbors[i].state for i in order]
            a_pts, a_dirs = self.agent_halfplanes(
                state,
                v,
                rel_pos[order],
                np.array([s.velocity for s in nstates], dtype=float),
                np.array([s.radius for s in nstates], dtype=float),
                dt,
            )
        else:
            a_pts = a_dirs = np.empty((0, 2))

        points = np.concatenate([w_pts, a_pts])
        dirs = np.concatenate([w_dirs, a_dirs])
        r_max = state.max_speed

        def permissible(cand):
            if len(points) == 0:
                return np.linalg.norm(cand, axis=-1) <= r_max + 1e-9
            viol = _det(dirs[None, :, :], points[None, :, :] - cand[:, None, :])
            return np.all(viol <= 1e-9, axis=1) & (
                np.linalg.norm(cand, axis=1) <= r_max + 1e-9
            )

        v_opt = self.unconstrained_optimum(a, state)
        pv_empty = False
        if permissible(v_opt[None, :])[0]:
            new_v = v_opt
        else:
            cands = [self.boundary_candidates(points, dirs, r_max, a, state)]
            dist_a = np.linalg.norm(a)
            if dist_a > 1e-12:
                arc = r_max * a / dist_a
                if permissible(arc[None, :])[0]:
                    cands.append(arc[None, :])
            cands = np.concatenate(cands)
            if len(cands):
                new_v = cands[np.argmin(self.effort(cands, a, state))]
            else:
                pv_empty = True
                self.n_pv_empty += 1
                new_v = self.least_penetration(points, dirs, len(w_pts), r_max)

        new_velocity = (float(new_v[0]), float(new_v[1]))
        movement = (new_velocity[0] * dt, new_velocity[1] * dt)
        new_state = replace(
            state,
            velocity=new_velocity,
            position=(
                state.position[0] + movement[0],
                state.position[1] + movement[1],
            ),
            pv_empty=pv_empty,
        )
        return new_state, movement
