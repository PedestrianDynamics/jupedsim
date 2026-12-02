# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for the internal V+V helpers, builders and premovement sampler."""

import math

import numpy as np
import pytest

pd = pytest.importorskip("pandas")
pedpy = pytest.importorskip("pedpy")

from jupedsim.internal.scenarios import (  # noqa: E402
    Scenario,
    load_scenario,
    run_scenario,
)
from jupedsim.internal.validation_verification import (  # noqa: E402
    helpers,
    premovement,
)

CORRIDOR_WKT = "POLYGON ((0 0, 10 0, 10 2, 0 2, 0 0))"
CORRIDOR_EXITS = {
    "jps-exits_0": {
        "type": "polygon",
        "coordinates": [[9.5, 0], [10, 0], [10, 2], [9.5, 2], [9.5, 0]],
        "enable_throughput_throttling": False,
        "max_throughput": 0,
    }
}


def _distribution(number, *, x0=0.5, x1=3.0, v0=1.2):
    return {
        "type": "polygon",
        "coordinates": [[x0, 0.3], [x1, 0.3], [x1, 1.7], [x0, 1.7], [x0, 0.3]],
        "parameters": {
            "number": number,
            "radius": 0.15,
            "v0": v0,
            "distribution_mode": "by_number",
            "radius_distribution": "constant",
            "v0_distribution": "constant",
            "use_flow_spawning": False,
        },
    }


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def test_default_seed():
    assert helpers.DEFAULT_SEED == 42


def test_scenario_path_points_at_packaged_json():
    path = helpers.scenario_path("iso", "iso-02-corridor")
    assert path.is_file()
    assert path.name == "iso-02-corridor.json"
    assert path.parent.name == "iso"
    assert load_scenario(path).model_type == "CollisionFreeSpeedModel"


@pytest.mark.parametrize(
    "std, name",
    [("iso", "no-such-scenario"), ("nope", "iso-02-corridor")],
)
def test_scenario_path_unknown_name_raises(std, name):
    with pytest.raises(FileNotFoundError, match=name):
        helpers.scenario_path(std, name)


def test_scenario_path_rejects_json_suffix_and_paths():
    with pytest.raises(ValueError):
        helpers.scenario_path("iso", "iso-02-corridor.json")
    with pytest.raises(ValueError):
        helpers.scenario_path("iso", "../iso/iso-02-corridor")


def test_run_vv_scenario_single_agent_corridor():
    distributions = {"jps-distributions_0": _distribution(1)}
    metrics, trajectory = helpers.run_vv_scenario(
        CORRIDOR_WKT, CORRIDOR_EXITS, distributions, max_simulation_time=30.0
    )
    assert metrics["agents_remaining"] == 0
    assert metrics["total_agents"] == 1
    assert isinstance(trajectory, pedpy.TrajectoryData)
    assert set(trajectory.data.id) == {trajectory.data.id.iloc[0]}
    # The caller's distributions stay untouched (journey_weights on copies).
    assert "journey_weights" not in distributions["jps-distributions_0"]


def test_run_vv_scenario_seed_and_model_type_reach_the_runner():
    distributions = {"jps-distributions_0": _distribution(3)}
    runs = [
        helpers.run_vv_scenario(
            CORRIDOR_WKT,
            CORRIDOR_EXITS,
            distributions,
            max_simulation_time=30.0,
            seed=seed,
        )
        for seed in (7, 7, 8)
    ]
    assert [m["seed"] for m, _ in runs] == [7, 7, 8]
    first = [t.data[["x", "y"]].iloc[:3].to_numpy() for _, t in runs]
    np.testing.assert_array_equal(first[0], first[1])
    assert not np.array_equal(first[0], first[2])
    metrics, _ = helpers.run_vv_scenario(
        CORRIDOR_WKT,
        CORRIDOR_EXITS,
        {"jps-distributions_0": _distribution(1)},
        model_type="CollisionFreeSpeedModelV2",
        max_simulation_time=30.0,
    )
    assert metrics["agents_remaining"] == 0


