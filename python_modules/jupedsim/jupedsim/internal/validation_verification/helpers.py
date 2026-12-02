# SPDX-License-Identifier: LGPL-3.0-or-later
"""Internal: shared helpers of the V+V notebooks. No API guarantees.

Ported from ``tests/vv/vv_helpers.py`` of jupedsim-web-community
(7e7bd6f), plus the helpers its test files define and two or more rows
share (``segment_speed``, ``trajectory``, ``agent_radius``,
``room1_clearance_time``; ``_``-prefixed in the source). The measurement
logic is unchanged. Scenarios run through
:mod:`jupedsim.internal.scenarios`; pandas and pedpy are imported on first
use and raise an ``ImportError`` naming ``jupedsim[vv]`` when missing.
"""

from __future__ import annotations

import copy
import importlib.resources
import itertools
import json
import pathlib
import tempfile
from typing import TYPE_CHECKING, Any

import numpy as np
from jupedsim.internal.scenarios import Scenario, load_scenario, run_scenario
from jupedsim.internal.scenarios._deps import require
from jupedsim.internal.scenarios.simulation_init import (
    MODEL_CLASSES,
    state_class,
)
from jupedsim.internal.validation_verification._exit_steering import (
    ExitSteeringSimulation,
)

if TYPE_CHECKING:
    import pedpy
    import shapely

DEFAULT_SEED = 42


def scenario_path(std: str, name: str) -> pathlib.Path:
    """Path of a packaged V+V scenario file.

    Args:
        std: Standard, e.g. ``"iso"``, ``"nist"``, ``"rimea"``.
        name: File name without ``.json``, e.g. ``"iso-02-corridor"``.

    Returns:
        Path of ``jupedsim/validation_verification/scenarios/<std>/<name>.json``.

    Raises:
        ValueError: ``std`` or ``name`` is not a plain name, or ``name``
            ends in ``.json``.
        FileNotFoundError: no such scenario file.
    """
    for part in (std, name):
        if not part or "/" in part or "\\" in part or part.startswith("."):
            raise ValueError(f"expected a plain name, got {part!r}")
    if name.endswith(".json"):
        raise ValueError(f"give the scenario name without .json: {name!r}")
    root = pathlib.Path(
        str(
            importlib.resources.files("jupedsim.validation_verification")
            / "scenarios"
        )
    )
    path = root / std / f"{name}.json"
    if not path.is_file():
        known = sorted(p.stem for p in (root / std).glob("*.json"))
        raise FileNotFoundError(
            f"no V+V scenario {std}/{name}; known in {std!r}: {known}"
        )
    return path


def scenario_from_raw(
    raw: dict[str, Any],
    walkable_area_wkt: str,
    *,
    source_path: str | None = None,
) -> Scenario:
    """Load a scenario from a raw scenario dict and its walkable area.

    The replacement of the 1.4 directory pair (``config.json`` +
    ``geometry.wkt``): the pair is written as one self-contained JSON file
    and read with :func:`~jupedsim.internal.scenarios.load_scenario`, so
    the result is the same as loading such a file. ``raw`` is not changed.

    Args:
        raw: Scenario dict as the scenario builders return it.
        walkable_area_wkt: Walkable area as WKT.
        source_path: Label shown as the scenario's source; ``None`` for an
            in-memory scenario.

    Returns:
        The loaded scenario.
    """
    data = {**raw, "walkable_area_wkt": walkable_area_wkt.strip()}
    with tempfile.TemporaryDirectory() as scenario_dir:
        path = pathlib.Path(scenario_dir) / "scenario.json"
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        scenario = load_scenario(path)
    scenario.source_path = source_path
    return scenario


