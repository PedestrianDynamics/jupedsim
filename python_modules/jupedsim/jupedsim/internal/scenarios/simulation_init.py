# SPDX-License-Identifier: LGPL-3.0-or-later
import copy
import itertools
import json
import logging
import math
import random
import zlib
from collections import defaultdict
from typing import Any

import jupedsim as jps
import numpy as np
import shapely
from shapely.geometry import Point, Polygon

from .agent_parameters import (
    _AVM_AGENT_DEFAULTS,
    _V3_AGENT_DEFAULTS,
    OVERRIDES_KEY,
    active_overrides,
    validate_agent_parameters,
)
from .population import (
    GROUPS_KEY,
    allocate_counts,
    attach_population_groups,
    validate_population,
)

logger = logging.getLogger(__name__)


# Scenario configs carry jupedsim 1.4 model names (Decision 4 of the V+V
# integration). Each maps to the current class that implements the 1.4
# model: 1.4 ``CollisionFreeSpeedModel`` is now
# ``CollisionFreeSpeedModelTordeux2016``, 1.4 ``...V2`` is the current
# ``CollisionFreeSpeedModel`` and 1.4 ``...V3`` is
# ``MotivationCollisionFreeSpeedModel``. Every place that turns a config
# model name into a jupedsim object goes through this table.
MODEL_CLASSES: dict[str, type] = {
    "CollisionFreeSpeedModel": jps.CollisionFreeSpeedModelTordeux2016,
    "CollisionFreeSpeedModelV2": jps.CollisionFreeSpeedModel,
    "CollisionFreeSpeedModelV3": jps.MotivationCollisionFreeSpeedModel,
    "GeneralizedCentrifugalForceModel": jps.GeneralizedCentrifugalForceModel,
    "SocialForceModel": jps.SocialForceModel,
    "AnticipationVelocityModel": jps.AnticipationVelocityModel,
    "WarpDriverModel": jps.WarpDriverModel,
}


def _first_set(global_params, names, default):
    """Return the first attribute in ``names`` present on ``global_params``."""
    for name in names:
        value = getattr(global_params, name, None)
        if value is not None:
            return value
    return default


def _setting(global_params, name, default):
    """``global_params.<name>``, or ``default`` without settings."""
    if global_params is None:
        return default
    return getattr(global_params, name, default)


def resolve_state_fields(model_type: str, params: dict, global_params) -> dict:
    """Per-agent state fields of ``model_type`` (a 1.4 model name)."""
    radius = params.get("radius", 0.2)
    if model_type == "CollisionFreeSpeedModel":
        fields = {
            "radius": radius,
            "desired_speed": params.get("v0", 1.2),
            "time_gap": _setting(global_params, "csm_time_gap", 1.0),
        }
    elif model_type == "CollisionFreeSpeedModelV2":
        # The 1.4 V2 agent defaults, given explicitly: the current class
        # has calibrated defaults of its own. Its neighbor repulsion
        # anisotropy did not exist in 1.4; 0 keeps the repulsion isotropic.
        fields = {
            "radius": radius,
            "desired_speed": params.get("v0", 1.2),
            "time_gap": _setting(global_params, "time_gap", 1.0),
            "strength_neighbor_repulsion": 8.0,
            "range_neighbor_repulsion": 0.1,
            "strength_geometry_repulsion": 5.0,
            "range_geometry_repulsion": 0.02,
            "neighbor_repulsion_anisotropy": 0.0,
        }
        if global_params:
            fields["strength_neighbor_repulsion"] = getattr(
                global_params, "strength_neighbor_repulsion", 2.6
            )
            fields["range_neighbor_repulsion"] = getattr(
                global_params, "range_neighbor_repulsion", 0.1
            )
        for key in ("strength_geometry_repulsion", "range_geometry_repulsion"):
            value = getattr(global_params, f"v2_{key}", None)
            if value is not None:
                fields[key] = value
    elif model_type == "CollisionFreeSpeedModelV3":
        fields = {"radius": radius, "desired_speed": params.get("v0", 1.2)}
        for field, default in _V3_AGENT_DEFAULTS.items():
            fields[field] = getattr(global_params, f"v3_{field}", default)
    elif model_type == "WarpDriverModel":
        fields = {"radius": radius, "desired_speed": params.get("v0", 1.2)}
    elif model_type == "GeneralizedCentrifugalForceModel":
        fields = {
            "desired_speed": params.get("v0", 1.2),
            "mass": _setting(global_params, "mass", 80.0),
            "tau": _setting(global_params, "tau", 0.5),
            "a_v": _setting(global_params, "a_v", 1.0),
            "a_min": _setting(global_params, "a_min", 0.2),
            "b_min": _setting(global_params, "b_min", 0.2),
            "b_max": _setting(global_params, "b_max", 0.4),
        }
    elif model_type == "SocialForceModel":
        fields = {
            "radius": radius,
            "desired_speed": params.get("v0", 0.8),
            "reaction_time": _setting(global_params, "relaxation_time", 0.5),
            "agent_scale": _setting(global_params, "agent_strength", 2000),
            "force_distance": _setting(global_params, "agent_range", 0.08),
            "mass": _setting(global_params, "mass", 80.0),
            "obstacle_scale": _setting(
                global_params, "sfm_obstacle_scale", 2000
            ),
        }
    elif model_type == "AnticipationVelocityModel":
        fields = {"radius": radius, "desired_speed": params.get("v0", 1.2)}
        for field, default in _AVM_AGENT_DEFAULTS.items():
            fields[field] = getattr(global_params, f"avm_{field}", default)
        # JuPedSim names win over the app's T / s0 spellings.
        fields["anticipation_time"] = _first_set(
            global_params, ("anticipation_time", "T"), 1.0
        )
        fields["reaction_time"] = _first_set(
            global_params, ("reaction_time", "s0"), 0.3
        )
    else:
        raise ValueError(
            f"Unknown model type: {model_type}. "
            f"Available: {list(MODEL_CLASSES)}"
        )
    fields.update(active_overrides(params, model_type))
    return fields


def state_class(model_type: str) -> type:
    """The ``<Model>State`` class of the class ``model_type`` maps to."""
    try:
        model_class = MODEL_CLASSES[model_type]
    except KeyError:
        raise ValueError(
            f"Unknown model type: {model_type}. "
            f"Available: {list(MODEL_CLASSES)}"
        ) from None
    return getattr(jps, f"{model_class.__name__}State")


def create_agent_state(model_type: str, params: dict, global_params=None):
    """Build the per-agent ``<Model>State`` for ``model_type``.

    ``model_type`` is a 1.4 model name as found in scenario configs; the
    state belongs to the class it maps to in :data:`MODEL_CLASSES`.
    ``params`` carries the agent's ``radius`` and ``v0`` and the spawn
    area's overrides; ``global_params`` the scenario's model settings.
    """
    fields = resolve_state_fields(model_type, params, global_params)
    return state_class(model_type)(**fields)


# 1.4 registered every checkpoint and exit as a direct-steering stage and
# gave agents journeys of one such stage. The current API steers agents to
# a location instead, so stage and journey ids are plain keys now: unique,
# positive (``stage_map`` marks distributions with -1) and never handed to
# jupedsim.
_stage_ids = itertools.count(1)
_journey_ids = itertools.count(1)


def _new_stage_id() -> int:
    return next(_stage_ids)


def _new_journey_id() -> int:
    return next(_journey_ids)


def add_steered_agent(simulation, position, state, target=None) -> int:
    """Add an agent at ``position`` steered to ``target``; return its id.

    The geometry has one region (the walkable area). Without ``target``
    the agent is steered to where it stands until the per-tick steering
    assigns its first target.
    """
    region = simulation.geometry.regions()[0]
    tx, ty = position if target is None else target
    agent = simulation.add_agent(
        region.at(float(position[0]), float(position[1])),
        steer_to=region.at(float(tx), float(ty)),
        state=state,
    )
    return agent.id


def _estimate_max_capacity(polygon, max_radius):
    """Estimate how many agents fit in a polygon using packing approximation."""
    # Why: floor avoids div-by-near-zero blowing up the capacity estimate
    # when a caller passes radius=0 or a tiny test value.
    effective_radius = max(max_radius, 0.1)
    theoretical = polygon.area / (math.pi * effective_radius * effective_radius)
    # Why: 0.5 approximates random circle packing density; hexagonal packing
    # tops out at ~0.91 but jps.distribute_* lays out agents stochastically,
    # so theoretical / 2 is a conservative upper bound used to reject
    # over-packed scenarios early with a clear error instead of failing
    # inside the placement call.
    return max(1, math.floor(theoretical * 0.5))


def _get_max_agent_radius(params):
    """Get the radius used for placement spacing.

    Returns the mean radius for both constant and Gaussian distributions,
    matching the placement behavior of the Web-Based JuPedSim editor. A
    previous implementation used mean + 3*std as a safety margin for the
    Gaussian case; that turned out to be too conservative and rejected
    packings the editor accepts. Initial micro-overlaps from sampled
    radii above the mean are handled by the simulator's dynamics phase.
    """
    groups = params.get(GROUPS_KEY)
    if groups:
        return max(_effective_mean_radius(g) for g in groups)
    return params.get("radius", 0.2)


def _effective_mean_radius(group):
    """The mean radius the sampler uses for a population group."""
    if group.get("radius_distribution") == "gaussian" and group.get(
        "radius_std"
    ):
        return max(0.1, min(1.0, group["radius"]))
    return group["radius"]


def _get_distribution_mode_and_count(params):
    """Get distribution mode and agent count based on distribution_mode parameter.

    Returns:
        tuple: (distribution_mode, number_of_agents)
            - distribution_mode: 'by_number' or 'by_percentage'
            - number_of_agents: 0 for percentage mode, actual count for by_number
    """
    mode = params.get("distribution_mode", "by_number")
    if mode == "by_number":
        number = int(params.get("number", 0))
        return mode, max(0, number)
    elif mode in {"by_percentage", "fill_area", "until_full"}:
        return "by_percentage", 0
    else:
        number = int(params.get("number", 0))
        return "by_number", max(0, number)


def _get_distribution_percentage(params):
    """Return clamped distribution density percentage for by_percentage mode."""
    mode = params.get("distribution_mode", "by_number")
    default_percentage = 100 if mode in {"fill_area", "until_full"} else 50
    raw_percentage = params.get("percentage", default_percentage)
    try:
        percentage = int(float(raw_percentage))
    except (TypeError, ValueError):
        percentage = default_percentage
    return max(1, min(100, percentage))


def _speed_param(
    params: dict, canonical: str, legacy: str, default: Any
) -> Any:
    """Read a speed-family param preferring the canonical name (#73).

    An explicit JSON ``null`` counts as "not provided" for either
    spelling — it must not shadow a valid value under the other name.
    """
    value = params.get(canonical)
    if value is None:
        value = params.get(legacy)
    return default if value is None else value


_SPEED_ALIASES = (
    "desired_speed",
    "desired_speed_distribution",
    "desired_speed_std",
)


def _group_params(params, group):
    """Return ``params`` with radius and speed taken from a population group.

    The speed aliases are dropped so the group's ``v0`` is not shadowed by a
    legacy ``desired_speed`` on the same area.
    """
    merged = {k: v for k, v in params.items() if k not in _SPEED_ALIASES}
    merged.update(
        radius=group["radius"],
        radius_distribution=group["radius_distribution"],
        radius_std=group["radius_std"],
        v0=group["v0"],
        v0_distribution=group["v0_distribution"],
        v0_std=group["v0_std"],
    )
    return merged


def _sample_agent_values(params, n_agents, rng):
    """Sample per-agent radius and desired-speed values.

    Areas with a population mix are sampled per profile group; a mix owns
    radius and speed, so legacy fields on the area are ignored. Other areas
    are sampled flat.

    Per-arrival callers (``n_agents=1`` flow spawning) must use
    :func:`sample_flow_arrival`: with a mix, ``n_agents=1`` always yields
    the largest-share profile.
    """
    radii, v0s, _ = _sample_agent_values_with_profiles(params, n_agents, rng)
    return radii, v0s


