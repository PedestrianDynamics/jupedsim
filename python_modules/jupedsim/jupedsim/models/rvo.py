# SPDX-License-Identifier: LGPL-3.0-or-later
"""Reciprocal Velocity Obstacles (RVO), a community model.

Velocity-based collision avoidance of van den Berg, Lin and Manocha (2008),
with the paper's sampling-based velocity selection. See
:class:`ReciprocalVelocityObstacleModel`.
"""

from dataclasses import dataclass, replace

import numpy as np
from jupedsim.custom_model import CustomOperationalModel


@dataclass(kw_only=True, frozen=True)
class RVOState:
    """Per-agent state of :class:`ReciprocalVelocityObstacleModel`.

    Attributes:
        velocity: Current velocity in m/s. Required; use ``(0.0, 0.0)`` for
            an agent starting at rest.
        radius: Disk radius in m. Default 0.25.
        max_speed: Maximum speed in m/s, also the preferred speed: the
            preferred velocity is ``max_speed`` times the route orientation.
            Default 1.5.
        reciprocal: ``True`` for RVO (the agent takes half of the
            avoidance), ``False`` for plain Velocity Obstacles (it takes all
            of it). Default ``True``.
        is_reactive: ``False`` makes the agent a non-cooperating obstacle
            (the paper's car): it drives at its preferred velocity and
            ignores everyone, and others avoid it without reciprocity.
            Default ``True``.
        neighbor_dist: Range in m within which other agents are avoided.
            Default 6.0.
        wall_dist: Range in m within which walls are avoided. Default 3.0.
        n_speed_samples: Number of speeds of the polar candidate grid,
            evenly spaced in ``[0, max_speed]``. Default 6.
        n_angle_samples: Number of directions of the polar candidate grid.
            Default 24.
        collision_weight: Weight ``w`` in m of the time-to-collision penalty
            ``w / t_c``. Default 2.0.
    """

    velocity: tuple[float, float]
    radius: float = 0.25
    max_speed: float = 1.5
    reciprocal: bool = True
    is_reactive: bool = True
    neighbor_dist: float = 6.0
    wall_dist: float = 3.0
    n_speed_samples: int = 6
    n_angle_samples: int = 24
    collision_weight: float = 2.0