def run_vv_scenario(
    walkable_area_wkt: str,
    exits: dict,
    distributions: dict,
    model_type: str = "CollisionFreeSpeedModel",
    max_simulation_time: float = 300.0,
    seed: int = DEFAULT_SEED,
    checkpoints: dict | None = None,
    journeys_v2: list | None = None,
    model_params: dict | None = None,
) -> tuple[dict, pedpy.TrajectoryData]:
    """Run a V&V scenario and return (metrics, trajectory).

    ``model_type`` is a 1.4 model name; the runner maps it to the current
    class (``MODEL_CLASSES``). The trajectory is ``None`` if it cannot be
    read.

    Distribution keys must start with ``jps-distributions_``: the runner
    routes only those; agents of other distributions are placed but never
    move (as in the source runner).

    Raises:
        ImportError: pedpy or pandas is not installed.
        ValueError: no exit, or default journeys requested for
            distributions that already carry ``journey_weights``.
    """
    require("pedpy")
    require("pandas")

    # Default route assignment: pair each distribution with one exit
    # (round-robin if there are more distributions than exits) via a
    # dedicated journey. Callers can override by passing `journeys_v2`
    # together with per-distribution `journey_weights` directly.
    if journeys_v2 is None:
        if not exits:
            raise ValueError(
                "At least one exit is required to build default journeys"
            )
        # If a caller pre-populated journey_weights on any distribution but
        # didn't pass journeys_v2, the intent is ambiguous: appending the
        # defaults would silently route agents through multiple journeys at
        # once. Reject the input so the test fails loudly instead of
        # producing nondeterministic results.
        conflicting = [
            dk for dk, dv in distributions.items() if dv.get("journey_weights")
        ]
        if conflicting:
            raise ValueError(
                "run_vv_scenario was asked to build default journeys, but these "
                f"distributions already carry journey_weights: {conflicting}. "
                "Pass journeys_v2 explicitly when overriding the default routing."
            )

        dist_keys = list(distributions.keys())
        exit_keys = list(exits.keys())
        journeys_v2 = []
        # Build a fresh distributions dict so journey_weights only ever lives
        # on the copies we own — the caller's input dicts stay untouched.
        distributions = {k: copy.deepcopy(v) for k, v in distributions.items()}
        for i, dk in enumerate(dist_keys):
            ek = exit_keys[i % len(exit_keys)]
            journey_id = f"journey_{i}"
            journeys_v2.append(
                {
                    "id": journey_id,
                    "name": journey_id,
                    "color": "#888888",
                    "sequence": [ek],
                }
            )
            distributions[dk]["journey_weights"] = [
                {"journey_id": journey_id, "weight": 100}
            ]

    config = {
        "config": {
            "simulation_settings": {
                "simulationParams": {
                    "max_simulation_time": max_simulation_time,
                    "model_type": model_type,
                    **(model_params or {}),
                },
                "numberOfSimulations": 1,
                "baseSeed": seed,
            },
            "ui_state": {"useShortestPaths": False},
        },
        "exits": exits,
        "distributions": distributions,
        "checkpoints": checkpoints or {},
        "zones": {},
        "journeys_v2": journeys_v2,
    }

    scenario = scenario_from_raw(config, walkable_area_wkt)
    result = run_scenario(scenario, seed=seed)
    try:
        try:
            trajectory = result.as_pedpy_trajectory()
        except Exception:
            trajectory = None
        return dict(result.metrics), trajectory
    finally:
        result.cleanup()


def exit_stage_simulation(
    model_type: str,
    walkable: shapely.Polygon,
    *,
    dt: float,
    **model_params: Any,
) -> ExitSteeringSimulation:
    """A simulation with 1.4-style exit stages for notebooks that run jupedsim directly.

    RiMEA 4 and 11 drove jupedsim 1.4 directly (``add_exit_stage`` plus a
    one-stage journey per exit). The returned
    :class:`~jupedsim.internal.validation_verification._exit_steering.ExitSteeringSimulation`
    keeps those exit semantics on the current API: add exits with
    ``add_exit_stage(polygon)`` and agents with
    ``add_agent(exit_id=…, position=…, state=agent_state(model_type, …))``.

    Args:
        model_type: 1.4 model name; the model class comes from
            ``MODEL_CLASSES`` (Decision 4).
        walkable: Walkable area as a shapely polygon.
        dt: Time step in s.
        **model_params: Keyword arguments of the model class.

    Returns:
        The simulation, without agents and exits.
    """
    return ExitSteeringSimulation(
        model=MODEL_CLASSES[model_type](**model_params),
        walkable=walkable,
        dt=dt,
    )