def _sample_agent_values_with_profiles(params, n_agents, rng):
    """Like :func:`_sample_agent_values`, plus each agent's profile id.

    The profile list holds ``None`` for areas without a population mix.
    Draws from ``rng`` exactly as :func:`_sample_agent_values` does.
    """
    groups = params.get(GROUPS_KEY)
    if not groups:
        radii, v0s = _sample_flat_values(params, n_agents, rng)
        return radii, v0s, [None] * n_agents
    if len(groups) == 1:
        radii, v0s = _sample_flat_values(
            _group_params(params, groups[0]), n_agents, rng
        )
        return radii, v0s, [groups[0].get("profile")] * n_agents
    counts = allocate_counts([g["share"] for g in groups], n_agents)
    labels = rng.permutation(np.repeat(np.arange(len(groups)), counts))
    radii, v0s = np.empty(n_agents), np.empty(n_agents)
    for gi, group in enumerate(groups):
        idx = np.flatnonzero(labels == gi)
        r, v = _sample_flat_values(_group_params(params, group), len(idx), rng)
        radii[idx], v0s[idx] = r, v
    return radii, v0s, [groups[gi].get("profile") for gi in labels]


def sample_flow_arrival(params, rng):
    """Draw one flow arrival's ``(radius, v0)``.

    With a mix of two or more groups the arrival first picks a profile from
    one uniform draw, then samples that profile; every other area keeps the
    flat single-agent stream.
    """
    radius, v0, _ = sample_flow_arrival_with_profile(params, rng)
    return radius, v0


def sample_flow_arrival_with_profile(params, rng):
    """Draw one flow arrival's ``(radius, v0, profile)``.

    ``profile`` is the population profile id, or ``None`` for an area
    without a population mix. Draws from ``rng`` exactly as
    :func:`sample_flow_arrival` does.
    """
    groups = params.get(GROUPS_KEY)
    if not groups or len(groups) < 2:
        radii, v0s, profiles = _sample_agent_values_with_profiles(
            params, 1, rng
        )
        return float(radii[0]), float(v0s[0]), profiles[0]
    u = rng.random_sample()
    cumulative = 0.0
    chosen = groups[-1]
    for group in groups:
        cumulative += group["share"] / 100
        if u < cumulative:
            chosen = group
            break
    radii, v0s = _sample_flat_values(_group_params(params, chosen), 1, rng)
    return float(radii[0]), float(v0s[0]), chosen.get("profile")


def _sample_flat_values(params, n_agents, rng):
    """Sample per-agent radius and desired-speed values from flat params.

    For Gaussian distributions the *mean* is clamped to a safe range
    BEFORE sampling and the samples themselves are then clipped — without
    the mean clamp, a mis-configured mean (e.g. radius=2.0) collapses the
    distribution onto the clip ceiling and destroys variance. Clamping
    the mean first preserves variance while staying inside JuPedSim's
    accepted range. Constant (non-Gaussian) values pass through
    unchanged so any radius or speed JuPedSim accepts is honored.

    Accepts ``desired_speed`` as an alias for ``v0`` (and
    ``desired_speed_distribution`` / ``desired_speed_std`` for the
    distribution variants) so the public Scenario API and the legacy
    flow-spawn config can share this function.
    """
    raw_radius = params.get("radius", 0.2)
    raw_v0 = params.get("desired_speed", params.get("v0", 1.2))

    if params.get("radius_distribution") == "gaussian" and params.get(
        "radius_std"
    ):
        # Why: [0.1, 1.0] m matches the radius range the Web-Based JuPedSim
        # editor exposes; clamping the mean first preserves variance (see
        # docstring) instead of collapsing samples onto the clip ceiling.
        mean_radius = max(0.1, min(1.0, raw_radius))
        radii = rng.normal(mean_radius, params["radius_std"], n_agents).clip(
            0.1, 1.0
        )
    else:
        radii = np.full(n_agents, raw_radius)

    v0_dist = params.get(
        "desired_speed_distribution", params.get("v0_distribution")
    )
    v0_std = params.get("desired_speed_std", params.get("v0_std"))
    if v0_dist == "gaussian" and v0_std:
        # Why: [0.1, 5.0] m/s matches the editor's desired-speed range; mean
        # is clamped first for the same reason as radius above.
        mean_v0 = max(0.1, min(5.0, raw_v0))
        v0s = rng.normal(mean_v0, v0_std, n_agents).clip(0.1, 5.0)
    else:
        v0s = np.full(n_agents, raw_v0)

    return radii, v0s


def _normalize_speed_factor(value: Any) -> float:
    """Normalize checkpoint speed factor to the supported interval [0, 3]."""
    try:
        speed_factor = float(value)
    except (TypeError, ValueError):
        return 1.0
    if not np.isfinite(speed_factor) or speed_factor < 0.0:
        return 1.0
    # Why: (unclear — pending audit; see #53). Note: stage_configs elsewhere
    # in this module clamps speed_factor to [0, 1]; the two ranges disagree
    # and should be reconciled once the editor-side contract is pinned.
    return min(speed_factor, 3.0)