def test_run_vv_scenario_round_robin_journeys():
    exits = {
        **CORRIDOR_EXITS,
        "jps-exits_1": {
            "type": "polygon",
            "coordinates": [[0, 0], [0.5, 0], [0.5, 2], [0, 2], [0, 0]],
            "enable_throughput_throttling": False,
            "max_throughput": 0,
        },
    }
    distributions = {
        "jps-distributions_0": _distribution(1, x0=6.0, x1=7.0),
        "jps-distributions_1": _distribution(1, x0=3.0, x1=4.0),
    }
    metrics, trajectory = helpers.run_vv_scenario(
        CORRIDOR_WKT, exits, distributions, max_simulation_time=30.0
    )
    assert metrics["agents_remaining"] == 0
    by_agent = trajectory.data.sort_values("frame").groupby("id")
    first, last = by_agent.first(), by_agent.last()
    # Distribution 0 (x 6-7) goes to exit 0 at x = 10, distribution 1
    # (x 3-4) round-robin to exit 1 at x = 0.
    assert ((first.x > 5.0) == (last.x > 5.0)).all()
    assert sorted(last.x > 5.0) == [False, True]


def test_run_vv_scenario_rejects_ambiguous_routing():
    dist = _distribution(1)
    dist["journey_weights"] = [{"journey_id": "j", "weight": 100}]
    with pytest.raises(ValueError, match="journey_weights"):
        helpers.run_vv_scenario(
            CORRIDOR_WKT, CORRIDOR_EXITS, {"d": dist}, max_simulation_time=5
        )
    with pytest.raises(ValueError, match="exit"):
        helpers.run_vv_scenario(CORRIDOR_WKT, {}, {"d": _distribution(1)})


def test_scenario_from_raw_round_trips():
    raw = {
        "config": {
            "simulation_settings": {
                "baseSeed": 5,
                "simulationParams": {
                    "model_type": "CollisionFreeSpeedModel",
                    "max_simulation_time": 12.0,
                },
            }
        },
        "exits": CORRIDOR_EXITS,
        "distributions": {"jps-distributions_0": _distribution(2)},
    }
    scenario = helpers.scenario_from_raw(raw, CORRIDOR_WKT)
    assert isinstance(scenario, Scenario)
    assert scenario.seed == 5
    assert scenario.max_simulation_time == 12.0
    assert scenario.walkable_area_wkt == CORRIDOR_WKT
    assert "walkable_area_wkt" not in raw


def test_measure_flow_rate():
    assert helpers.measure_flow_rate(
        {"evacuation_time": 10.0, "agents_evacuated": 5}
    ) == pytest.approx(0.5)
    assert helpers.measure_flow_rate({"evacuation_time": 0}) == 0.0


def test_specific_exit_flow():
    # Agents leave at 1, 2, 3, 5 s: 3 intervals over 4 s.
    df = pd.DataFrame(
        {
            "id": [1, 1, 2, 3, 4],
            "frame": [0, 10, 20, 30, 50],
        }
    )
    assert helpers.specific_exit_flow(df, 10.0) == pytest.approx(0.75)
    assert helpers.specific_exit_flow(
        df, 10.0, exit_width_m=2.0
    ) == pytest.approx(0.375)
    assert helpers.MAX_SPECIFIC_FLOW == 1.33
    assert helpers.FLOW_CAP_TOLERANCE == 0.01


def test_with_flow_limiter_copies():
    out = helpers.with_flow_limiter(CORRIDOR_EXITS, True, 1.33)
    assert out["jps-exits_0"]["enable_throughput_throttling"] is True
    assert out["jps-exits_0"]["max_throughput"] == 1.33
    assert CORRIDOR_EXITS["jps-exits_0"]["enable_throughput_throttling"] is (
        False
    )