def agent_state(model_type: str, **fields: Any) -> Any:
    """Per-agent state of the 1.4 model ``model_type`` (``MODEL_CLASSES``).

    Args:
        model_type: 1.4 model name; the state class is the ``<Model>State``
            of the class ``MODEL_CLASSES`` maps it to.
        **fields: Keyword arguments of that state class.

    Returns:
        The state object, e.g. a ``CollisionFreeSpeedModelState``, to pass
        as ``state=`` to ``ExitSteeringSimulation.add_agent``.
    """
    return state_class(model_type)(**fields)


def measure_flow_rate(metrics: dict) -> float:
    """Calculate flow rate as agents_evacuated / evacuation_time."""
    evac_time = metrics.get("evacuation_time", 0)
    if evac_time <= 0:
        return 0.0
    return metrics["agents_evacuated"] / evac_time


# Exit flow limit of the maximum-flow tests (ISO 20414 Test 11, NIST TN 1822
# Verif.5.2, IMO MSC.1/Circ.1533 Test 4), in persons per metre of exit width
# per second; for a 1 m exit it equals the limiter's `max_throughput` in p/s.
MAX_SPECIFIC_FLOW = 1.33
# Relative slack on the cap. The exit times come from the trajectory file
# (0.1 s sampling) and the egress span is ~75 s, so quantisation moves the
# measured flow by well under 1 %. The limiter's tick discretisation only
# lowers the flow.
FLOW_CAP_TOLERANCE = 0.01


def specific_exit_flow(
    trajectory_df, frame_rate: float, exit_width_m: float = 1.0
) -> float:
    """Specific exit flow in p/m/s: (N - 1) / (t_last - t_first) / width.

    A fully evacuated run is required: an agent's last recorded frame is then
    its exit time, and the N exit crossings enclose N - 1 intervals.
    """
    exit_times = (
        trajectory_df.groupby("id").frame.max() / frame_rate
    ).sort_values()
    span = exit_times.iloc[-1] - exit_times.iloc[0]
    return (len(exit_times) - 1) / span / exit_width_m


def with_flow_limiter(
    exits: dict, enabled: bool, max_throughput: float
) -> dict:
    """Copy of `exits` with the exit throughput limiter switched on or off."""
    return {
        key: {
            **exit_data,
            "enable_throughput_throttling": enabled,
            "max_throughput": max_throughput,
        }
        for key, exit_data in exits.items()
    }


def agents_within_bounds(
    trajectory: pedpy.TrajectoryData,
    min_x: float,
    min_y: float,
    max_x: float,
    max_y: float,
    margin: float = 0.5,
) -> list[str]:
    """Check all agents stay within bounding box. Returns violation descriptions.

    Works with pedpy TrajectoryData (DataFrame with id, frame, x, y columns).
    """
    violations = []
    if trajectory is None:
        return violations
    df = trajectory.data
    oob = df[
        (df["x"] < min_x - margin)
        | (df["x"] > max_x + margin)
        | (df["y"] < min_y - margin)
        | (df["y"] > max_y + margin)
    ]
    for _, row in oob.iterrows():
        violations.append(
            f"Frame {int(row['frame'])}, agent {int(row['id'])}: "
            f"({row['x']:.4f}, {row['y']:.4f}) outside "
            f"[{min_x}, {max_x}] x [{min_y}, {max_y}]"
        )
    return violations


def agents_outside_polygon(
    trajectory: pedpy.TrajectoryData,
    walkable_area_wkt: str,
    tolerance: float = 0.001,
    radius: float = 0.0,
) -> list[str]:
    """Check every agent body lies in the walkable area. Returns violations.

    Unlike agents_within_bounds, this detects cutting through an inner wall
    of a non-convex geometry such as a corner. With ``radius`` > 0 the centre
    must lie at least ``radius - tolerance`` inside the boundary, so the
    body does not overlap a wall by more than ``tolerance``. The 1 mm
    tolerance absorbs trajectory rounding and solver round-off, not
    physical wall penetration.
    """
    from shapely import wkt
    from shapely.geometry import Point

    if trajectory is None:
        return []
    walkable = wkt.loads(walkable_area_wkt).buffer(tolerance - radius)
    df = trajectory.data
    return [
        f"Frame {int(row.frame)}, agent {int(row.id)}: "
        f"({row.x:.4f}, {row.y:.4f}) outside the walkable area "
        f"shrunk by radius {radius} m"
        for row in df.itertuples()
        if not walkable.covers(Point(row.x, row.y))
    ]