class ReciprocalVelocityObstacleModel(CustomOperationalModel):
    """Reciprocal Velocity Obstacles.

    J. van den Berg, M. Lin, D. Manocha: "Reciprocal Velocity Obstacles for
    Real-Time Multi-Agent Navigation", IEEE International Conference on
    Robotics and Automation (ICRA), 2008. DOI 10.1109/ROBOT.2008.4543489.

    Every step each agent picks the velocity closest to its preferred
    velocity that stays out of the velocity obstacles of its neighbours. For
    agent ``i`` and neighbour ``j`` (relative position ``p_ij = p_j - p_i``,
    combined radius ``R = r_i + r_j``) the velocity obstacle is the cone::

        VO_ij(v_j) = { v | |t (v - v_j) - p_ij| < R for some t > 0 }

    Plain velocity obstacles make both agents react to each other's previous
    reaction, which oscillates. The reciprocal velocity obstacle lets each
    agent take only half of the avoidance::

        RVO_ij(v_i, v_j) = { v | 2 v - v_i in VO_ij(v_j) }

    which is the same cone with its apex moved to ``(v_i + v_j) / 2``. Walls
    and non-reactive agents do not take part in the avoidance, so their cone
    keeps its apex at their own velocity (0 for a wall).

    The new velocity is chosen by sampling, as in the paper. With
    ``v_pref = max_speed * e`` (``e`` the route orientation) and ``t_c(v)``
    the time until ``v`` enters the first cone (infinite if never)::

        v_new = argmin |v - v_pref|               over safe candidates
        v_new = argmin |v - v_pref| + w / t_c(v)  if no candidate is safe

    The candidates are a polar grid of ``n_speed_samples x n_angle_samples``
    velocities up to ``max_speed``, plus ``v_pref``, the current velocity, 0,
    and three speeds along both edges of every active cone. Speeds above
    ``max_speed`` are scaled down to it. The agent moves by ``v_new * dt``.

    The model has no parameters of its own; every parameter is per agent,
    see :class:`RVOState`.

    Deviations from the paper:

    * Cone-edge candidates. A blind polar grid deadlocks in near-exact
      head-on encounters: close to contact a cone blocks almost every
      direction, standing still scores best, and two stopped agents keep
      computing the same cone. The velocities along the edges of every
      active cone are therefore added to the candidates.
    * Restricting the choice to safe candidates whenever one exists (the
      paper always uses the penalty). With several neighbours the penalty
      alone sometimes preferred a slightly unsafe, more direct velocity.
    * Overlapping pairs. When two disks already overlap no cone is defined;
      the candidates are then rewarded for moving apart instead.

    Known limitations, from a validation against the paper's scenarios
    (https://github.com/ThoChat/A_bunch_of_models/tree/main/RVO):

    * Collision-free at low and moderate density (circle of 12 agents,
      pedestrians crossing in front of a car). In dense scenes (circle of 50
      to 100 agents, the narrow passage) a finite candidate set leaves
      shallow overlaps; smaller ``dt``, finer sampling and a larger
      ``collision_weight`` do not remove them.
    * In dense flows along walls a chosen velocity can occasionally cross a
      wall, and JuPedSim then stops with ``move_on_surface(): path hit a
      wall``. This happened in the full-size narrow passage, and for 30
      agents crossing in a 6 m wide corridor (not in an 8 m one).
    * The removal of oscillations compared to plain velocity obstacles
      (``reciprocal=False``) does not show clearly in a turning-angle
      measure.
    * The callback runs in Python once per agent and step: about 5 steps
      per second for 1000 agents.

    Example:
        .. code:: python

            import jupedsim as jps
            import shapely
            from jupedsim.models.rvo import (
                ReciprocalVelocityObstacleModel,
                RVOState,
            )

            builder = jps.GeometryBuilder()
            room = builder.add_region(
                polygon=shapely.box(0, 0, 10, 10), height=0.0
            )
            sim = jps.Simulation(
                model=ReciprocalVelocityObstacleModel(),
                geometry=builder.build(),
                dt=0.025,
            )
            for start, goal in [((1, 5), (9, 5)), ((9, 5.1), (1, 5.1))]:
                sim.add_agent(
                    room.at(*start),
                    steer_to=room.at(*goal),
                    state=RVOState(velocity=(0.0, 0.0)),
                )
            sim.iterate(400)
    """

    @staticmethod
    def _candidate_velocities(
        v_pref: np.ndarray,
        v_current: np.ndarray,
        max_speed: float,
        n_speed_samples: int,
        n_angle_samples: int,
    ) -> np.ndarray:
        """Build the (n_candidates, 2) array of velocities to score."""
        speeds = np.linspace(0.0, max_speed, n_speed_samples)
        angles = np.linspace(0.0, 2 * np.pi, n_angle_samples, endpoint=False)
        s, a = np.meshgrid(speeds, angles, indexing="ij")
        grid = np.stack([s * np.cos(a), s * np.sin(a)], axis=-1).reshape(-1, 2)
        extra = np.stack([v_pref, v_current, (0.0, 0.0)])
        return np.concatenate([grid, extra], axis=0)

    @staticmethod
    def _time_to_vo_entry(
        candidates: np.ndarray,
        apex: np.ndarray,
        p_rel: np.ndarray,
        combined_radius: float,
    ) -> np.ndarray:
        """Smallest t>0 at which each candidate enters the (apex-shifted) VO.

        `u = v - apex` is treated as a closing velocity toward the disk of
        radius `combined_radius` centered at `p_rel`: we solve
        `|t*u - p_rel| = combined_radius` for the smallest positive root.
        Returns +inf where the candidate never enters (or the disk is
        already overlapped, handled by the caller).
        """
        u = candidates - apex  # (n, 2)
        a = np.einsum("ij,ij->i", u, u)
        b = -2.0 * (u @ p_rel)
        c = p_rel @ p_rel - combined_radius**2

        t = np.full(candidates.shape[0], np.inf)
        if c < 0.0:
            # Already overlapping (spawn jitter / numerical edge case, not
            # part of the textbook algorithm): no genuine "entry time"
            # exists since we're already inside. Handled by the caller via
            # a direct separation bonus instead of a time penalty.
            return t

        valid = a > 1e-12
        disc = b**2 - 4.0 * a * c
        valid &= disc >= 0.0
        sqrt_disc = np.sqrt(np.clip(disc, 0.0, None))
        denom = np.where(valid, 2.0 * a, 1.0)
        t1 = (-b - sqrt_disc) / denom
        t2 = (-b + sqrt_disc) / denom
        lo = np.minimum(t1, t2)
        hi = np.maximum(t1, t2)
        root = np.where(lo > 1e-9, lo, np.where(hi > 1e-9, hi, np.inf))
        t = np.where(valid, root, np.inf)
        return t

    @staticmethod
    def _tangent_candidates(
        apex: np.ndarray,
        p_rel: np.ndarray,
        combined_radius: float,
        max_speed: float,
    ) -> np.ndarray:
        """Velocities right at the edge of the VO cone from `apex`.

        The cone's two tangent lines to the disk of radius `combined_radius`
        centered at `p_rel` sit at angle +-asin(combined_radius/dist) from
        the `p_rel` axis. A handful of speeds along each tangent give
        candidates that pass as close as possible to the obstacle while
        remaining (right at the margin of) collision-free.
        """
        dist = np.linalg.norm(p_rel)
        ratio = np.clip(combined_radius / dist, -1.0, 1.0)
        half_angle = np.arcsin(ratio)
        axis_angle = np.arctan2(p_rel[1], p_rel[0])
        speeds = np.array([0.5, 0.75, 1.0]) * max_speed
        pts = []
        for sign in (1.0, -1.0):
            angle = axis_angle + sign * half_angle
            direction = np.array([np.cos(angle), np.sin(angle)])
            pts.append(apex[None, :] + speeds[:, None] * direction[None, :])
        return np.concatenate(pts, axis=0)

    def compute_next_state(self, state: RVOState, step):
        """Choose the new velocity of one agent, see the class docstring.

        Args:
            state: The agent's current state.
            step: What the agent perceives in this step.

        Returns:
            The new state and the movement ``v_new * dt``.
        """
        v_pref = np.array(state.max_speed) * np.array(step.route_orientation)

        if not state.is_reactive:
            # A non-cooperating obstacle (e.g. the paper's car): drives
            # straight at its own preferred velocity, oblivious to everyone.
            new_velocity = (float(v_pref[0]), float(v_pref[1]))
            movement = (new_velocity[0] * step.dt, new_velocity[1] * step.dt)
            return replace(state, velocity=new_velocity), movement

        v_current = np.array(state.velocity)
        candidates = [
            self._candidate_velocities(
                v_pref,
                v_current,
                state.max_speed,
                state.n_speed_samples,
                state.n_angle_samples,
            )
        ]

        # Pass 1: collect every active constraint (and its tangent escape
        # candidates) before scoring anything.
        constraints = []  # list of (apex, p_rel, combined_radius, overlapping)
        for neighbor in step.other_agents_in_range(state.neighbor_dist):
            p_rel = np.array(neighbor.relative_position)
            neighbor_is_reactive = getattr(neighbor.state, "is_reactive", True)
            combined_radius = state.radius + neighbor.state.radius
            if state.reciprocal and neighbor_is_reactive:
                apex = (v_current + np.array(neighbor.state.velocity)) / 2.0
            else:
                apex = np.array(neighbor.state.velocity)
            dist = np.linalg.norm(p_rel)
            overlapping = dist < combined_radius
            constraints.append((apex, p_rel, combined_radius, overlapping))
            if not overlapping:
                candidates.append(
                    self._tangent_candidates(
                        apex, p_rel, combined_radius, state.max_speed
                    )
                )

        for wall in step.walls_in_range(state.wall_dist):
            p_rel = np.array(wall.closest_point)
            apex = np.zeros(2)
            combined_radius = state.radius
            dist = np.linalg.norm(p_rel)
            overlapping = dist < combined_radius
            constraints.append((apex, p_rel, combined_radius, overlapping))
            if not overlapping:
                candidates.append(
                    self._tangent_candidates(
                        apex, p_rel, combined_radius, state.max_speed
                    )
                )

        candidates = np.concatenate(candidates, axis=0)
        speed = np.linalg.norm(candidates, axis=1)
        over_limit = speed > state.max_speed
        candidates[over_limit] *= (state.max_speed / speed[over_limit])[:, None]

        # Pass 2: score every candidate against every constraint.
        t_min = np.full(candidates.shape[0], np.inf)
        overlap_bonus = np.zeros(candidates.shape[0])
        for apex, p_rel, combined_radius, overlapping in constraints:
            dist = np.linalg.norm(p_rel)
            if overlapping:
                # No VO cone is defined once the disks overlap: directly
                # reward moving away instead of computing an entry time.
                overlap_bonus += candidates @ (-p_rel / max(dist, 1e-6))
                continue
            t = self._time_to_vo_entry(candidates, apex, p_rel, combined_radius)
            t_min = np.minimum(t_min, t)

        pref_cost = np.linalg.norm(candidates - v_pref, axis=1)
        any_overlap = any(overlapping for _, _, _, overlapping in constraints)
        safe = np.isinf(t_min)

        if any_overlap or not safe.any():
            # Either already touching someone or every sampled candidate
            # enters some cone: fall back to the soft trade-off between
            # progress and collision urgency.
            collision_cost = np.where(
                safe, 0.0, state.collision_weight / np.maximum(t_min, 0.05)
            )
            total_cost = pref_cost + collision_cost - overlap_bonus
            best = np.argmin(total_cost)
        else:
            # A hard constraint is enforceable this step: among the
            # candidates that are collision-free against every active VO,
            # take the one closest to the preferred velocity.
            best = np.flatnonzero(safe)[np.argmin(pref_cost[safe])]
        v_best = candidates[best]
        new_velocity = (float(v_best[0]), float(v_best[1]))
        movement = (new_velocity[0] * step.dt, new_velocity[1] * step.dt)
        return replace(state, velocity=new_velocity), movement