def _traj(rows):
    return pedpy.TrajectoryData(
        data=pd.DataFrame(rows, columns=["id", "frame", "x", "y"]),
        frame_rate=10.0,
    )


def test_agents_within_bounds():
    traj = _traj([(1, 0, 1.0, 1.0), (1, 1, 10.6, 1.0), (2, 0, 5.0, -0.4)])
    violations = helpers.agents_within_bounds(traj, 0, 0, 10, 2)
    assert violations == [
        "Frame 1, agent 1: (10.6000, 1.0000) outside [0, 10] x [0, 2]"
    ]
    assert helpers.agents_within_bounds(None, 0, 0, 1, 1) == []


def test_agents_outside_polygon():
    corner = "POLYGON ((0 0, 4 0, 4 4, 2 4, 2 2, 0 2, 0 0))"
    traj = _traj([(1, 0, 1.0, 1.0), (1, 1, 1.0, 3.0), (2, 0, 1.0, 1.9)])
    assert helpers.agents_outside_polygon(traj, corner) == [
        "Frame 1, agent 1: (1.0000, 3.0000) outside the walkable area "
        "shrunk by radius 0.0 m"
    ]
    # Agent 2's body (radius 0.2) overlaps the wall at y = 2.
    assert len(helpers.agents_outside_polygon(traj, corner, radius=0.2)) == 2
    assert helpers.agents_outside_polygon(None, corner) == []


class _FakeResult:
    def __init__(self, df, frame_rate=10.0):
        self._df = df
        self.frame_rate = frame_rate

    def trajectory_dataframe(self):
        return self._df.copy()


def test_last_room_entry_time():
    df = pd.DataFrame(
        {
            "id": [1, 1, 2, 2, 3, 3],
            "frame": [0, 30, 0, 50, 0, 10],
            "x": [1.0, 15.0, 2.0, 16.0, 20.0, 18.0],
            "y": [1.0] * 6,
        }
    )
    assert helpers.last_room_entry_time(_FakeResult(df), 15.0) == (2, 5.0)
    df.loc[3, "x"] = 14.0
    assert helpers.last_room_entry_time(_FakeResult(df), 15.0) == (2, None)


def test_assert_last_entry_increases():
    helpers.assert_last_entry_increases({0: 10.0, 10: 12.0, 50: None})
    with pytest.raises(AssertionError, match="baseline"):
        helpers.assert_last_entry_increases({0: None, 10: 12.0})
    with pytest.raises(AssertionError, match="after a blocked"):
        helpers.assert_last_entry_increases({0: 1.0, 10: None, 50: 3.0})
    with pytest.raises(AssertionError, match="strictly increasing"):
        helpers.assert_last_entry_increases({0: 10.0, 10: 9.0})


def test_segment_speed():
    df = pd.DataFrame(
        {
            "id": [1, 1, 1, 2, 2],
            "frame": [0, 10, 30, 0, 10],
            "x": [0.0, 1.0, 3.0, 5.0, 4.0],
            "y": [0.0] * 5,
        }
    )
    np.testing.assert_allclose(helpers.segment_speed(df, 10.0, 1.0, 3.0), [1.0])
    np.testing.assert_allclose(
        helpers.segment_speed(df, 10.0, 5.0, 4.0, direction="left"), [1.0]
    )


def test_trajectory_and_agent_radius():
    distributions = {"jps-distributions_0": _distribution(2)}
    raw = {
        "config": {
            "simulation_settings": {
                "simulationParams": {"max_simulation_time": 20.0}
            }
        },
        "exits": CORRIDOR_EXITS,
        "distributions": distributions,
        "journeys_v2": [
            {"id": "j", "name": "j", "sequence": ["jps-exits_0"]},
        ],
    }
    raw["distributions"]["jps-distributions_0"]["journey_weights"] = [
        {"journey_id": "j", "weight": 100}
    ]
    scenario = helpers.scenario_from_raw(raw, CORRIDOR_WKT)
    assert helpers.agent_radius(scenario) == 0.15
    result = run_scenario(scenario, seed=1)
    try:
        traj = helpers.trajectory(result)
        assert isinstance(traj, pedpy.TrajectoryData)
        assert traj.frame_rate == result.frame_rate
        assert list(traj.data.columns[:4]) == ["id", "frame", "x", "y"]
        line = pedpy.MeasurementLine([(5.0, 0.0), (5.0, 2.0)])
        t = helpers.room1_clearance_time(result, line)
        assert 0.0 < t < result.evacuation_time
    finally:
        result.cleanup()