def _normalize_bool(value: Any) -> bool:
    """Normalize booleans from JSON-like payloads."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes", "on"}:
            return True
        if normalized in {"false", "0", "no", "off", ""}:
            return False
    return bool(value)


def _normalize_checkpoint_mode(
    waiting_time: Any,
    enable_throughput_throttling: Any,
    speed_factor: Any,
) -> tuple[float, bool, float]:
    """Enforce mutually exclusive checkpoint behavior modes."""
    try:
        normalized_waiting_time = float(waiting_time)
    except (TypeError, ValueError):
        normalized_waiting_time = 0.0
    if (
        not np.isfinite(normalized_waiting_time)
        or normalized_waiting_time < 0.0
    ):
        normalized_waiting_time = 0.0

    normalized_throughput = _normalize_bool(enable_throughput_throttling)
    normalized_speed_factor = _normalize_speed_factor(speed_factor)

    if normalized_waiting_time > 0.0:
        normalized_throughput = False
        normalized_speed_factor = 1.0
    elif normalized_throughput:
        normalized_waiting_time = 0.0
        normalized_speed_factor = 1.0
    elif abs(normalized_speed_factor - 1.0) > 1e-9:
        normalized_waiting_time = 0.0
        normalized_throughput = False

    return (
        normalized_waiting_time,
        normalized_throughput,
        normalized_speed_factor,
    )


def _normalize_variant_weights(
    distribution_journeys: list[dict[str, Any]],
) -> tuple[list[float], float]:
    """Return non-negative variant weights and a strictly positive total."""
    weights: list[float] = []
    for variant_info in distribution_journeys:
        raw_percentage = variant_info.get("variant_data", {}).get(
            "percentage", 0.0
        )
        try:
            weight = float(raw_percentage)
        except (TypeError, ValueError):
            weight = 0.0
        if not np.isfinite(weight) or weight < 0.0:
            weight = 0.0
        weights.append(weight)

    total_weight = float(sum(weights))
    if total_weight <= 0.0 and weights:
        # If all configured weights are zero/invalid, spread agents uniformly.
        weights = [1.0] * len(weights)
        total_weight = float(len(weights))
    return weights, total_weight


def _spawn_area_polygons(geometry):
    """Flatten a spawn geometry into its polygon components."""
    if geometry is None or geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        return [geometry]
    if geometry.geom_type == "MultiPolygon":
        return [
            poly for poly in getattr(geometry, "geoms", []) if not poly.is_empty
        ]
    if geometry.geom_type == "GeometryCollection":
        polygons = []
        for geom in getattr(geometry, "geoms", []):
            polygons.extend(_spawn_area_polygons(geom))
        return polygons
    return []


def _placeable_spawn_polygons(geometry, distance_to_polygon):
    """Spawn polygons that can hold at least one agent.

    Why: a start area that crosses an obstacle by a few centimetres leaves
    slivers on the far side, and jupedsim raises on any piece where no point
    keeps ``distance_to_polygon`` from the boundary, failing the whole run.
    """
    return [
        polygon
        for polygon in _spawn_area_polygons(geometry)
        if not polygon.buffer(-distance_to_polygon).is_empty
    ]


def _no_placeable_piece_error(distance_to_polygon):
    return ValueError(
        "No part of the spawn area is wide enough for one agent of radius "
        f"{distance_to_polygon:.2f} m once obstacles are cut out. Enlarge the "
        "start area or move it away from the obstacle."
    )


def _distribute_positions_until_filled(
    spawn_area, distance_to_agents, distance_to_polygon, seed
):
    """Return shuffled candidate positions across all connected spawn polygons.

    Pieces where jupedsim cannot sample a first point are skipped. Raises
    ``ValueError`` when the spawn area is not empty but no piece holds an agent.
    """
    pieces = _spawn_area_polygons(spawn_area)
    if not pieces:
        return []

    positions = []
    for index, polygon in enumerate(
        _placeable_spawn_polygons(spawn_area, distance_to_polygon)
    ):
        try:
            positions.extend(
                jps.distribute_until_filled(
                    polygon=polygon,
                    distance_to_agents=distance_to_agents,
                    distance_to_polygon=distance_to_polygon,
                    seed=seed + index,
                )
            )
        except jps.distributions.IncorrectParameterError:
            # Why: erosion can leave a strip so thin that jupedsim's random
            # sampling never hits it; such a piece holds no agent.
            continue
    if not positions:
        raise _no_placeable_piece_error(distance_to_polygon)

    shuffle_rng = random.Random(seed)
    shuffle_rng.shuffle(positions)
    return positions


def _distribute_positions_by_number(
    spawn_area, number_of_agents, distance_to_agents, distance_to_polygon, seed
):
    """Place a fixed number of agents across all connected spawn polygons."""
    if number_of_agents <= 0 or not _spawn_area_polygons(spawn_area):
        return []
    polygons = _placeable_spawn_polygons(spawn_area, distance_to_polygon)
    if not polygons:
        raise _no_placeable_piece_error(distance_to_polygon)

    if len(polygons) == 1:
        return jps.distribute_by_number(
            polygon=polygons[0],
            number_of_agents=number_of_agents,
            distance_to_agents=distance_to_agents,
            distance_to_polygon=distance_to_polygon,
            seed=seed,
        )

    candidate_positions = _distribute_positions_until_filled(
        spawn_area=spawn_area,
        distance_to_agents=distance_to_agents,
        distance_to_polygon=distance_to_polygon,
        seed=seed,
    )
    if number_of_agents > len(candidate_positions):
        raise ValueError(
            f"Requested {number_of_agents} agents but only {len(candidate_positions)} positions fit in the connected spawn regions."
        )
    return candidate_positions[:number_of_agents]


def _place_by_number(spawn_area, params, requested_count, seed):
    """Place ``requested_count`` agents in ``spawn_area`` for one static start area.

    Single owner of the placer call so the real run and
    :func:`dry_run_static_placement` cannot drift apart.

    Why: jps.distribute_* takes circle-disjointness constraints. Two agents
    of radius r need centers >= 2r apart, and a circle of radius r needs
    >= r clearance from a wall. Anything larger here is an undocumented
    padding and was the bug fixed in #51.
    """
    max_radius = _get_max_agent_radius(params)
    return _distribute_positions_by_number(
        spawn_area=spawn_area,
        number_of_agents=requested_count,
        distance_to_agents=2 * max_radius,
        distance_to_polygon=max_radius,
        seed=seed,
    )


def _require_static_capacity(dist_id, spawn_area, params, requested_count):
    """Reject a static start area whose request exceeds the packing estimate."""
    max_capacity = _estimate_max_capacity(
        spawn_area, _get_max_agent_radius(params)
    )
    if requested_count <= max_capacity:
        return
    raise ValueError(
        f"Distribution '{dist_id}': requested {requested_count} agents "
        f"but area can hold at most ~{max_capacity}. "
        f"Reduce the number of agents or enlarge the distribution area."
    )


def _fallback_spawn_area(dist_area, walkable_polygon, obstacles_union):
    """Spawn area used by the fallback path: minus obstacles, clipped to walkable."""
    clean_dist_area = dist_area
    if obstacles_union and not obstacles_union.is_empty:
        clean_dist_area = dist_area.difference(obstacles_union)
    return shapely.intersection(clean_dist_area, walkable_polygon)


def uses_complete_config(data: dict[str, Any]) -> bool:
    """True when the journeys_v2 path runs; False selects the fallback path.

    Journey Definition v2 (issue #376) is the only journey path. The
    fallback runs when no distribution has journeys or a journey is
    missing altogether.
    """
    if "distributions" not in data or not data["distributions"]:
        return False
    return bool(data.get("journeys_v2")) and any(
        (d.get("journey_weights") or [])
        for d in (data.get("distributions") or {}).values()
    )


def fallback_placement_index(data: dict[str, Any], dist_id: str) -> int:
    """Position of ``dist_id`` in the fallback path's distribution list.

    Mirrors the filter in :func:`_initialize_with_fallback` (a distribution
    counts when it has at least three coordinates); the fallback placer
    seeds start area ``i`` with ``seed + i``.
    """
    index = 0
    for key, dist_data in data["distributions"].items():
        coords = dist_data.get("coordinates")
        if not (isinstance(coords, list) and len(coords) >= 3):
            continue
        if str(key) == str(dist_id):
            return index
        index += 1
    raise KeyError(dist_id)


def dry_run_static_placement(
    data: dict[str, Any],
    walkable_polygon: Polygon,
    dist_id: str,
    requested_count: int,
    seed: int,
) -> list[tuple[float, float]]:
    """Run the real placer for one static start area without a simulation.

    Uses the same spawn area, radius, distances and seed derivation as the
    run that :func:`initialize_simulation_from_json` performs for ``seed``,
    so a scenario that passes here places the same agents in the real run.
    Raises whatever the run would raise (the capacity ``ValueError`` or
    jupedsim's ``AgentNumberError``).
    """
    from shapely.ops import unary_union

    # Resolve the area's population groups on a copy so the caller's
    # scenario data does not gain derived state.
    area_view: dict = {
        "population_profiles": data.get("population_profiles"),
        "distributions": {
            dist_id: copy.deepcopy(data["distributions"][dist_id])
        },
    }
    validate_population(area_view)
    attach_population_groups(area_view)
    dist_data = area_view["distributions"][dist_id]
    params = dist_data.get("parameters", {})
    if isinstance(params, str):
        params = json.loads(params)
    polygon = Polygon(dist_data["coordinates"])
    if uses_complete_config(data):
        spawn_area = shapely.intersection(polygon, walkable_polygon)
        placement_seed = seed
    else:
        holes = [Polygon(interior) for interior in walkable_polygon.interiors]
        obstacles_union = unary_union(holes) if holes else None
        spawn_area = _fallback_spawn_area(
            polygon, walkable_polygon, obstacles_union
        )
        placement_seed = seed + fallback_placement_index(data, dist_id)
    if spawn_area.is_empty:
        return []
    _require_static_capacity(dist_id, spawn_area, params, requested_count)
    return _place_by_number(spawn_area, params, requested_count, placement_seed)


def _pick_initial_stage_target(
    stage_cfg: dict[str, Any],
    rng,
    agent_radius: float,
    # Why: (unclear — pending audit; see #53). 0.25 m is the empirical
    # default also baked into the agent_wait_info dicts below; it controls
    # how far inside a target polygon agents must penetrate to count as
    # "arrived". Reach_dwell_seconds=0.2 alongside it is similarly empirical.
    reach_penetration: float = 0.25,
):
    """Pick a target point inside the stage polygon.

    Transit stages use the centroid so agents approach head-on.
    Waiting stages use a random interior point to distribute agents.
    """
    cfg = stage_cfg or {}
    polygon = cfg.get("polygon")
    if polygon is None:
        return None

    is_transit = (
        float(cfg.get("waiting_time", 0.0)) <= 0.0
        and cfg.get("stage_type") != "exit"
    )
    if is_transit:
        try:
            centroid = polygon.centroid
            return (centroid.x, centroid.y)
        except AttributeError:
            pass

    # Why: (unclear — pending audit; see #53). Empirical floor on the
    # target's clearance from the polygon edge: at least 0.05 m, at least
    # 80% of the agent radius, and at least reach_penetration. The largest
    # of the three wins via max(), keeping sampled targets a small step
    # inside the polygon edge.
    target_clearance = max(
        0.05, float(agent_radius) * 0.8, float(reach_penetration)
    )
    return _random_point_in_polygon(
        polygon, rng, min_clearance=target_clearance
    )


def build_agent_path_state(
    variant_data: dict[str, Any],
    journey_key: str | None,
    transitions: list[dict[str, Any]],
    direct_steering_info: dict[str, dict[str, Any]],
    waypoint_routing: dict[str, Any] | None,
    seed: int,
    agent_id: int,
    agent_radius: float = 0.2,
) -> dict[str, Any] | None:
    """Build DS routing state as origin->weighted-next mapping."""
    if not direct_steering_info:
        return None

    outgoing: dict[str, list[str]] = {}

    def _append_edge(origin: str, target: str) -> None:
        targets = outgoing.setdefault(origin, [])
        if target not in targets:
            targets.append(target)

    # Build outgoing edges from the variant's resolved stages first.
    full_stages = variant_data.get("stages", []) or variant_data.get(
        "actual_stages", []
    )
    variant_edges: set = set()
    for idx in range(len(full_stages) - 1):
        from_stage = full_stages[idx]
        to_stage = full_stages[idx + 1]
        if isinstance(from_stage, str) and isinstance(to_stage, str):
            _append_edge(from_stage, to_stage)
            variant_edges.add(from_stage)

    # Add journey transitions only for stages NOT already covered by the variant.
    # This preserves cyclic edges and continuity while preventing re-randomization
    # at routing split points where the variant has already resolved the choice.
    if journey_key:
        for transition in transitions:
            if transition.get("journey_id") != journey_key:
                continue
            from_stage = transition.get("from")
            to_stage = transition.get("to")
            if isinstance(from_stage, str) and isinstance(to_stage, str):
                if from_stage not in variant_edges:
                    _append_edge(from_stage, to_stage)

    # Invariant: variant-resolved edges are authoritative inside the variant's
    # sampled path; global routing only applies to routing-split nodes the
    # variant never explored. A stage present in variant_edges has already been
    # pre-sampled at variant generation time — leaving it alone preserves the
    # agent's assigned branch. Stages outside the variant's path (e.g. a shared
    # waypoint a short variant ends at) would otherwise dead-end at runtime, so
    # we seed path_choices with their global outgoing transitions here.
    for transition in transitions:
        from_stage = transition.get("from")
        to_stage = transition.get("to")
        if not isinstance(from_stage, str) or not isinstance(to_stage, str):
            continue
        if from_stage in variant_edges:
            continue
        if not _is_routing_split_node(from_stage):
            continue
        _append_edge(from_stage, to_stage)

    if not outgoing:
        return None

    path_choices: dict[str, list[tuple[str, float]]] = {}
    routing_for_journey = (
        waypoint_routing if isinstance(waypoint_routing, dict) else {}
    )
    for origin, targets in outgoing.items():
        configured = routing_for_journey.get(origin, {}).get("destinations", [])

        choices: list[tuple[str, float]] = []
        if configured:
            for dest in configured:
                target = dest.get("target")
                pct = float(dest.get("percentage", 0.0))
                if (
                    isinstance(target, str)
                    and target in targets
                    and target in direct_steering_info
                    and pct > 0
                ):
                    choices.append((target, pct))
        if not choices:
            ds_targets = [
                target for target in targets if target in direct_steering_info
            ]
            if len(ds_targets) == 1:
                choices = [(ds_targets[0], 100.0)]
            elif len(ds_targets) > 1:
                uniform_pct = 100.0 / len(ds_targets)
                choices = [(target, uniform_pct) for target in ds_targets]

        if choices:
            path_choices[origin] = choices

    if not path_choices:
        return None

    distribution_stages = [
        stage
        for stage in full_stages
        if isinstance(stage, str) and stage.startswith("jps-distributions_")
    ]
    start_origin = next(
        (stage for stage in distribution_stages if stage in path_choices), None
    )
    if start_origin is None:
        start_origin = next(
            (
                stage
                for stage in variant_data.get("actual_stages", [])
                if isinstance(stage, str) and stage in path_choices
            ),
            None,
        )
    if start_origin is None:
        return None

    start_choices = path_choices.get(start_origin, [])
    if not start_choices:
        return None
    # Why: 9973 is a prime used as a per-agent seed multiplier so adjacent
    # agent ids produce well-separated RNG streams. Same constant is reused
    # at every per-agent seeding site in this module.
    chooser_rng = random.Random(int(seed) + int(agent_id) * 9973)
    total = sum(max(0.0, float(weight)) for _, weight in start_choices)
    if total <= 0:
        current_target_stage = start_choices[0][0]
    else:
        pick = chooser_rng.random() * total
        running = 0.0
        current_target_stage = start_choices[-1][0]
        for stage_key, weight in start_choices:
            running += max(0.0, float(weight))
            if pick <= running:
                current_target_stage = stage_key
                break

    stage_configs: dict[str, dict[str, Any]] = {}
    for stage_key, info in direct_steering_info.items():
        stage_configs[stage_key] = {
            "polygon": info.get("polygon"),
            "stage_type": info.get("stage_type", "checkpoint"),
            "waiting_time": float(info.get("waiting_time", 0.0)),
            "waiting_time_distribution": info.get(
                "waiting_time_distribution", "constant"
            ),
            "waiting_time_std": float(info.get("waiting_time_std", 1.0)),
            "enable_throughput_throttling": bool(
                info.get("enable_throughput_throttling", False)
            ),
            "max_throughput": float(info.get("max_throughput", 1.0)),
            "speed_factor": _normalize_speed_factor(
                info.get("speed_factor", 1.0)
            ),
        }

    base_seed = int(seed) + int(agent_id) * 9973
    target_rng = np.random.RandomState(base_seed)
    target = _pick_initial_stage_target(
        stage_configs.get(current_target_stage, {}),
        target_rng,
        float(agent_radius),
        0.25,
    )

    return {
        "mode": "path",
        "path_choices": path_choices,
        "stage_configs": stage_configs,
        "current_origin": start_origin,
        "current_target_stage": current_target_stage,
        "target": target,
        "target_assigned": False,
        "state": "to_target",
        "wait_until": None,
        "inside_since": None,
        "reach_penetration": 0.25,
        "reach_dwell_seconds": 0.2,
        "step_index": 0,
        "base_seed": base_seed,
    }


def initialize_simulation_from_json(
    json_path: str,
    simulation: jps.Simulation,
    walkable_area: Any,
    seed: int = 42,
    model_type: str = "CollisionFreeSpeedModel",
    global_parameters=None,
) -> tuple[
    dict[str, Any], list[tuple[float, float]], dict[int, float], dict[str, Any]
]:
    """
    Initialize a JuPedSim simulation from a JSON configuration with fallback logic.
    """
    try:
        with open(json_path) as f:
            data = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError) as e:
        raise ValueError(f"Error loading JSON configuration: {e}")

    # Only require exits - everything else can be fallback
    if "exits" not in data or not data["exits"]:
        raise ValueError("At least one exit is required in JSON configuration")

    # Reject invalid agent parameters before any agent is placed.
    validate_agent_parameters(data, model_type, global_parameters)
    validate_population(data)
    attach_population_groups(data)

    # Check what's missing and use fallback logic
    needs_fallback = False
    fallback_reasons = []

    if "distributions" not in data or not data["distributions"]:
        needs_fallback = True
        fallback_reasons.append("No distributions defined")

    if not uses_complete_config(data):
        needs_fallback = True
        fallback_reasons.append("No journeys defined")

    if "checkpoints" not in data and "waiting_polygons" not in data:
        data["checkpoints"] = {}

    if needs_fallback:
        logger.info(f"Using fallback logic: {', '.join(fallback_reasons)}")

        result_data, positions, agent_radii, spawning_info = (
            _initialize_with_fallback(
                simulation,
                data,
                walkable_area,
                seed,
                model_type,
                global_parameters,
            )
        )
        # Return empty spawning_info for fallback
        return result_data, positions, agent_radii, spawning_info
    else:
        # Use original logic for complete configurations
        result_data, positions, agent_radii, spawning_info = (
            _initialize_complete_config(
                simulation,
                data,
                walkable_area,
                seed,
                model_type,
                global_parameters,
            )
        )
        return result_data, positions, agent_radii, spawning_info


def _initialize_complete_config(
    simulation: jps.Simulation,
    data: dict[str, Any],
    walkable_area: Any,
    seed: int,
    model_type: str,
    global_parameters=None,
) -> tuple[
    dict[str, Any], list[tuple[float, float]], dict[int, float], dict[str, Any]
]:
    """Original initialization logic for complete configurations"""
    stage_map, direct_steering_info = _add_stages(
        simulation, data, walkable_area
    )
    dist_geom, dist_params = _process_distributions(data)
    # Journey Definition v2 (issue #376) is now the only journey path.
    # The legacy waypoint-routing builder was removed in phase 5d.
    journey_data = _create_journeys_v2(simulation, data, stage_map)
    global_ds_stage_id = None
    global_ds_journey_id = None
    if direct_steering_info:
        global_ds_stage_id = _new_stage_id()
        global_ds_journey_id = _new_journey_id()

    positions, agent_radii, spawning_info = _add_agents(
        simulation=simulation,
        data=data,
        stage_map=stage_map,
        dist_geom=dist_geom,
        dist_params=dist_params,
        journey_data=journey_data,
        walkable_area=walkable_area,
        seed=seed,
        model_type=model_type,
        global_parameters=global_parameters,
        direct_steering_info=direct_steering_info,
        global_ds_journey_id=global_ds_journey_id,
        global_ds_stage_id=global_ds_stage_id,
    )

    # Inject direct steering info into spawning_info
    spawning_info["direct_steering_info"] = direct_steering_info
    spawning_info["global_ds_journey_id"] = global_ds_journey_id
    spawning_info["global_ds_stage_id"] = global_ds_stage_id

    return (
        {
            "stage_map": stage_map,
            "journey_ids": journey_data["journey_ids"],
        },
        positions,
        agent_radii,
        spawning_info,
    )


def _checkpoint_carries_behavior(info: dict[str, Any]) -> bool:
    """Whether a checkpoint does anything beyond being a point in space.

    A checkpoint carries behavior when it makes agents wait, changes their
    speed, or throttles them. Throttling with a non-positive `max_throughput`
    is a no-op at runtime (see the guard in the runner's throttle step), so it
    does not count — but an *omitted* rate is not: the runtime reads
    `max_throughput` with a default of 1.0 and throttles. This function uses
    the same default, so the predicate agrees with what the runtime will do.

    Takes an entry of the stage-config map the runtime is handed, so the
    values tested here are the normalized ones that actually apply.

    The fallback (no `journeys_v2`) path chains only behavior-carrying
    checkpoints; see `_build_fallback_checkpoint_chain`.
    """
    if float(info.get("waiting_time", 0.0) or 0.0) > 0.0:
        return True
    if abs(_normalize_speed_factor(info.get("speed_factor", 1.0)) - 1.0) > 1e-9:
        return True
    return bool(info.get("enable_throughput_throttling", False)) and (
        float(info.get("max_throughput", 1.0) or 0.0) > 0.0
    )


def _build_fallback_checkpoint_chain(
    ordered_checkpoint_ids: list[str], nearest_exit_id: str
) -> tuple[dict[str, list[tuple[str, float]]], str]:
    """Build a path_choices map that chains a list of checkpoints into the nearest exit.

    Used by the fallback (no `journeys_v2`) path to honor checkpoint
    `waiting_time` and `speed_factor` settings instead of sending every agent
    straight to the closest exit (the regression that caused
    jupedsim-scenarios#8).

    Ordering semantics: a single chain shared by the whole population, in
    scenario JSON insertion order, terminating at the exit nearest each
    agent's spawn point. Spawn position does not influence the order of the
    checkpoints themselves — that is intended, so agents in the same
    distribution take the same route and a given JSON always routes the same
    way.

    Callers pass only checkpoints that carry behavior
    (`_checkpoint_carries_behavior`). An inert checkpoint — no waiting time,
    no speed factor, no effective throttling — is not a mandatory waypoint:
    chaining it would reroute the entire population through a stage that
    exists only as drawn geometry (jupedsim-scenarios#76). Note this is a
    value test, not a declared intent: a checkpoint deliberately placed as a
    pure waypoint is indistinguishable from a forgotten one in the current
    schema, so it is dropped too. Express such a route as a `journeys_v2`
    sequence.

    Returns
    -------
    (path_choices, first_target_stage)
        ``path_choices`` keys are origin stages, values are
        ``[(next_stage, 100.0)]``. ``first_target_stage`` is the first
        checkpoint (or ``nearest_exit_id`` when there are no checkpoints).
    """
    if not ordered_checkpoint_ids:
        return {}, nearest_exit_id
    chain = list(ordered_checkpoint_ids) + [nearest_exit_id]
    path_choices: dict[str, list[tuple[str, float]]] = {}
    for i in range(len(chain) - 1):
        path_choices[chain[i]] = [(chain[i + 1], 100.0)]
    return path_choices, chain[0]


def _initialize_with_fallback(
    simulation: jps.Simulation,
    data: dict[str, Any],
    walkable_area: Any,
    seed: int,
    model_type: str,
    global_parameters=None,
) -> tuple[
    dict[str, Any], list[tuple[float, float]], dict[int, float], dict[str, Any]
]:
    """Fallback initialization logic"""
    import numpy as np
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    # print("Data:", data)

    # Extract default parameters from distributions if available
    default_agent_radius = 0.2
    default_v0 = 1.2
    default_n_agents = 100

    # Try to get parameters from the first distribution with valid parameters
    if "distributions" in data and data["distributions"]:
        for dist_id, dist_data in data["distributions"].items():
            if "parameters" in dist_data:
                params = dist_data["parameters"]
                logger.info(f"Processing with parameters: {params}")
                if isinstance(params, str):
                    try:
                        params = json.loads(params)
                    except Exception:
                        continue

                if isinstance(params, dict):
                    default_agent_radius = params.get(
                        "radius", default_agent_radius
                    )
                    default_v0 = float(
                        _speed_param(params, "desired_speed", "v0", default_v0)
                    )
                    default_n_agents = params.get("number", default_n_agents)
                    break

    # # Default parameters
    # default_agent_radius = 0.2
    # default_v0 = 1.2
    # default_n_agents = 100

    # Override defaults with global parameters if provided
    if global_parameters:
        default_v0 = getattr(global_parameters, "v0", default_v0)
        default_agent_radius = getattr(
            global_parameters, "radius", default_agent_radius
        )
        default_n_agents = getattr(
            global_parameters, "number", default_n_agents
        )

    logger.info(
        f"Using default parameters: v0={default_v0}, radius={default_agent_radius}, n_agents={default_n_agents}"
    )
    # Step 1: Add exits to simulation
    stage_map = {}
    exits = []
    exit_geometries = {}
    direct_steering_info = {}

    for exit_id, exit_data in data.get("exits", {}).items():
        if "coordinates" in exit_data:
            coords = exit_data["coordinates"]
            if isinstance(coords, list) and len(coords) >= 3:
                exit_polygon = Polygon(coords)
                exits.append(exit_polygon)

                enable_throttling = _normalize_bool(
                    exit_data.get("enable_throughput_throttling", False)
                )
                ds_stage = _new_stage_id()
                stage_map[exit_id] = ds_stage
                exit_geometries[exit_id] = exit_polygon

                # Direct-steering targets are sampled inside this polygon and
                # passed to JuPedSim via agent.target. Exits that extend past
                # the walkable boundary (open-street pattern) would yield
                # targets outside the accessible area; clip to the absorbing
                # area (exit intersected with walkable) so samples stay inside.
                steering_polygon = _clip_exit_to_walkable(
                    exit_polygon, walkable_area.polygon
                )

                direct_steering_info[exit_id] = {
                    "polygon": steering_polygon,
                    "waiting_time": 0.0,
                    "waiting_time_distribution": "constant",
                    "waiting_time_std": 0.0,
                    "speed_factor": 1.0,
                    "ds_stage_id": ds_stage,
                    "enable_throughput_throttling": enable_throttling,
                    "max_throughput": float(
                        exit_data.get("max_throughput", 0.0)
                    ),
                    "stage_type": "exit",
                }

    if not exits:
        raise ValueError("No valid exits found in configuration")

    # Preserve checkpoint direct-steering metadata even in fallback mode so
    # runtime zone speed factors can still be applied without explicit journeys.
    checkpoint_data = data.get("checkpoints", {}) or data.get(
        "waiting_polygons", {}
    )
    for cp_id, cp_data in checkpoint_data.items():
        coordinates = cp_data.get("coordinates", [])
        if not coordinates:
            continue
        try:
            checkpoint_polygon = Polygon(coordinates)
        except Exception:
            continue
        waiting_time, enable_throttling, speed_factor = (
            _normalize_checkpoint_mode(
                cp_data.get("waiting_time", 0),
                cp_data.get("enable_throughput_throttling", False),
                cp_data.get("speed_factor", 1.0),
            )
        )
        direct_steering_info[cp_id] = {
            "polygon": checkpoint_polygon,
            "waiting_time": waiting_time,
            "waiting_time_distribution": cp_data.get(
                "waiting_time_distribution", "constant"
            ),
            "waiting_time_std": cp_data.get("waiting_time_std", 1.0),
            "speed_factor": speed_factor,
            "enable_throughput_throttling": enable_throttling,
            "max_throughput": cp_data.get("max_throughput", 1.0),
            "stage_type": "checkpoint",
        }

    # Geometry-only speed zones are applied at runtime and are not journey stages.
    for zone_id, zone_data in data.get("zones", {}).items():
        coordinates = zone_data.get("coordinates", [])
        if not coordinates:
            continue
        try:
            zone_polygon = Polygon(coordinates)
        except Exception:
            continue
        direct_steering_info[zone_id] = {
            "polygon": zone_polygon,
            "waiting_time": 0.0,
            "waiting_time_distribution": "constant",
            "waiting_time_std": 0.0,
            "speed_factor": _normalize_speed_factor(
                zone_data.get("speed_factor", 1.0)
            ),
            "enable_throughput_throttling": False,
            "max_throughput": 0.0,
            "stage_type": "zone",
        }

    # Step 2: Handle distributions (use walkable area if none provided)
    distributions = []
    distribution_params = []  # Store parameters for each distribution
    # Stable per-distribution identifier (e.g. "jps-distributions_0") carried
    # through every spawn step so user-facing errors reference what the
    # editor / config author wrote, not an opaque enumerate index.
    distribution_ids: list[str] = []
    total_agents = 0

    if "distributions" in data and data["distributions"]:
        # Use provided distributions
        for dist_id, dist_data in data["distributions"].items():
            if "coordinates" in dist_data:
                coords = dist_data["coordinates"]
                if isinstance(coords, list) and len(coords) >= 3:
                    dist_polygon = Polygon(coords)
                    distributions.append(dist_polygon)
                    distribution_ids.append(str(dist_id))

                    # Get parameters for this specific distribution
                    params = dist_data.get("parameters", {})
                    if isinstance(params, str):
                        try:
                            params = json.loads(params)
                        except Exception:
                            params = {}

                    # Use distribution-specific parameters or fall back to defaults
                    dist_params = {
                        "number": params.get("number", default_n_agents),
                        "radius": params.get("radius", default_agent_radius),
                        # Canonical desired_speed* first; legacy v0* fallback (#73).
                        "v0": _speed_param(
                            params, "desired_speed", "v0", default_v0
                        ),
                        "distribution_mode": params.get(
                            "distribution_mode", "by_number"
                        ),
                        "percentage": params.get("percentage", None),
                        OVERRIDES_KEY: params.get(OVERRIDES_KEY),
                        GROUPS_KEY: params.get(GROUPS_KEY),
                        "use_flow_spawning": params.get(
                            "use_flow_spawning", False
                        ),
                        "flow_start_time": params.get("flow_start_time", 0),
                        "flow_end_time": params.get("flow_end_time", 10),
                        "strict_spawning": params.get("strict_spawning", False),
                        "use_premovement": params.get("use_premovement", False),
                        "premovement_distribution": params.get(
                            "premovement_distribution", "gamma"
                        ),
                        "premovement_param_a": params.get(
                            "premovement_param_a", None
                        ),
                        "premovement_param_b": params.get(
                            "premovement_param_b", None
                        ),
                        "premovement_seed": params.get(
                            "premovement_seed", None
                        ),
                        "radius_distribution": params.get(
                            "radius_distribution", "constant"
                        ),
                        "radius_std": params.get("radius_std", None),
                        "v0_distribution": _speed_param(
                            params,
                            "desired_speed_distribution",
                            "v0_distribution",
                            "constant",
                        ),
                        "v0_std": _speed_param(
                            params, "desired_speed_std", "v0_std", None
                        ),
                    }

                    distribution_params.append(dist_params)
                    total_agents += int(dist_params["number"])

                    logger.info(f"Distribution {dist_id}: {dist_params}")
    # Fallback: use walkable area if no valid distributions
    if not distributions:
        logger.info(
            "No valid distributions found; using walkable area as fallback"
        )
        distributions = [walkable_area.polygon]
        distribution_ids = ["walkable-area-fallback"]
        distribution_params = [
            {
                "number": default_n_agents,
                "radius": default_agent_radius,
                "v0": default_v0,
                "distribution_mode": "by_number",
                "percentage": None,
                "use_flow_spawning": False,
                "flow_start_time": 0,
                "flow_end_time": 10,
                "use_premovement": False,
                "premovement_distribution": "gamma",
                "premovement_param_a": None,
                "premovement_param_b": None,
                "premovement_seed": None,
            }
        ]
        total_agents = default_n_agents

    # Step 3: Create a single global DS journey for all fallback agents
    global_ds_stage_id = _new_stage_id()
    global_ds_journey_id = _new_journey_id()

    # Step 4: Handle obstacles (holes in walkable area)
    holes = [Polygon(interior) for interior in walkable_area.polygon.interiors]
    obstacles_union = unary_union(holes) if holes else None

    # Step 5: Handle flow spawning vs immediate spawning
    spawning_freqs_and_numbers = []
    starting_pos_per_source = []
    num_agents_per_source = []
    flow_distributions: list[dict[str, Any]] = []
    has_flow_spawning = False

    all_positions = []
    agent_radii = {}
    agent_profiles: dict[int, str | None] = {}
    agent_counter = 0
    fallback_agent_wait_info = {}

    immediate_spawn_distributions = []

    np.random.seed(seed)

    # Separate flow spawning from immediate spawning
    for i, (dist_area, dist_params) in enumerate(
        zip(distributions, distribution_params, strict=False)
    ):
        # Stable identifier for user-facing log/error messages.
        dist_id = (
            distribution_ids[i] if i < len(distribution_ids) else f"index-{i}"
        )
        use_flow_spawning = dist_params.get("use_flow_spawning", False)
        dist_mode, requested_n_agents = _get_distribution_mode_and_count(
            dist_params
        )

        if dist_mode == "by_number" and requested_n_agents <= 0:
            continue

        # Remove obstacles and clip to the walkable area
        clean_dist_area = _fallback_spawn_area(
            dist_area, walkable_area.polygon, obstacles_union
        )

        if clean_dist_area.is_empty:
            logger.warning(f"Distribution '{dist_id}' is outside walkable area")
            continue

        if use_flow_spawning:
            has_flow_spawning = True

            max_radius = _get_max_agent_radius(dist_params)
            max_capacity = _estimate_max_capacity(clean_dist_area, max_radius)

            # Flow spawning: agents spawn over time so the full requested
            # count is valid even if it exceeds simultaneous capacity.
            if dist_mode == "by_number":
                n_agents = requested_n_agents
            else:  # by_percentage
                percentage = _get_distribution_percentage(dist_params)
                n_agents = max(1, int(max_capacity * percentage / 100))

            if n_agents <= 0:
                logger.warning(f"No agents fit in distribution '{dist_id}'")
                continue

            # Get flow parameters
            flow_start_time = max(0, dist_params.get("flow_start_time", 0))
            flow_end_time = max(
                flow_start_time + 0.1, dist_params.get("flow_end_time", 10)
            )
            flow_duration = flow_end_time - flow_start_time

            # Validate flow rate does not exceed area capacity
            flow_rate = n_agents / flow_duration
            if flow_rate > max_capacity:
                raise ValueError(
                    f"Distribution '{dist_id}': flow rate of {flow_rate:.1f} agents/s "
                    f"exceeds area capacity of {max_capacity} agents. "
                    f"Reduce the number of agents ({n_agents}) or increase "
                    f"the flow duration ({flow_duration:.1f}s)."
                )

            dist_params["number"] = n_agents

            # Calculate frequency (seconds between spawns)
            frequency = flow_duration / n_agents
            agents_per_spawn = 1  # spawn 1 agent at a time for smooth flow

            spawning_freqs_and_numbers.append([frequency, agents_per_spawn])
            num_agents_per_source.append(n_agents)

            # Why: jps.distribute_* takes circle-disjointness constraints —
            # two agents of radius r need centers ≥ 2r apart, and a circle of
            # radius r needs ≥ r clearance from a wall. Anything larger here
            # is an undocumented padding and was the bug fixed in #51.
            positions = _distribute_positions_until_filled(
                spawn_area=clean_dist_area,
                distance_to_agents=2 * max_radius,
                distance_to_polygon=max_radius,
                seed=seed + i,
            )
            starting_pos_per_source.append(positions)

            # Store flow distribution info
            flow_distributions.append(
                {
                    "dist_index": i,
                    "dist_id": dist_id,
                    "params": dist_params,
                    "start_time": flow_start_time,
                    "end_time": flow_end_time,
                    "area": clean_dist_area,
                }
            )

            logger.info(
                f"Flow spawning: Distribution '{dist_id}' - {n_agents} agents over {flow_duration}s"
            )
        else:
            # Store for immediate spawning
            immediate_spawn_distributions.append(
                {
                    "area": clean_dist_area,
                    "params": dist_params,
                    "index": i,
                    "dist_id": dist_id,
                }
            )

    # Handle immediate spawning (with optional premovement)
    premovement_times = {}  # Dictionary mapping agent_id -> (premovement_time, position)
    has_premovement = False

    for spawn_data in immediate_spawn_distributions:
        try:
            max_radius = _get_max_agent_radius(spawn_data["params"])
            max_capacity = _estimate_max_capacity(
                spawn_data["area"], max_radius
            )
            dist_mode, requested_count = _get_distribution_mode_and_count(
                spawn_data["params"]
            )
            if dist_mode == "by_percentage":
                percentage = _get_distribution_percentage(spawn_data["params"])
                requested_count = max(1, int(max_capacity * percentage / 100))
            _require_static_capacity(
                spawn_data["dist_id"],
                spawn_data["area"],
                spawn_data["params"],
                requested_count,
            )
            positions = _place_by_number(
                spawn_data["area"],
                spawn_data["params"],
                requested_count,
                seed + spawn_data["index"],
            )
        except Exception as e:
            error_msg = (
                f"CRITICAL: Failed to place agents in distribution '{spawn_data['dist_id']}'. "
                f"Error: {str(e)}. This usually means the spawn area is too small or crowded. "
                f"Consider: 1) Making the distribution area larger, 2) Reducing the number of agents, "
                f"3) Increasing distance between agents, or 4) Checking for obstacles in the area."
            )
            logger.error(f"{error_msg}")
            raise Exception(error_msg)

        # Check if this distribution uses premovement
        use_premovement = spawn_data["params"].get("use_premovement", False)

        # Generate premovement times if enabled
        agent_premovement_times = None
        if use_premovement:
            has_premovement = True
            # Premovement support lives in an external utils package not vendored
            # here; importing lazily keeps the default path dependency-free.
            from utils.premovement_distributions import (  # type: ignore[import-not-found]
                PREMOVEMENT_PRESETS,
                create_premovement_distribution,
            )

            dist_type = spawn_data["params"].get(
                "premovement_distribution", "gamma"
            )
            param_a = spawn_data["params"].get("premovement_param_a")
            param_b = spawn_data["params"].get("premovement_param_b")
            premovement_seed = spawn_data["params"].get("premovement_seed")

            # Use custom parameters if provided, otherwise use presets
            if param_a is not None and param_b is not None:
                dist_params = {"a": param_a, "b": param_b}
            else:
                dist_params = PREMOVEMENT_PRESETS.get(
                    dist_type, PREMOVEMENT_PRESETS["gamma"]
                )

            # Use distribution-specific seed or global seed
            if premovement_seed is None:
                premovement_seed = seed + spawn_data["index"] + 1000

            logger.info(
                f"Generating premovement times: {dist_type} with params {dist_params}, seed={premovement_seed}"
            )
            distribution = create_premovement_distribution(
                dist_type, dist_params, premovement_seed
            )
            agent_premovement_times = distribution.sample(len(positions))

            logger.info(
                f"Premovement times stats - Min: {agent_premovement_times.min():.2f}s, "
                f"Max: {agent_premovement_times.max():.2f}s, "
                f"Mean: {agent_premovement_times.mean():.2f}s"
            )
        # Sample per-agent radius and v0
        rng = np.random.RandomState(seed + spawn_data["index"])
        sampled_radii, sampled_v0s, sampled_profiles = (
            _sample_agent_values_with_profiles(
                spawn_data["params"], len(positions), rng
            )
        )

        # Build stage configs for DS navigation (only needed if throttled exits exist)
        stage_configs = {}
        if direct_steering_info:
            for sk, info in direct_steering_info.items():
                stage_configs[sk] = {
                    "polygon": info.get("polygon"),
                    "stage_type": info.get("stage_type", "exit"),
                    "waiting_time": float(info.get("waiting_time", 0.0)),
                    "waiting_time_distribution": info.get(
                        "waiting_time_distribution", "constant"
                    ),
                    "waiting_time_std": float(
                        info.get("waiting_time_std", 1.0)
                    ),
                    "enable_throughput_throttling": bool(
                        info.get("enable_throughput_throttling", False)
                    ),
                    "max_throughput": float(info.get("max_throughput", 1.0)),
                    "speed_factor": _normalize_speed_factor(
                        info.get("speed_factor", 1.0)
                    ),
                }

        # Checkpoints declared in the scenario but no journey to chain them
        # into — route through them in JSON-insertion order before the
        # nearest exit (jupedsim-scenarios#8). Only checkpoints that carry
        # behavior; inert ones are not waypoints (jupedsim-scenarios#76).
        # Read from stage_configs, not direct_steering_info, so the predicate
        # sees the same normalized values the runtime will act on.
        # Empty list → straight-to-exit behavior, preserved.
        ordered_checkpoint_ids = [
            cp_id
            for cp_id, cfg in stage_configs.items()
            if cfg.get("stage_type") == "checkpoint"
            and _checkpoint_carries_behavior(cfg)
        ]

        # Add agents with nearest exit assignment — all on global DS journey
        for idx, pos in enumerate(positions):
            nearest_exit_id = _find_nearest_exit(
                pos, exit_geometries=exit_geometries
            )
            path_choices, first_target_stage = _build_fallback_checkpoint_chain(
                ordered_checkpoint_ids, nearest_exit_id
            )

            agent_radius = float(sampled_radii[idx])
            agent_v0 = float(sampled_v0s[idx])

            # Modify agent parameters based on premovement
            agent_params_dict = {
                "radius": agent_radius,
                "v0": 0.0 if use_premovement else agent_v0,
                OVERRIDES_KEY: spawn_data["params"].get(OVERRIDES_KEY),
            }

            # Build DS wait info — chain through checkpoints (if any) then
            # exit. The target does not depend on the agent id, so the
            # agent is added steered to it.
            base_seed = seed + idx * 9973
            target_rng = np.random.RandomState(base_seed)
            target = _pick_initial_stage_target(
                stage_configs.get(first_target_stage, {}),
                target_rng,
                agent_radius,
                0.25,
            )
            agent_id = add_steered_agent(
                simulation,
                pos,
                create_agent_state(
                    model_type, agent_params_dict, global_parameters
                ),
                target,
            )
            all_positions.append(pos)
            agent_radii[agent_id] = agent_radius
            agent_profiles[agent_id] = sampled_profiles[idx]
            fallback_agent_wait_info[agent_id] = {
                "mode": "path",
                "path_choices": path_choices,
                "stage_configs": stage_configs,
                "current_origin": nearest_exit_id,
                "current_target_stage": first_target_stage,
                "target": target,
                "target_assigned": target is not None,
                "state": "to_target",
                "wait_until": None,
                "inside_since": None,
                "reach_penetration": 0.25,
                "reach_dwell_seconds": 0.2,
                "step_index": 0,
                "base_seed": base_seed,
            }

            # Store premovement time and desired speed for this agent
            if use_premovement and agent_premovement_times is not None:
                premovement_times[agent_id] = {
                    "premovement_time": float(agent_premovement_times[idx]),
                    "position": pos,
                    "desired_speed": agent_v0,
                    "activated": False,
                }

            agent_counter += 1

    # Prepare spawning info for flow spawning and premovement
    agent_counter_per_source = [0] * len(flow_distributions)

    spawning_info = {
        "has_flow_spawning": has_flow_spawning,
        "spawning_freqs_and_numbers": spawning_freqs_and_numbers,
        "starting_pos_per_source": starting_pos_per_source,
        "num_agents_per_source": num_agents_per_source,
        "agent_counter_per_source": agent_counter_per_source,
        "flow_distributions": flow_distributions,
        "model_type": model_type,
        "global_parameters": global_parameters,
        "stage_map": stage_map,
        "exit_geometries": exit_geometries,
        "exits": exits,
        "has_premovement": has_premovement,
        "premovement_times": premovement_times,
        "agent_wait_info": fallback_agent_wait_info,
        # Fallback path routes every agent to its nearest exit via direct
        # steering, so there are no v2 journeys to attribute.
        "agent_journeys": {},
        "agent_profiles": agent_profiles,
        "direct_steering_info": direct_steering_info,
        "global_ds_journey_id": global_ds_journey_id,
        "global_ds_stage_id": global_ds_stage_id,
    }

    logger.info(
        f"Added {len(all_positions)} agents using fallback logic (immediate), prepared {len(flow_distributions)} flow sources"
    )
    return (
        {
            "stage_map": stage_map,
            "journey_ids": {},
        },
        all_positions,
        agent_radii,
        spawning_info,
    )


def _find_nearest_exit(
    position: tuple,
    stage_map: dict | None = None,
    exits: list | None = None,
    exit_geometries: dict | None = None,
):
    """Find the key of the nearest exit to the given position."""

    point = Point(position)
    min_distance = float("inf")
    nearest_stage_id = None

    if exit_geometries:
        for stage_id, exit_geom in exit_geometries.items():
            distance = point.distance(exit_geom)
            if distance < min_distance:
                min_distance = distance
                nearest_stage_id = stage_id
        if nearest_stage_id is not None:
            return nearest_stage_id

    if stage_map and exits:
        preferred_stage_ids = [
            stage_id
            for stage_key, stage_id in stage_map.items()
            if isinstance(stage_key, str) and stage_key.startswith("jps-exits_")
        ]
        if not preferred_stage_ids:
            preferred_stage_ids = [
                stage_id
                for stage_key, stage_id in stage_map.items()
                if isinstance(stage_key, str) and "exit" in stage_key.lower()
            ]
        if not preferred_stage_ids and len(stage_map) == len(exits):
            preferred_stage_ids = list(stage_map.values())
        if not preferred_stage_ids:
            preferred_stage_ids = list(stage_map.values())[: len(exits)]

        for stage_id, exit_geom in zip(
            preferred_stage_ids, exits, strict=False
        ):
            if stage_id == -1:
                continue
            distance = point.distance(exit_geom)

            if distance < min_distance:
                min_distance = distance
                nearest_stage_id = stage_id
        if nearest_stage_id is not None:
            return nearest_stage_id

    raise ValueError("No exits available for nearest-exit assignment")


def _clip_exit_to_walkable(exit_polygon, walkable_polygon):
    """Return exit ∩ walkable as a Polygon — the absorbing region.

    Direct-steering targets are sampled inside the exit polygon and assigned
    via agent.target. JuPedSim rejects targets outside the walkable area
    with "Point ... is outside of accessible area" on iterate(0). Clipping
    to the walkable area keeps samples inside while preserving the
    open-street pattern of drawing exits past the boundary. Falls back to
    raising rather than returning the raw polygon — silent fallback would
    just reintroduce the bug.
    """
    try:
        clipped = exit_polygon.intersection(walkable_polygon)
    except Exception as exc:
        raise ValueError(
            f"Failed to clip exit polygon to walkable area: {exc}"
        ) from exc

    if clipped.is_empty:
        raise ValueError("Exit polygon does not overlap the walkable area")

    geom_type = clipped.geom_type
    if geom_type in ("Polygon", "MultiPolygon"):
        polygon_like = clipped
    elif geom_type == "GeometryCollection":
        polys = [
            g
            for g in clipped.geoms
            if g.geom_type in ("Polygon", "MultiPolygon")
        ]
        if not polys:
            raise ValueError(
                "Exit polygon overlaps the walkable area only along an edge "
                "(zero-area absorbing region)"
            )
        polygon_like = (
            polys[0] if len(polys) == 1 else max(polys, key=lambda g: g.area)
        )
    else:
        raise ValueError(f"Unexpected clipped geometry type: {geom_type}")

    if polygon_like.area <= 0:
        raise ValueError(
            "Exit polygon overlaps the walkable area with zero area"
        )
    return polygon_like


def _random_point_in_polygon(polygon, rng, min_clearance: float = 0.2):
    """Generate a random point inside a polygon, preferring interior clearance."""

    candidate_polygon = polygon
    if min_clearance > 0:
        try:
            inner_polygon = polygon.buffer(-float(min_clearance))
            if not inner_polygon.is_empty:
                if hasattr(inner_polygon, "geoms"):
                    candidate_polygon = max(
                        inner_polygon.geoms, key=lambda geom: geom.area
                    )
                else:
                    candidate_polygon = inner_polygon
        except Exception:
            candidate_polygon = polygon

    minx, miny, maxx, maxy = candidate_polygon.bounds
    for _ in range(1000):
        x = rng.uniform(minx, maxx)
        y = rng.uniform(miny, maxy)
        if candidate_polygon.contains(Point(x, y)):
            return (x, y)

    # Fallback to the original polygon when inner buffering was too restrictive.
    if candidate_polygon is not polygon:
        minx, miny, maxx, maxy = polygon.bounds
        for _ in range(1000):
            x = rng.uniform(minx, maxx)
            y = rng.uniform(miny, maxy)
            if polygon.contains(Point(x, y)):
                return (x, y)

    c = candidate_polygon.representative_point()
    return (c.x, c.y)


def _add_stages(
    simulation: jps.Simulation, data: dict[str, Any], walkable_area=None
) -> tuple[dict[str, int], dict[str, dict]]:
    """Add checkpoints and exits. Returns (stage_map, direct_steering_info)."""
    stage_map = {}
    direct_steering_info = {}

    # Parse checkpoints (with backward compat for waiting_polygons key)
    checkpoint_data = data.get("checkpoints", {}) or data.get(
        "waiting_polygons", {}
    )
    for cp_id, cp_data in checkpoint_data.items():
        coordinates = cp_data.get("coordinates", [])
        if not coordinates:
            continue
        waiting_time, enable_throttling, speed_factor = (
            _normalize_checkpoint_mode(
                cp_data.get("waiting_time", 0),
                cp_data.get("enable_throughput_throttling", False),
                cp_data.get("speed_factor", 1.0),
            )
        )
        from shapely.geometry import Polygon as ShapelyPolygon

        polygon = ShapelyPolygon(coordinates)
        ds_stage = _new_stage_id()
        direct_steering_info[cp_id] = {
            "polygon": polygon,
            "waiting_time": waiting_time,
            "waiting_time_distribution": cp_data.get(
                "waiting_time_distribution", "constant"
            ),
            "waiting_time_std": cp_data.get("waiting_time_std", 1.0),
            "speed_factor": speed_factor,
            "ds_stage_id": ds_stage,
            "enable_throughput_throttling": enable_throttling,
            "max_throughput": cp_data.get("max_throughput", 1.0),
        }
        stage_map[cp_id] = ds_stage
        logger.info(
            f"Added DirectSteeringStage for checkpoint {cp_id}: time={cp_data.get('waiting_time', 0)}s"
        )
    # Zones are geometry modifiers and intentionally omitted from stage_map.
    for zone_id, zone_data in data.get("zones", {}).items():
        coordinates = zone_data.get("coordinates", [])
        if not coordinates:
            continue
        from shapely.geometry import Polygon as ShapelyPolygon

        polygon = ShapelyPolygon(coordinates)
        direct_steering_info[zone_id] = {
            "polygon": polygon,
            "waiting_time": 0.0,
            "waiting_time_distribution": "constant",
            "waiting_time_std": 0.0,
            "speed_factor": _normalize_speed_factor(
                zone_data.get("speed_factor", 1.0)
            ),
            "enable_throughput_throttling": False,
            "max_throughput": 0.0,
            "stage_type": "zone",
        }

    for exit_id, exit_data in data.get("exits", {}).items():
        coordinates = exit_data.get("coordinates", [])
        if not coordinates:
            continue
        from shapely.geometry import Polygon as ShapelyPolygon

        exit_polygon = ShapelyPolygon(coordinates)
        enable_throttling = _normalize_bool(
            exit_data.get("enable_throughput_throttling", False)
        )

        ds_stage = _new_stage_id()
        stage_map[exit_id] = ds_stage

        # Direct-steering targets are sampled inside this polygon and assigned
        # to agents via agent.target. Exits crossing the walkable boundary
        # (open-street pattern) would yield targets outside the accessible
        # area; clip to exit ∩ walkable so samples stay inside.
        steering_polygon = (
            _clip_exit_to_walkable(exit_polygon, walkable_area.polygon)
            if walkable_area is not None
            else exit_polygon
        )

        # Always include exits in direct_steering_info so DS-routed agents
        # (e.g. coming from a checkpoint) can navigate to and be removed at exits.
        direct_steering_info[exit_id] = {
            "polygon": steering_polygon,
            "waiting_time": 0.0,
            "waiting_time_distribution": "constant",
            "waiting_time_std": 0.0,
            "speed_factor": 1.0,
            "ds_stage_id": ds_stage,
            "enable_throughput_throttling": enable_throttling,
            "max_throughput": float(exit_data.get("max_throughput", 0.0)),
            "stage_type": "exit",
        }

    for dist_id in data.get("distributions", {}):
        # Distributions don't need to be added as stages in JuPedSim,
        # but we need them in stage_map for journey creation
        stage_map[dist_id] = -1

    return stage_map, direct_steering_info


def _process_distributions(
    data: dict[str, Any],
) -> tuple[dict[str, list[list[float]]], dict[str, dict[str, Any]]]:
    """Process distribution geometries from JSON."""
    dist_geom = {}
    dist_params = {}

    for dist_id, dist_data in data.get("distributions", {}).items():
        dist_geom[dist_id] = dist_data["coordinates"]

        params = dist_data.get("parameters", {})
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except json.JSONDecodeError:
                params = {"number": 10, "radius": 0.2, "v0": 1.2}
        elif not isinstance(params, dict):
            params = {"number": 10, "radius": 0.2, "v0": 1.2}

        dist_params[dist_id] = {
            "number": params.get("number", 10),
            "radius": params.get("radius", 0.2),
            # Canonical desired_speed* first; legacy v0* fallback (#73).
            "v0": _speed_param(params, "desired_speed", "v0", 1.2),
            "use_flow_spawning": params.get("use_flow_spawning", False),
            "flow_start_time": params.get("flow_start_time", 0),
            "flow_end_time": params.get("flow_end_time", 10),
            "strict_spawning": params.get("strict_spawning", False),
            "use_premovement": params.get("use_premovement", False),
            "premovement_distribution": params.get(
                "premovement_distribution", "gamma"
            ),
            "premovement_param_a": params.get("premovement_param_a", None),
            "premovement_param_b": params.get("premovement_param_b", None),
            "premovement_seed": params.get("premovement_seed", None),
            "radius_distribution": params.get(
                "radius_distribution", "constant"
            ),
            "radius_std": params.get("radius_std", None),
            "v0_distribution": _speed_param(
                params,
                "desired_speed_distribution",
                "v0_distribution",
                "constant",
            ),
            "v0_std": _speed_param(params, "desired_speed_std", "v0_std", None),
            "distribution_mode": params.get("distribution_mode", "by_number"),
            "percentage": params.get("percentage", None),
            OVERRIDES_KEY: params.get(OVERRIDES_KEY),
            GROUPS_KEY: params.get(GROUPS_KEY),
        }

        logger.debug(f"Distribution {dist_id} RAW params from JSON: {params}")
        logger.debug(
            f"Distribution {dist_id} processed params: {dist_params[dist_id]}"
        )
    return dist_geom, dist_params


def _is_routing_split_node(stage_key: Any) -> bool:
    """Routing split nodes are checkpoints (with backward compat for waypoints/waiting_polygons)."""
    return isinstance(stage_key, str) and (
        stage_key.startswith("jps-checkpoints_")
        or stage_key.startswith("jps-waypoints_")
        or stage_key.startswith("jps-waiting_polygons_")
    )


def _create_journeys_v2(
    simulation: jps.Simulation,
    data: dict[str, Any],
    stage_map: dict[str, int],
) -> dict[str, Any]:
    """Build JuPedSim journeys from the Journey Definition v2 model (#376).

    Each entry in ``data["journeys_v2"]`` becomes exactly one JuPedSim
    journey whose stages are the entries in ``sequence`` (refs to
    checkpoint / exit ids that already exist in ``stage_map``). Per-start-
    area weights live on each distribution's ``journey_weights`` array;
    we copy the journey's variant descriptor into ``journeys_per_distribution``
    once per (distribution × journey) pair, with the normalised percentage.

    This returns the same shape as ``_create_journeys_with_percentages`` so
    the downstream agent spawner (``_add_agents``) is unchanged.
    """
    journeys_v2 = data.get("journeys_v2") or []
    variants_by_v2_id: dict[str, dict[str, Any]] = {}

    # Every checkpoint and exit is a direct-steering target (see
    # _add_stages); the journey id is only a key, and the sequence drives
    # the agent via direct steering at runtime (build_agent_path_state
    # walks variant_data["stages"]).
    for j in journeys_v2:
        seq = [k for k in (j.get("sequence") or []) if k in stage_map]
        if not seq:
            continue
        jps_journey_id = _new_journey_id()
        variants_by_v2_id[j["id"]] = {
            "id": jps_journey_id,
            # Full sequence — build_agent_path_state reads this to chain
            # the DS waypoints/exits in order at runtime.
            "stages": list(seq),
            "actual_stages": list(seq),
            "entry_stages": [seq[0]],
            "percentage": 0.0,
            "variant_name": f"v2_{j['id']}",
        }

    journeys_per_distribution: dict[str, list[dict[str, Any]]] = defaultdict(
        list
    )
    for dist_key, dist_data in (data.get("distributions") or {}).items():
        weights = dist_data.get("journey_weights") or []
        total = sum(float(w.get("weight", 0)) for w in weights)
        if total <= 0:
            continue
        for w in weights:
            base = variants_by_v2_id.get(w.get("journey_id"))
            if not base:
                continue
            # build_agent_path_state expects variant.stages to start with the
            # distribution key — it uses that as the start_origin and the
            # NEXT element becomes the agent's first runtime target. Without
            # the prefix the first stage of the sequence becomes the origin
            # and the agent skips straight to the second element. Prepend
            # dist_key per-copy so each (dist × journey) pair routes
            # through the journey's first stage instead of skipping it.
            variant_copy = dict(base)
            variant_copy["stages"] = [dist_key] + list(base["actual_stages"])
            variant_copy["percentage"] = (
                float(w.get("weight", 0)) / total
            ) * 100.0
            journeys_per_distribution[dist_key].append(
                {
                    "original_journey_id": w.get("journey_id"),
                    "variant_data": variant_copy,
                }
            )

    journey_ids = {jid: v["id"] for jid, v in variants_by_v2_id.items()}
    journey_variants = {jid: [v] for jid, v in variants_by_v2_id.items()}

    return {
        "journey_ids": journey_ids,
        "journey_variants": journey_variants,
        "journey_endpoints": {},
        "journeys_per_distribution": journeys_per_distribution,
        "waypoint_routing": {},
    }


def _add_agents(
    simulation: jps.Simulation,
    data: dict[str, Any],
    stage_map: dict[str, int],
    dist_geom: dict[str, list[list[float]]],
    dist_params: dict[str, dict[str, Any]],
    journey_data: dict[str, Any],
    walkable_area: Any,
    seed: int,
    model_type: str = "CollisionFreeSpeedModel",
    global_parameters=None,
    direct_steering_info=None,
    global_ds_journey_id=None,
    global_ds_stage_id=None,
) -> tuple[list[tuple[float, float]], dict[int, float], dict[str, Any]]:
    """Add agents to the simulation based on distributions and journeys."""
    journeys_per_distribution = journey_data["journeys_per_distribution"]

    np.random.seed(seed)
    all_positions = []
    agent_radii = {}
    current_agent_id = 0
    agent_wait_info = {}
    # agent_id -> original v2 journey id it was assigned at spawn (the weighted
    # draw across a distribution's journey_weights), or None for nearest-exit
    # direct-steering agents that have no v2 journey. Recorded here because the
    # trajectory only stores positions, so the per-agent journey is otherwise
    # unrecoverable downstream (dot coloring, journey-aware counts).
    agent_journeys: dict[int, str | None] = {}
    # agent_id -> population profile id it was sampled from, or None for areas
    # without a population mix (playback colours agents by group).
    agent_profiles: dict[int, str | None] = {}

    # Build exit_geometries keyed by exit_id for nearest-exit lookup
    exit_geometries = {}
    for exit_id, exit_data in data.get("exits", {}).items():
        if "coordinates" in exit_data:
            exit_geometries[exit_id] = Polygon(exit_data["coordinates"])

    spawning_freqs_and_numbers = []
    starting_pos_per_source = []
    num_agents_per_source = []
    flow_distributions: list[dict[str, Any]] = []
    has_flow_spawning = False

    # Process distributions to separate flow vs immediate spawning
    immediate_spawn_distributions = {}
    journeys_per_distribution = journey_data["journeys_per_distribution"]

    for dist_key, polygon in dist_geom.items():
        logger.debug(f"Processing distribution with dist_key = '{dist_key}'")
        logger.debug(
            f"Available journeys_per_distribution keys = {list(journeys_per_distribution.keys())}"
        )
        params = dist_params[dist_key]
        dist_mode, requested_n_agents = _get_distribution_mode_and_count(params)
        use_flow_spawning = params.get("use_flow_spawning", False)

        if dist_mode == "by_number" and requested_n_agents <= 0:
            continue

        try:
            polygon_obj = Polygon(polygon)
            dist_area = shapely.intersection(polygon_obj, walkable_area.polygon)

            if dist_area.is_empty:
                logger.warning(
                    f"Distribution {dist_key} is outside walkable area"
                )
                continue

            # dist_key already matches journey mapping keys (e.g. jps-distributions_0).
            distribution_journeys = journeys_per_distribution.get(dist_key, [])
            logger.debug(
                f"dist_key = '{dist_key}', found {len(distribution_journeys)} distribution_journeys"
            )
            if use_flow_spawning:
                has_flow_spawning = True

                max_radius = _get_max_agent_radius(params)
                max_capacity = _estimate_max_capacity(dist_area, max_radius)

                # Flow spawning: agents spawn over time so the full requested
                # count is valid even if it exceeds simultaneous capacity.
                if dist_mode == "by_number":
                    n_agents = requested_n_agents
                else:  # by_percentage
                    percentage = _get_distribution_percentage(params)
                    n_agents = max(1, int(max_capacity * percentage / 100))

                if n_agents <= 0:
                    logger.warning(f"No agents fit in distribution {dist_key}")
                    continue

                # Get flow parameters
                flow_start_time = max(0, params.get("flow_start_time", 0))
                flow_end_time = max(
                    flow_start_time + 0.1, params.get("flow_end_time", 10)
                )
                flow_duration = flow_end_time - flow_start_time

                # Validate flow rate does not exceed area capacity
                flow_rate = n_agents / flow_duration
                if flow_rate > max_capacity:
                    raise ValueError(
                        f"Distribution '{dist_key}': flow rate of {flow_rate:.1f} agents/s "
                        f"exceeds area capacity of {max_capacity} agents. "
                        f"Reduce the number of agents ({n_agents}) or increase "
                        f"the flow duration ({flow_duration:.1f}s)."
                    )

                params["number"] = n_agents

                frequency = flow_duration / n_agents  # seconds between spawns
                agents_per_spawn = 1  # spawn 1 agent at a time for smooth flow

                spawning_freqs_and_numbers.append([frequency, agents_per_spawn])
                num_agents_per_source.append(n_agents)

                # Why: jps.distribute_* circle-disjointness contract.
                positions = _distribute_positions_until_filled(
                    spawn_area=dist_area,
                    distance_to_agents=2 * max_radius,
                    distance_to_polygon=max_radius,
                    seed=seed + zlib.crc32(dist_key.encode()),
                )
                starting_pos_per_source.append(positions)

                # Store distribution info for flow spawning
                flow_distributions.append(
                    {
                        "dist_key": dist_key,
                        "source_id": len(flow_distributions),
                        "params": params,
                        "start_time": flow_start_time,
                        "end_time": flow_end_time,
                        "journey_info": distribution_journeys,
                    }
                )

                logger.info(
                    f"Flow spawning: {dist_key} - {n_agents} agents over {flow_duration}s (freq: {frequency:.2f}s, rate: {1 / frequency:.2f} agents/s)"
                )
            else:
                # Store for immediate spawning
                immediate_spawn_distributions[dist_key] = {
                    "polygon": polygon,
                    "params": params,
                    "area": dist_area,
                    "distribution_journeys": distribution_journeys,
                }

        except Exception as e:
            logger.warning(f"Error processing distribution {dist_key}: {e}")
            continue

    agent_counter_per_source = [0] * len(flow_distributions)

    # Initialize premovement tracking
    premovement_times = {}
    has_premovement = False

    # Handle immediate spawning distributions (existing logic)
    for dist_key, spawn_data in immediate_spawn_distributions.items():
        try:
            params = spawn_data["params"]
            max_radius = _get_max_agent_radius(spawn_data["params"])
            max_capacity = _estimate_max_capacity(
                spawn_data["area"], max_radius
            )
            dist_mode, requested_count = _get_distribution_mode_and_count(
                spawn_data["params"]
            )
            if dist_mode == "by_percentage":
                percentage = _get_distribution_percentage(spawn_data["params"])
                requested_count = max(1, int(max_capacity * percentage / 100))
            _require_static_capacity(
                dist_key, spawn_data["area"], params, requested_count
            )
            # Preserve legacy deterministic placement for single-region start areas.
            positions = _place_by_number(
                spawn_data["area"], params, requested_count, seed
            )

            all_positions.extend(positions)

            distribution_journeys = spawn_data["distribution_journeys"]

            # Check if this distribution uses premovement
            use_premovement = params.get("use_premovement", False)

            # Generate premovement times if enabled
            agent_premovement_times = None
            if use_premovement:
                has_premovement = True
                from utils.premovement_distributions import (  # type: ignore[import-not-found]
                    PREMOVEMENT_PRESETS,
                    create_premovement_distribution,
                )

                dist_type = params.get("premovement_distribution", "gamma")
                param_a = params.get("premovement_param_a")
                param_b = params.get("premovement_param_b")
                premovement_seed = params.get("premovement_seed")

                # Use custom parameters if provided, otherwise use presets
                if param_a is not None and param_b is not None:
                    dist_params = {"a": param_a, "b": param_b}
                else:
                    dist_params = PREMOVEMENT_PRESETS.get(
                        dist_type, PREMOVEMENT_PRESETS["gamma"]
                    )

                # Use distribution-specific seed or global seed
                if premovement_seed is None:
                    premovement_seed = seed + 1000

                logger.info(
                    f"Generating premovement times for {dist_key}: {dist_type} with params {dist_params}, seed={premovement_seed}"
                )
                distribution = create_premovement_distribution(
                    dist_type, dist_params, premovement_seed
                )
                agent_premovement_times = distribution.sample(len(positions))

                logger.info(
                    f"Premovement times stats - Min: {agent_premovement_times.min():.2f}s, "
                    f"Max: {agent_premovement_times.max():.2f}s, "
                    f"Mean: {agent_premovement_times.mean():.2f}s"
                )
            # Sample per-agent radius and v0
            rng = np.random.RandomState(
                seed + zlib.crc32(dist_key.encode()) % (2**31)
            )
            sampled_radii, sampled_v0s, sampled_profiles = (
                _sample_agent_values_with_profiles(params, len(positions), rng)
            )

            if distribution_journeys:
                logger.info(
                    f"Distribution {dist_key} has {len(distribution_journeys)} journey variants"
                )
                variant_weights, total_weight = _normalize_variant_weights(
                    distribution_journeys
                )

                # Calculate agent distribution using proportional allocation
                agent_assignments = []
                remaining_agents = len(positions)

                for i, variant_info in enumerate(distribution_journeys):
                    variant_data = variant_info["variant_data"]
                    variant_weight = (
                        variant_weights[i] if i < len(variant_weights) else 0.0
                    )

                    if i == len(distribution_journeys) - 1:
                        # Last variant gets all remaining agents to ensure exact total
                        variant_agents = remaining_agents
                    else:
                        # Calculate proportional assignment (rounded)
                        variant_agents = round(
                            (len(positions) * variant_weight) / total_weight
                        )
                        # Ensure we don't exceed remaining agents
                        variant_agents = min(variant_agents, remaining_agents)

                    if variant_agents > 0:
                        agent_assignments.append((variant_info, variant_agents))
                        remaining_agents -= variant_agents

                    logger.info(
                        f"Variant {variant_data['variant_name']}: {variant_agents} agents "
                        f"(weight={variant_weight}, total={total_weight})"
                    )
                # Verify we're using all agents
                total_assigned = sum(
                    assignment[1] for assignment in agent_assignments
                )
                logger.info(
                    f"Total agents assigned: {total_assigned}/{len(positions)}"
                )

                agent_index = 0
                for variant_info, variant_agents in agent_assignments:
                    variant_data = variant_info["variant_data"]
                    journey_key = variant_info.get("original_journey_id")

                    # Entry stage comes from the pre-segmented journey (never mixed DS + regular stages).
                    entry_stages = variant_data.get("entry_stages", [])
                    start_stage_key = next(
                        (
                            stage
                            for stage in entry_stages
                            if stage in stage_map and stage_map[stage] != -1
                        ),
                        None,
                    )

                    if start_stage_key:
                        for _ in range(variant_agents):
                            if agent_index < len(positions):
                                pos = positions[agent_index]
                                agent_radius = float(sampled_radii[agent_index])
                                agent_v0 = float(sampled_v0s[agent_index])

                                # Use v0=0 if premovement is enabled, otherwise use sampled v0
                                actual_v0 = 0.0 if use_premovement else agent_v0
                                # Record path-based direct steering state.
                                # Use agent_index (not JuPedSim agent_id) for seeding
                                # to ensure determinism across runs in the same process.
                                # It needs no agent id, so the agent is added
                                # steered to its first target.
                                path_state = None
                                if direct_steering_info:
                                    path_state = build_agent_path_state(
                                        variant_data=variant_data,
                                        journey_key=journey_key,
                                        transitions=[],
                                        direct_steering_info=direct_steering_info,
                                        waypoint_routing={},
                                        seed=seed,
                                        agent_id=agent_index,
                                        agent_radius=agent_radius,
                                    )
                                first_target = None
                                if path_state and (
                                    path_state.get("target") is not None
                                ):
                                    first_target = path_state["target"]
                                    path_state["target_assigned"] = True

                                agent_id = add_steered_agent(
                                    simulation,
                                    pos,
                                    create_agent_state(
                                        model_type,
                                        {
                                            "v0": actual_v0,
                                            "radius": agent_radius,
                                            OVERRIDES_KEY: params.get(
                                                OVERRIDES_KEY
                                            ),
                                        },
                                        global_parameters,
                                    ),
                                    first_target,
                                )
                                if path_state:
                                    agent_wait_info[agent_id] = path_state
                                agent_radii[agent_id] = agent_radius
                                agent_profiles[agent_id] = sampled_profiles[
                                    agent_index
                                ]
                                # journey_key is the original v2 journey id;
                                # the agent itself is steered directly.
                                agent_journeys[agent_id] = journey_key

                                # Store premovement time if enabled
                                if (
                                    use_premovement
                                    and agent_premovement_times is not None
                                ):
                                    premovement_times[agent_id] = {
                                        "premovement_time": float(
                                            agent_premovement_times[agent_index]
                                        ),
                                        "position": pos,
                                        "desired_speed": agent_v0,
                                        "activated": False,
                                    }

                                agent_index += 1
                                current_agent_id += 1
            else:
                # No journey variants — spawn on global DS journey, build DS wait info
                logger.info(
                    f"Distribution {dist_key} has no journey variants - using DS nearest exit"
                )
                # Build stage configs for DS navigation
                ds_info = direct_steering_info or {}
                stage_configs = {}
                for sk, info in ds_info.items():
                    sf = float(info.get("speed_factor", 1.0))
                    stage_configs[sk] = {
                        "polygon": info.get("polygon"),
                        "stage_type": info.get("stage_type", "exit"),
                        "waiting_time": float(info.get("waiting_time", 0.0)),
                        "waiting_time_distribution": info.get(
                            "waiting_time_distribution", "constant"
                        ),
                        "waiting_time_std": float(
                            info.get("waiting_time_std", 1.0)
                        ),
                        "enable_throughput_throttling": bool(
                            info.get("enable_throughput_throttling", False)
                        ),
                        "max_throughput": float(
                            info.get("max_throughput", 1.0)
                        ),
                        "speed_factor": max(0.0, min(sf, 1.0)),
                    }

                # Journey-less distributions on the journeys_v2 path go
                # straight to the nearest exit — no checkpoint chaining.
                # _add_stages does not stamp stage_type on checkpoints, so a
                # checkpoint filter here can never match; chaining is done
                # only by _initialize_with_fallback (jupedsim-scenarios#79).
                for idx, pos in enumerate(positions):
                    nearest_exit_id = _find_nearest_exit(
                        pos, exit_geometries=exit_geometries
                    )
                    path_choices: dict[str, list[tuple[str, float]]] = {}
                    first_target_stage = nearest_exit_id

                    agent_radius = float(sampled_radii[idx])
                    agent_v0 = float(sampled_v0s[idx])

                    agent_params_dict = {
                        "radius": agent_radius,
                        "v0": 0.0 if use_premovement else agent_v0,
                        OVERRIDES_KEY: params.get(OVERRIDES_KEY),
                    }

                    # Build DS wait info — straight to the nearest exit. The
                    # target does not depend on the agent id, so the agent
                    # is added steered to it.
                    base_seed = seed + current_agent_id * 9973
                    target_rng = np.random.RandomState(base_seed)
                    target = _pick_initial_stage_target(
                        stage_configs.get(first_target_stage, {}),
                        target_rng,
                        agent_radius,
                        0.25,
                    )
                    agent_id = add_steered_agent(
                        simulation,
                        pos,
                        create_agent_state(
                            model_type, agent_params_dict, global_parameters
                        ),
                        target,
                    )
                    agent_radii[agent_id] = agent_radius
                    agent_profiles[agent_id] = sampled_profiles[idx]
                    # Nearest-exit direct steering: no v2 journey to attribute.
                    agent_journeys[agent_id] = None

                    agent_wait_info[agent_id] = {
                        "mode": "path",
                        "path_choices": path_choices,
                        "stage_configs": stage_configs,
                        "current_origin": nearest_exit_id,
                        "current_target_stage": first_target_stage,
                        "target": target,
                        "target_assigned": target is not None,
                        "state": "to_target",
                        "wait_until": None,
                        "inside_since": None,
                        "reach_penetration": 0.25,
                        "reach_dwell_seconds": 0.2,
                        "step_index": 0,
                        "base_seed": base_seed,
                    }

                    # Store premovement time if enabled
                    if use_premovement and agent_premovement_times is not None:
                        premovement_times[agent_id] = {
                            "premovement_time": float(
                                agent_premovement_times[idx]
                            ),
                            "position": pos,
                            "desired_speed": agent_v0,
                            "activated": False,
                        }
                    current_agent_id += 1

        except Exception as e:
            error_msg = (
                f"CRITICAL: Failed to place agents in distribution '{dist_key}'. "
                f"Error: {str(e)}. This usually means the spawn area is too small or crowded. "
                f"Consider: 1) Making the distribution area larger, 2) Reducing the number of agents, "
                f"3) Increasing distance between agents, or 4) Checking for obstacles in the area."
            )
            logger.error(f"{error_msg}")
            raise Exception(error_msg)

    spawning_info = {
        "has_flow_spawning": has_flow_spawning,
        "spawning_freqs_and_numbers": spawning_freqs_and_numbers,
        "starting_pos_per_source": starting_pos_per_source,
        "num_agents_per_source": num_agents_per_source,
        "agent_counter_per_source": agent_counter_per_source,
        "flow_distributions": flow_distributions,
        "model_type": model_type,
        "global_parameters": global_parameters,
        "stage_map": stage_map,
        "exit_geometries": exit_geometries,
        "has_premovement": has_premovement,
        "premovement_times": premovement_times,
        "agent_wait_info": agent_wait_info,
        "agent_journeys": agent_journeys,
        "agent_profiles": agent_profiles,
        "transitions": [],
        "waypoint_routing": {},
        "global_ds_journey_id": global_ds_journey_id,
        "global_ds_stage_id": global_ds_stage_id,
    }

    return all_positions, agent_radii, spawning_info


# ---------------------------------------------------------------------------
# Public aliases
# ---------------------------------------------------------------------------
# These helpers were defined with a leading underscore back when this code
# lived inside the web app and the underscore meant "module-private". After
# the extraction (jupedsim-scenarios#3) the same helpers are imported across
# a package boundary by `Web-Based-Jupedsim/backend/services/simulation_service.py`
# and several of its tests. The underscored names stay (so internal callers
# don't churn) but these aliases give consumers a stable, conventionally
# public surface. See jupedsim-scenarios#4.
random_point_in_polygon = _random_point_in_polygon
find_nearest_exit = _find_nearest_exit
sample_agent_values = _sample_agent_values
clip_exit_to_walkable = _clip_exit_to_walkable
