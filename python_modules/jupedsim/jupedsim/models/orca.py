# SPDX-License-Identifier: LGPL-3.0-or-later
"""Optimal Reciprocal Collision Avoidance (ORCA), a community model.

Velocity-based collision avoidance of van den Berg, Guy, Lin and Manocha
(2011): half-plane constraints and a linear program instead of sampling. See
:class:`ORCAModel`.
"""

from dataclasses import dataclass, replace

import numpy as np
from jupedsim.custom_model import CustomOperationalModel

EPSILON = 1e-5


@dataclass(kw_only=True, frozen=True)
class ORCAState:
    """Per-agent state of :class:`ORCAModel`.

    Attributes:
        velocity: Current velocity in m/s. Default ``(0.0, 0.0)``.
        radius: Disk radius in m. Default 0.25.
        pref_speed: Preferred speed in m/s; the preferred velocity is
            ``pref_speed`` times the route orientation. Default 1.5.
        max_speed: Maximum speed in m/s. Default 1.5.
        time_horizon: Time horizon ``tau`` in s of the agent-agent
            constraints. Default 2.0.
        time_horizon_obst: Time horizon ``tau_obst`` in s of the wall
            constraints. Default 0.5.
        neighbor_dist: Range in m within which other agents are avoided.
            ``None`` (default) uses the paper's cut-off
            ``2 * max_speed * time_horizon``: agents farther away cannot
            collide within ``time_horizon``.
        max_neighbors: Number of nearest neighbours taken into account.
            ``None`` (default) takes every neighbour in range, as the paper
            does; the authors' RVO2 library uses a cap.
        stop_at_goal: Stop once the route orientation reverses, see the
            class docstring. Set it to ``False`` for routes with sharp turns,
            where the orientation also reverses at a corner. Default
            ``True``.
        last_orientation: Route orientation of the previous step. Internal.
        arrived: Whether the agent has stopped at its goal. Written by the
            model.
        used_3d_lp: Whether the constraints were infeasible in the last step
            and the least-penetration program was used. Written by the
            model, for diagnostics.
    """

    velocity: tuple[float, float] = (0.0, 0.0)
    radius: float = 0.25
    pref_speed: float = 1.5
    max_speed: float = 1.5
    time_horizon: float = 2.0
    time_horizon_obst: float = 0.5
    neighbor_dist: float | None = None
    max_neighbors: int | None = None
    stop_at_goal: bool = True
    last_orientation: tuple[float, float] = (0.0, 0.0)
    arrived: bool = False
    used_3d_lp: bool = False


def _det(a, b):
    """2-D cross product a x b; works on (2,) and (n, 2) arrays."""
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def _linear_program1(points, dirs, k, radius, opt, direction_opt):
    """Optimum on line k subject to lines [0, k) and the speed disc.

    Port of RVO2's linearProgram1 (the 1-D step of the randomized
    incremental LP of de Berg et al., which the paper cites as [3]), with
    the loop over previous lines vectorized. Returns (ok, result).
    """
    p, d = points[k], dirs[k]
    dot = p @ d
    disc = dot * dot + radius * radius - p @ p
    if disc < 0.0:
        return False, None  # the speed disc invalidates line k entirely
    sq = np.sqrt(disc)
    t_left, t_right = -dot - sq, -dot + sq

    if k > 0:
        denom = _det(d, dirs[:k])
        numer = _det(dirs[:k], p - points[:k])
        parallel = np.abs(denom) <= EPSILON
        if np.any(numer[parallel] < 0.0):
            return False, None  # parallel and on the wrong side
        t = numer[~parallel] / denom[~parallel]
        pos = denom[~parallel] >= 0.0
        if pos.any():
            t_right = min(t_right, t[pos].min())
        if (~pos).any():
            t_left = max(t_left, t[~pos].max())
        if t_left > t_right:
            return False, None

    if direction_opt:
        return True, p + (t_right if opt @ d > 0.0 else t_left) * d
    t = d @ (opt - p)
    t = min(max(t, t_left), t_right)
    return True, p + t * d


def _linear_program2(points, dirs, radius, opt, direction_opt):
    """Point closest to `opt` (or furthest along `opt` if direction_opt)
    inside the speed disc and left of every line. Port of RVO2's
    linearProgram2. Returns (index_of_first_failing_line, result);
    index == len(points) means success."""
    if direction_opt:
        result = opt * radius
    elif opt @ opt > radius * radius:
        result = opt / np.linalg.norm(opt) * radius
    else:
        result = opt.copy()

    n = len(points)
    i = 0
    while i < n:
        violated = _det(dirs[i:], points[i:] - result) > 0.0
        if not violated.any():
            break
        k = i + int(np.argmax(violated))
        ok, new = _linear_program1(points, dirs, k, radius, opt, direction_opt)
        if not ok:
            return k, result
        result = new
        i = k + 1
    return n, result