# ---------------------------------------------------------------------------
# premovement
# ---------------------------------------------------------------------------

# Support and mean of each preset (numpy parametrisation, a and b as in
# PREMOVEMENT_PRESETS): gamma(shape a, scale b), lognormal(mu a, sigma b),
# normal(mean a, sd b), b * weibull(shape a)... see the means below.
_PRESET_MEANS = {
    "gamma": 1.291 * 103.901,
    "lognormal": math.exp(4.586 + 0.967**2 / 2),
    "normal": 60.0,
    "weibull": 139.285 * math.gamma(1 + 1 / 1.195),
    "uniform": 30.0,
}


def test_premovement_presets():
    assert premovement.PREMOVEMENT_PRESETS == {
        "gamma": {"a": 1.291, "b": 103.901},
        "lognormal": {"a": 4.586, "b": 0.967},
        "normal": {"a": 60.0, "b": 20.0},
        "weibull": {"a": 139.285, "b": 1.195},
        "uniform": {"a": 0.0, "b": 60.0},
    }


@pytest.mark.parametrize("name", sorted(_PRESET_MEANS))
def test_premovement_preset_samples_within_bounds(name):
    params = premovement.PREMOVEMENT_PRESETS[name]
    dist = premovement.create_premovement_distribution(name, params, seed=3)
    samples = dist.sample(20000)
    assert samples.shape == (20000,)
    assert np.isfinite(samples).all()
    if name == "uniform":
        assert samples.min() >= 0.0 and samples.max() < 60.0
    elif name == "normal":
        assert abs(samples.std() - 20.0) < 0.5
    else:
        assert samples.min() > 0.0
    assert samples.mean() == pytest.approx(_PRESET_MEANS[name], rel=0.03)
    again = premovement.create_premovement_distribution(name, params, seed=3)
    np.testing.assert_array_equal(again.sample(20000), samples)


def test_premovement_defaults_and_partial_params():
    dist = premovement.create_premovement_distribution("uniform", {})
    assert (dist.a, dist.b) == (0.0, 60.0)
    dist = premovement.create_premovement_distribution("uniform", {"b": 9.0})
    assert (dist.a, dist.b) == (0.0, 9.0)
    dist = premovement.create_premovement_distribution("normal", {"a": 5.0})
    assert (dist.a, dist.b) == (5.0, 20.0)
    with pytest.raises(ValueError, match="Unknown distribution type"):
        premovement.create_premovement_distribution("beta", {})


def test_runner_uses_vendored_premovement():
    scenario = load_scenario(helpers.scenario_path("iso", "iso-01-premovement"))
    params = scenario.distributions["jps-distributions_0"]["parameters"]
    assert params["use_premovement"] is True
    result = run_scenario(scenario, seed=42)
    try:
        assert result.success, result.metrics["message"]
        df = result.trajectory_dataframe().sort_values(["id", "frame"])
        first_move = []
        for _, sub in df.groupby("id"):
            x0, y0 = sub.iloc[0][["x", "y"]]
            moved = sub[(sub.x - x0).abs() + (sub.y - y0).abs() > 0.05]
            first_move.append(moved.iloc[0].frame / result.frame_rate)
        # U(10, 100) premovement: nobody starts before 10 s.
        assert min(first_move) >= 10.0
    finally:
        result.cleanup()