def last_room_entry_time(result, room2_x: float, spawn_x_max: float = 5.0):
    """Return (n_primary, last entry time) for the counter-flow scenarios.

    Primary agents spawn at ``x < spawn_x_max``. An agent enters room 2 at its
    first frame with ``x >= room2_x``. The time is the latest such entry, or
    None when any primary agent never enters room 2 (blocking).
    """
    df = result.trajectory_dataframe().sort_values(["id", "frame"])
    primary = (
        df.groupby("id").first().x.pipe(lambda x: x[x < spawn_x_max].index)
    )
    entered = (
        df[df.id.isin(primary) & (df.x >= room2_x)].groupby("id").frame.min()
    )
    if len(entered) < len(primary):
        return len(primary), None
    return len(primary), float(entered.max() / result.frame_rate)


def assert_last_entry_increases(levels: dict) -> None:
    """Check the NIST Verif.2.8 / ISO 20414 Test 6 trend with blocking.

    ``levels`` maps counter-flow count to the last entry time, or None for a
    blocked level (documented, not a failure). A blocked level counts as later
    than every finite level, so finite times must increase strictly with the
    counter-flow count and no finite level may follow a blocked one. The
    unblocked 0-counter-flow level must complete.
    """
    counts = sorted(levels)
    assert levels[counts[0]] is not None, (
        f"baseline level {counts[0]} did not complete: {levels}"
    )
    blocked = [c for c in counts if levels[c] is None]
    finite = [c for c in counts if levels[c] is not None]
    assert not blocked or max(finite) < min(blocked), (
        f"finite level after a blocked level: {levels}"
    )
    times = [levels[c] for c in finite]
    assert all(b > a for a, b in itertools.pairwise(times)), (
        f"last room-2 entry time not strictly increasing: {levels}"
    )


# ---------------------------------------------------------------------------
# Helpers the source test files define and several rows share
# (``_segment_speed`` in test_iso.py: ISO 2, 3; ``_trajectory`` and
# ``_agent_radius`` in test_rimea.py: RiMEA 1, 6; ``_room1_clearance_time``
# in test_rimea.py: RiMEA 12a, 12b).
# ---------------------------------------------------------------------------


def segment_speed(df, frame_rate, start_x, end_x, direction="right"):
    """Mean per-agent transit speed over the [start_x, end_x] x-segment."""
    speeds = []
    for _agent_id, sub in df.sort_values(["id", "frame"]).groupby("id"):
        if direction == "right":
            a = sub[sub.x >= start_x]
            b = sub[sub.x >= end_x]
        else:
            a = sub[sub.x <= start_x]
            b = sub[sub.x <= end_x]
        if a.empty or b.empty:
            continue
        t_in = a.iloc[0].frame / frame_rate
        t_out = b.iloc[0].frame / frame_rate
        if t_out > t_in:
            speeds.append(abs(end_x - start_x) / (t_out - t_in))
    return np.array(speeds)


def trajectory(result):
    """PedPy trajectory of a scenario result."""
    pedpy = require("pedpy")
    return pedpy.TrajectoryData(
        result.trajectory_dataframe()[["id", "frame", "x", "y"]].copy(),
        frame_rate=result.frame_rate,
    )


def agent_radius(scenario):
    """Body radius of the first start area of a loaded scenario, in m."""
    first = next(iter(scenario.distributions.values()))
    return first["parameters"]["radius"]


def room1_clearance_time(result, measurement_line):
    """Time the last agent crosses the bottleneck line out of room 1, in s."""
    pedpy = require("pedpy")
    traj = pedpy.TrajectoryData(
        result.trajectory_dataframe()[["id", "frame", "x", "y"]].copy(),
        frame_rate=result.frame_rate,
    )
    _, crossing_frames = pedpy.compute_n_t(
        traj_data=traj, measurement_line=measurement_line
    )
    assert len(crossing_frames) > 0, "No agent crossed the bottleneck line"
    return float(crossing_frames["frame"].max() / traj.frame_rate)