def _linear_program3(points, dirs, n_obst, begin, radius, result):
    """Section 5.3: minimise the maximum signed distance to the agent
    half-planes (the 3-D LP projected to 2-D), keeping obstacle half-planes
    hard. Port of RVO2's linearProgram3."""
    distance = 0.0
    for i in range(begin, len(points)):
        if _det(dirs[i], points[i] - result) <= distance:
            continue
        # Project agent lines j in [n_obst, i) onto line i.
        pj, dj = points[n_obst:i], dirs[n_obst:i]
        det_ij = _det(dirs[i], dj)
        parallel = np.abs(det_ij) <= EPSILON
        same_dir = parallel & ((dj @ dirs[i]) > 0.0)
        keep = ~same_dir
        proj_p = np.empty_like(pj)
        safe_det = np.where(parallel, 1.0, det_ij)
        proj_p[:] = (
            points[i] + (_det(dj, points[i] - pj) / safe_det)[:, None] * dirs[i]
        )
        proj_p[parallel] = 0.5 * (points[i] + pj[parallel])
        proj_d = dj - dirs[i]
        proj_d /= np.maximum(np.linalg.norm(proj_d, axis=1), 1e-12)[:, None]
        proj_points = np.concatenate([points[:n_obst], proj_p[keep]])
        proj_dirs = np.concatenate([dirs[:n_obst], proj_d[keep]])

        opt = np.array([-dirs[i][1], dirs[i][0]])
        fail, new = _linear_program2(proj_points, proj_dirs, radius, opt, True)
        if fail >= len(proj_points):
            result = new
        # else: can in principle only happen through floating-point error;
        # keep the previous result, exactly as RVO2 does.
        distance = _det(dirs[i], points[i] - result)
    return result


class ORCAModel(CustomOperationalModel):
    """Optimal Reciprocal Collision Avoidance.

    J. van den Berg, S. J. Guy, M. Lin, D. Manocha: "Reciprocal n-Body
    Collision Avoidance", in: Robotics Research (ISRR 2009), Springer Tracts
    in Advanced Robotics 70, pp. 3-19, 2011. DOI 10.1007/978-3-642-19457-3_1.

    Every step each agent ``i`` constrains its new velocity by one half-plane
    per neighbour and per wall, and picks the permitted velocity closest to
    its preferred velocity ``v_pref = pref_speed * e`` (``e`` the route
    orientation).

    Neighbour ``j`` (relative position ``p = p_j - p_i``, combined radius
    ``R = r_i + r_j``) defines the truncated velocity obstacle (Eq. 5)::

        VO_ij = { v | |t v - p| < R for some t in [0, tau] }

    Let ``u`` be the smallest change of the relative velocity ``v_i - v_j``
    that takes it to the boundary of ``VO_ij``, and ``n`` the outward normal
    there. Agent ``i`` takes half of that change (Eq. 6)::

        ORCA_ij = { v | (v - (v_i + u / 2)) . n >= 0 }

    A wall at distance ``d`` in direction ``c`` (unit vector to its closest
    point) gives the half-plane of Section 5.4, with optimisation velocity
    0::

        ORCA_iO = { v | v . c <= (d - r_i) / tau_obst }

    The new velocity solves the 2-D linear program of Eqs. 7-8::

        v_new = argmin |v - v_pref|  over v in all half-planes, |v| <= v_max

    If no velocity satisfies every half-plane (dense crowds), the velocity
    that minimises the largest violation of the agent half-planes is taken
    instead, keeping the wall half-planes hard (Eq. 10, Section 5.3). The
    agent moves by ``v_new * dt``.

    The half-plane construction and the linear programs follow the authors'
    reference implementation (RVO2 library), since the paper gives the
    construction but no code.

    Args:
        pref_noise: Magnitude in m/s of a random vector added to every
            preferred velocity each step, to break exact symmetries. Default
            0.0 (off).
        seed: Seed of the random generator used for ``pref_noise``. Default
            0.

    Attributes:
        n_3d_lp: Number of agent steps that needed the least-penetration
            program so far.

    The per-agent parameters are in :class:`ORCAState`.

    Beyond the paper:

    * Overlapping pairs. Eq. 5 is undefined once two disks overlap. As in
      RVO2, the pair then uses the half-plane that separates it within one
      step (time horizon ``dt``).
    * Stopping at a point goal (``stop_at_goal``). An agent steered to a
      location keeps being pointed at it after it arrives, so a pure
      ``v_pref = pref_speed * e`` agent overshoots and turns back forever at
      full speed, and its neighbours reciprocate against that velocity. The
      step does not give the distance to the goal, so the overshoot is
      detected instead (the route orientation reverses between two steps)
      and ``v_pref`` is 0 from then on.
    * Symmetry breaking (``pref_noise``). In an exactly symmetric scene all
      agents compute mirror images of each other's linear program and stop
      in front of each other. The RVO2 example code adds a random vector of
      at most 1e-4 m/s to every preferred velocity for this; the paper does
      not mention it.

    Known limitations, from a validation against the paper's scenarios
    (https://github.com/ThoChat/A_bunch_of_models/tree/main/ORCA):

    * Collision-free wherever the 2-D program is feasible, and walls are
      never crossed. The two-robot swap and a 1000-agent office evacuation
      are reproduced.
    * Exactly symmetric starts (five agents on a circle) often deadlock when
      the agents start at rest, even with ``pref_noise``; they resolve when
      the agents start walking.
    * In dense crowds (1000 agents crossing a circle) the program is
      infeasible for many agents, and overlaps of up to a few centimetres
      appear; they shrink with ``dt``.
    * The callback runs in Python, once per agent and step, on one core:
      tens of times slower than the paper's timings.

    Example:
        .. code:: python

            import jupedsim as jps
            import shapely
            from jupedsim.models.orca import ORCAModel, ORCAState

            builder = jps.GeometryBuilder()
            room = builder.add_region(
                polygon=shapely.box(0, 0, 10, 10), height=0.0
            )
            sim = jps.Simulation(
                model=ORCAModel(), geometry=builder.build(), dt=0.05
            )
            for start, goal in [((1, 5), (9, 5)), ((9, 5.1), (1, 5.1))]:
                sim.add_agent(
                    room.at(*start),
                    steer_to=room.at(*goal),
                    state=ORCAState(),
                )
            sim.iterate(200)
    """

    def __init__(self, pref_noise: float = 0.0, seed: int = 0):
        self.pref_noise = pref_noise
        self._rng = np.random.default_rng(seed)
        self.n_3d_lp = 0

    @staticmethod
    def agent_lines(state, v, rel_pos, vel_other, rad_other, dt):
        """ORCA half-planes (point, direction) for each neighbour, vectorized.

        A half-plane is the set left of `direction` through `point`.

        Args:
            state: State of the agent the half-planes are built for.
            v: Its current velocity, shape (2,).
            rel_pos: Neighbour positions relative to it, shape (n, 2).
            vel_other: Neighbour velocities, shape (n, 2).
            rad_other: Neighbour radii, shape (n,).
            dt: Step length in s, used for overlapping pairs.

        Returns:
            ``(points, directions)``, each of shape (n, 2).
        """
        rel_vel = v[None, :] - vel_other
        dist_sq = np.einsum("ij,ij->i", rel_pos, rel_pos)
        comb_r = state.radius + rad_other
        comb_r_sq = comb_r * comb_r
        inv_tau = 1.0 / state.time_horizon

        n = len(rel_pos)
        dirs = np.empty((n, 2))
        u = np.empty((n, 2))

        # w: from the centre of the cut-off circle to the relative velocity.
        w = rel_vel - inv_tau * rel_pos
        w_len_sq = np.einsum("ij,ij->i", w, w)
        dot1 = np.einsum("ij,ij->i", w, rel_pos)

        colliding = dist_sq <= comb_r_sq
        cutoff = (
            ~colliding & (dot1 < 0.0) & (dot1 * dot1 > comb_r_sq * w_len_sq)
        )
        legs = ~colliding & ~cutoff

        if cutoff.any():
            w_len = np.sqrt(w_len_sq[cutoff])
            unit_w = w[cutoff] / w_len[:, None]
            dirs[cutoff] = np.stack([unit_w[:, 1], -unit_w[:, 0]], axis=1)
            u[cutoff] = (comb_r[cutoff] * inv_tau - w_len)[:, None] * unit_w

        if legs.any():
            rp = rel_pos[legs]
            r = comb_r[legs]
            dsq = dist_sq[legs]
            leg = np.sqrt(dsq - r * r)
            left = _det(rp, w[legs]) > 0.0
            d_left = (
                np.stack(
                    [
                        rp[:, 0] * leg - rp[:, 1] * r,
                        rp[:, 0] * r + rp[:, 1] * leg,
                    ],
                    axis=1,
                )
                / dsq[:, None]
            )
            d_right = (
                -np.stack(
                    [
                        rp[:, 0] * leg + rp[:, 1] * r,
                        -rp[:, 0] * r + rp[:, 1] * leg,
                    ],
                    axis=1,
                )
                / dsq[:, None]
            )
            d = np.where(left[:, None], d_left, d_right)
            rv = rel_vel[legs]
            dirs[legs] = d
            u[legs] = np.einsum("ij,ij->i", rv, d)[:, None] * d - rv

        if colliding.any():
            # Beyond the paper: see the class docstring.
            inv_dt = 1.0 / dt
            wc = rel_vel[colliding] - inv_dt * rel_pos[colliding]
            wc_len = np.maximum(np.linalg.norm(wc, axis=1), 1e-12)
            unit_w = wc / wc_len[:, None]
            dirs[colliding] = np.stack([unit_w[:, 1], -unit_w[:, 0]], axis=1)
            u[colliding] = (comb_r[colliding] * inv_dt - wc_len)[
                :, None
            ] * unit_w

        points = v[None, :] + 0.5 * u
        return points, dirs

    @staticmethod
    def obstacle_lines(state, closest, dist):
        """Section 5.4 half-planes: v . c_hat <= (d - r) / tau_obst.

        Args:
            state: State of the agent the half-planes are built for.
            closest: Closest wall points relative to it, shape (n, 2).
            dist: Their distances, shape (n,).

        Returns:
            ``(points, directions)``, each of shape (n, 2).
        """
        c_hat = closest / np.maximum(dist, 1e-12)[:, None]
        points = (
            c_hat * ((dist - state.radius) / state.time_horizon_obst)[:, None]
        )
        dirs = np.stack([-c_hat[:, 1], c_hat[:, 0]], axis=1)
        return points, dirs

    def compute_next_state(self, state: ORCAState, step):
        """Choose the new velocity of one agent, see the class docstring.

        Args:
            state: The agent's current state.
            step: What the agent perceives in this step.

        Returns:
            The new state and the movement ``v_new * dt``.
        """
        dt = step.dt
        v = np.array(state.velocity, dtype=float)

        orientation = np.array(step.route_orientation, dtype=float)
        arrived = state.stop_at_goal and (
            state.arrived
            or float(orientation @ np.array(state.last_orientation)) < 0.0
        )
        v_pref = np.zeros(2) if arrived else state.pref_speed * orientation
        if self.pref_noise > 0.0 and not arrived:
            # RVO2 example code: uniform angle, uniform magnitude in [0, noise).
            a = self._rng.uniform(0.0, 2.0 * np.pi)
            v_pref = v_pref + self._rng.uniform(
                0.0, self.pref_noise
            ) * np.array([np.cos(a), np.sin(a)])

        # --- obstacle half-planes (hard constraints, listed first) ---
        obst_range = state.max_speed * state.time_horizon_obst + state.radius
        walls = step.walls_in_range(obst_range)
        if walls:
            closest = np.array([w.closest_point for w in walls], dtype=float)
            dist = np.array([w.distance for w in walls], dtype=float)
            ok = dist > 1e-9
            o_points, o_dirs = self.obstacle_lines(state, closest[ok], dist[ok])
        else:
            o_points = o_dirs = np.empty((0, 2))

        # --- agent half-planes ---
        nd = state.neighbor_dist
        if nd is None:
            nd = 2.0 * state.max_speed * state.time_horizon
        neighbors = step.other_agents_in_range(nd)
        if neighbors:
            rel_pos = np.array(
                [n.relative_position for n in neighbors], dtype=float
            )
            states = [n.state for n in neighbors]
            vel_other = np.array([s.velocity for s in states], dtype=float)
            rad_other = np.array([s.radius for s in states], dtype=float)
            d2 = np.einsum("ij,ij->i", rel_pos, rel_pos)
            order = np.argsort(d2, kind="stable")  # nearest first, like RVO2
            if state.max_neighbors is not None:
                order = order[: state.max_neighbors]
            a_points, a_dirs = self.agent_lines(
                state, v, rel_pos[order], vel_other[order], rad_other[order], dt
            )
        else:
            a_points = a_dirs = np.empty((0, 2))

        points = np.concatenate([o_points, a_points])
        dirs = np.concatenate([o_dirs, a_dirs])
        n_obst = len(o_points)

        fail, new_v = _linear_program2(
            points, dirs, state.max_speed, v_pref, False
        )
        used_3d = fail < len(points)
        if used_3d:
            new_v = _linear_program3(
                points, dirs, n_obst, fail, state.max_speed, new_v
            )
            self.n_3d_lp += 1

        new_velocity = (float(new_v[0]), float(new_v[1]))
        movement = (new_velocity[0] * dt, new_velocity[1] * dt)
        new_state = replace(
            state,
            velocity=new_velocity,
            last_orientation=(float(orientation[0]), float(orientation[1])),
            arrived=arrived,
            used_3d_lp=used_3d,
        )
        return new_state, movement
