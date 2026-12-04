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


# ---------------------------------------------------------------------------
# builders: each main function gives a scenario the runner accepts and runs
# ---------------------------------------------------------------------------


# Time budgets [s] of the builder runs: just above the evacuation time at
# seed 42 (measured 2026-12-02: premovement uniform 78.6, ISO 12 96.0,
# ISO 13 59.3, ISO 17 56.9, NIST 2.8 (0) 60.4, RiMEA 7 87.8, RiMEA 8 71.7
# (direct API 68.6), RiMEA 13 up 52.3 / down 46.8). Runs of minutes of wall
# time are marked slow (pytest -m slow); RiMEA 8 through the scenario
# runner alone takes ~400 s.
UNIFORM_PREMOVEMENT_BUDGET = 90.0
ISO12_BUDGET = 105.0
ISO13_BUDGET = 65.0
ISO17_BUDGET = 65.0
NIST28_BUDGET = 70.0
RIMEA07_BUDGET = 95.0
RIMEA08_BUDGET = 80.0
RIMEA13_BUDGET = 60.0


def _run_and_check(scenario, max_time, *, evacuates=True):
    """Run ``scenario`` with a budget of ``max_time`` s at seed 42."""
    assert isinstance(scenario, Scenario)
    scenario.max_simulation_time = max_time
    result = run_scenario(scenario, seed=42)
    try:
        assert result.total_agents > 0
        if evacuates:
            assert result.success, result.metrics["message"]
            assert result.agents_remaining == 0
        return result.trajectory_dataframe(), result.frame_rate
    finally:
        result.cleanup()


def _raw_builder_scenarios():
    from jupedsim.internal.validation_verification.builders import (
        iso12_stair_flow,
        iso13_corridor_fd,
        iso17_route_choice,
        rimea07_demographic,
        rimea08_parameter,
        rimea13_stairs,
        rimea16_loop,
    )

    yield (
        "iso12",
        iso12_stair_flow.build_raw_scenario(1.0),
        iso12_stair_flow.build_geometry_wkt(1.0),
    )
    yield (
        "iso13",
        iso13_corridor_fd.build_raw_scenario(60),
        iso13_corridor_fd.CORRIDOR_WKT,
    )
    yield (
        "iso17",
        iso17_route_choice.build_raw_scenario(),
        (iso17_route_choice.build_geometry_wkt()),
    )
    yield (
        "rimea07",
        rimea07_demographic.build_raw_scenario(),
        (rimea07_demographic.WALKABLE_AREA_WKT),
    )
    yield (
        "rimea08",
        rimea08_parameter.build_raw_scenario(),
        (rimea08_parameter.build_geometry_wkt()),
    )
    for direction in ("up", "down"):
        yield (
            f"rimea13-{direction}",
            rimea13_stairs.build_raw_scenario(direction),
            rimea13_stairs.STAIR_WALKABLE_AREA_WKT,
        )
    scenario, _ = rimea16_loop.build_loop_scenario(
        label="low density", desired_speed=1.2
    )
    yield "rimea16", scenario.raw, scenario.walkable_area_wkt


def test_builders_give_scenarios_the_runner_accepts():
    from jupedsim.internal.scenarios import ScenarioRunner

    for label, raw, walkable_wkt in _raw_builder_scenarios():
        scenario = helpers.scenario_from_raw(raw, walkable_wkt)
        assert scenario.model_type == "CollisionFreeSpeedModel", label
        scenario.max_simulation_time = 0.5
        # Building the simulation places every agent; a few steps run.
        with ScenarioRunner(scenario, seed=42) as runner:
            runner.run_until()
            assert runner.agent_count > 0, label


@pytest.mark.parametrize(
    "module, std, name, cases",
    [
        (
            "iso01_premovement",
            "iso",
            "iso-01-premovement",
            ["uniform", "normal", "lognormal"],
        ),
        (
            "nist1_1_premovement",
            "nist",
            "nist-1-1-premovement",
            ["uniform", "gamma", "lognormal", "weibull"],
        ),
    ],
)
def test_builder_premovement_variants(module, std, name, cases):
    import importlib

    builder = importlib.import_module(
        f"jupedsim.internal.validation_verification.builders.{module}"
    )
    base = load_scenario(helpers.scenario_path(std, name))
    variants = list(builder.build_variants(base))
    assert [case.name for case, _ in variants] == cases
    for case, variant in variants:
        params = variant.distributions[builder.DISTRIBUTION_ID]["parameters"]
        assert params["use_premovement"] is True
        assert params["premovement_distribution"] == case.name
        assert params["premovement_param_a"] == case.param_a
        assert params["premovement_param_b"] == case.param_b
        assert variant.max_simulation_time == case.max_simulation_time_s
        assert len(builder.sample_reference(case, 5, seed=1)) == 5
    # The base scenario is not changed by the variants.
    base_params = base.distributions[builder.DISTRIBUTION_ID]["parameters"]
    assert base_params["premovement_distribution"] == "uniform"
    # The uniform case U(10, 100) runs; nobody leaves before 10 s.
    uniform = variants[0][1]
    df, frame_rate = _run_and_check(uniform, UNIFORM_PREMOVEMENT_BUDGET)
    assert df.groupby("id").frame.max().min() / frame_rate > 10.0


def test_builder_parts_without_simulation():
    # What the slow builder runs check that needs no simulation, so a
    # packaging or pandas regression shows up in the default run.
    from jupedsim.internal.validation_verification.builders import (
        iso17_route_choice,
        nist2_8_counterflow,
        rimea07_demographic,
        rimea13_stairs,
        rimea16_loop,
    )

    branches = nist2_8_counterflow.load_branches()
    assert [br.counterflow_agents for br in branches] == [0, 10, 50, 100]
    for branch in branches:
        assert branch.scenario_file.is_file()
        assert branch.label == f"counterflow={branch.counterflow_agents}"
    specs = rimea07_demographic.build_distribution_specs()
    assert len(specs) == sum(g["count"] for g in rimea07_demographic.AGE_GROUPS)
    for direction in ("up", "down"):
        low, high = rimea13_stairs.corbetta_envelope_bounds(
            direction, [0.5, 1.0]
        )
        assert (np.asarray(low) <= np.asarray(high)).all()
    reference = iso17_route_choice.route_length_reference()
    assert reference["shortcut_m"] < reference["long_way_m"]
    assert len(rimea16_loop.load_reference_band()) > 0


@pytest.mark.slow
def test_builder_iso12_stair_flow():
    from jupedsim.internal.validation_verification.builders import (
        iso12_stair_flow as b,
    )

    width = b.STAIR_WIDTHS[0]
    scenario = helpers.scenario_from_raw(
        b.build_raw_scenario(width), b.build_geometry_wkt(width)
    )
    df, frame_rate = _run_and_check(scenario, ISO12_BUDGET)
    flow = b.measure_flow(df, frame_rate, width)
    assert flow["crossed"] == b.N_AGENTS
    assert flow["flow_p_s"] > 0


def test_builder_iso13_corridor_fd():
    from jupedsim.internal.validation_verification.builders import (
        iso13_corridor_fd as b,
    )

    n_agents = min(b.DENSITY_CASES)
    scenario = helpers.scenario_from_raw(
        b.build_raw_scenario(n_agents), b.CORRIDOR_WKT
    )
    df, frame_rate = _run_and_check(scenario, ISO13_BUDGET)
    zone2 = b.measure_zone2(df, frame_rate)
    assert zone2["n_speed_samples"] > 0
    assert 0 < zone2["mean_speed_zone2_m_s"] <= b.WALKING_SPEED * 1.05


@pytest.mark.slow
def test_builder_iso17_route_choice():
    from jupedsim.internal.validation_verification.builders import (
        iso17_route_choice as b,
    )

    scenario = helpers.scenario_from_raw(
        b.build_raw_scenario(), b.build_geometry_wkt()
    )
    df, frame_rate = _run_and_check(scenario, ISO17_BUDGET)
    choice = b.measure_route_choice(df, frame_rate)
    assert choice["n_shortcut"] + choice["n_long_way"] == b.N_AGENTS
    reference = b.route_length_reference()
    assert reference["shortcut_m"] < reference["long_way_m"]


@pytest.mark.slow
def test_builder_nist2_8_counterflow():
    from jupedsim.internal.validation_verification.builders import (
        nist2_8_counterflow as b,
    )

    branches = b.load_branches()
    assert [br.counterflow_agents for br in branches] == [0, 10, 50, 100]
    for branch in branches:
        assert branch.scenario_file.is_file()
        assert branch.label == f"counterflow={branch.counterflow_agents}"
    _run_and_check(load_scenario(branches[0].scenario_file), NIST28_BUDGET)


@pytest.mark.slow
def test_builder_rimea07_demographic():
    from jupedsim.internal.validation_verification.builders import (
        rimea07_demographic as b,
    )

    specs = b.build_distribution_specs()
    assert len(specs) == sum(g["count"] for g in b.AGE_GROUPS) == 50
    scenario = helpers.scenario_from_raw(
        b.build_raw_scenario(), b.WALKABLE_AREA_WKT
    )
    df, _ = _run_and_check(scenario, RIMEA07_BUDGET)
    assert df.id.nunique() == 50


@pytest.mark.slow
def test_builder_rimea08_raw_scenario():
    from jupedsim.internal.validation_verification.builders import (
        rimea08_parameter as b,
    )

    scenario = helpers.scenario_from_raw(
        b.build_raw_scenario(), b.build_geometry_wkt()
    )
    df, _ = _run_and_check(scenario, RIMEA08_BUDGET)
    assert df.id.nunique() == b.N_AGENTS


def test_builder_rimea08_direct_simulation():
    from jupedsim.internal.validation_verification.builders import (
        rimea08_parameter as b,
    )

    # The direct-API variant the notebook and the test use.
    assert len(b.v0_uniform(1.25, 0.25, seed=1)) == b.N_AGENTS
    simulation, _exit = b.build_simulation(b.v0_constant(1.25))
    assert simulation.agent_count() == b.N_AGENTS
    assert {a.state.desired_speed for a in simulation.agents()} == {1.25}
    assert {a.state.radius for a in simulation.agents()} == {b.AGENT_RADIUS}
    evac_time, n_evacuated = b.run_until_evacuation(
        simulation, max_time=RIMEA08_BUDGET
    )
    assert n_evacuated == b.N_AGENTS
    assert 0 < evac_time < RIMEA08_BUDGET


@pytest.mark.slow
@pytest.mark.parametrize("direction", ["up", "down"])
def test_builder_rimea13_stairs(direction):
    from jupedsim.internal.validation_verification.builders import (
        rimea13_stairs as b,
    )

    scenario = helpers.scenario_from_raw(
        b.build_raw_scenario(direction), b.STAIR_WALKABLE_AREA_WKT
    )
    df, _ = _run_and_check(scenario, RIMEA13_BUDGET)
    assert df.id.nunique() == 100
    low, high = b.corbetta_envelope_bounds(direction, [0.5, 1.0])
    assert (np.asarray(low) <= np.asarray(high)).all()


@pytest.mark.slow
def test_builder_rimea16_loop():
    from jupedsim.internal.validation_verification.builders import (
        rimea16_loop as b,
    )

    scenario, geometry = b.build_loop_scenario(
        label="low density", desired_speed=1.2, max_simulation_time=30.0
    )
    # A closed loop: nobody leaves, the run ends at the time budget.
    df, frame_rate = _run_and_check(scenario, 30.0, evacuates=False)
    assert df.id.nunique() == b.DEFAULT_AGENT_COUNT
    laps = b.compute_lap_counts(df, geometry.centerline, geometry.track_length)
    assert (laps.completed_laps >= 1).all()
    assert b.count_order_changes(df, geometry.centerline) == 0
    samples = b.compute_density_speed_samples(
        df, frame_rate, geometry.centerline, geometry.track_length, min_laps=1
    )
    curve = b.compute_density_speed_curve(samples)
    reference = b.load_reference_band()
    assert len(reference) > 0
    assert len(b.summarize_reference_fit(curve, reference)) == len(curve)


# ---------------------------------------------------------------------------
# movement disability
# ---------------------------------------------------------------------------


def test_movement_disability_model_and_state():
    import jupedsim as jps
    from jupedsim.internal.validation_verification import _exit_steering

    model = _exit_steering.collision_free_speed_model()
    state = _exit_steering.collision_free_speed_state(radius=0.3)
    # Decision 4: the 1.4 CollisionFreeSpeedModel.
    assert isinstance(model, jps.CollisionFreeSpeedModelTordeux2016)
    assert isinstance(state, jps.CollisionFreeSpeedModelTordeux2016State)
    assert state.radius == 0.3


def test_exit_steering_removes_like_a_1_4_exit_stage():
    import shapely
    from jupedsim.internal.validation_verification import _exit_steering

    # 1.4: an agent whose centre is inside its exit after iteration K is
    # flagged during K + 1 (it still moves) and removed at the start of
    # K + 2.
    simulation = _exit_steering.ExitSteeringSimulation(
        model=_exit_steering.collision_free_speed_model(),
        walkable=shapely.Polygon([(0, 0), (10, 0), (10, 2), (0, 2)]),
    )
    exit_polygon = [(9, 0), (10, 0), (10, 2), (9, 2)]
    exit_id = simulation.add_exit_stage(exit_polygon)
    agent_id = simulation.add_agent(
        exit_id=exit_id,
        position=(7.0, 1.0),
        state=_exit_steering.collision_free_speed_state(desired_speed=1.0),
    )
    inside = shapely.Polygon(exit_polygon)
    iterations = 0
    while not inside.contains(
        shapely.Point(*simulation.agent_positions()[agent_id])
    ):
        simulation.iterate()
        iterations += 1
        assert iterations < 1000
    position = simulation.agent_positions()[agent_id]
    simulation.iterate()
    assert simulation.agent_count() == 1
    assert simulation.agent_positions()[agent_id] != position
    simulation.iterate()
    assert simulation.agent_count() == 0


def test_exit_steering_uninitialised_attribute_lookup():
    from jupedsim.internal.validation_verification import _exit_steering

    cls = _exit_steering.ExitSteeringSimulation
    with pytest.raises(AttributeError):
        cls.__new__(cls).agent_count  # noqa: B018


@pytest.mark.parametrize(
    "model_type, model_class, state_class",
    [
        (
            "CollisionFreeSpeedModel",
            "CollisionFreeSpeedModelTordeux2016",
            "CollisionFreeSpeedModelTordeux2016State",
        ),
        ("WarpDriverModel", "WarpDriverModel", "WarpDriverModelState"),
    ],
)
def test_exit_stage_simulation_maps_1_4_model_names(
    model_type, model_class, state_class, monkeypatch
):
    import jupedsim as jps
    import shapely

    models = []
    real = helpers.ExitSteeringSimulation

    def spy(*, model, **kwargs):
        models.append(model)
        return real(model=model, **kwargs)

    monkeypatch.setattr(helpers, "ExitSteeringSimulation", spy)
    simulation = helpers.exit_stage_simulation(
        model_type,
        shapely.Polygon([(0, 0), (10, 0), (10, 2), (0, 2)]),
        dt=0.05,
    )
    # Decision 4: 1.4 names map through MODEL_CLASSES.
    assert len(models) == 1
    assert type(models[0]) is getattr(jps, model_class)
    assert simulation.delta_time() == pytest.approx(0.05)
    state = helpers.agent_state(model_type, desired_speed=1.0, radius=0.2)
    assert isinstance(state, getattr(jps, state_class))
    exit_id = simulation.add_exit_stage([(9, 0), (10, 0), (10, 2), (9, 2)])
    simulation.add_agent(exit_id=exit_id, position=(1.0, 1.0), state=state)
    while simulation.agent_count() and simulation.elapsed_time() < 30:
        simulation.iterate()
    assert simulation.agent_count() == 0


def test_exit_stage_simulation_passes_model_parameters(monkeypatch):
    import shapely

    calls = []
    monkeypatch.setitem(
        helpers.MODEL_CLASSES,
        "CollisionFreeSpeedModel",
        lambda **params: calls.append(params) or "model",
    )
    monkeypatch.setattr(
        helpers, "ExitSteeringSimulation", lambda **kwargs: kwargs
    )
    walkable = shapely.Polygon([(0, 0), (10, 0), (10, 2), (0, 2)])
    built = helpers.exit_stage_simulation(
        "CollisionFreeSpeedModel",
        walkable,
        dt=0.01,
        strength_neighbor_repulsion=2.6,
        range_neighbor_repulsion=0.1,
    )
    assert calls == [
        {"strength_neighbor_repulsion": 2.6, "range_neighbor_repulsion": 0.1}
    ]
    assert built == {"model": "model", "walkable": walkable, "dt": 0.01}


@pytest.mark.parametrize("standard", ["iso", "nist"])
def test_movement_disability_run(standard):
    from jupedsim.internal.validation_verification import (
        movement_disability as md,
    )

    disabled = md.run(standard, disabled=True, seed=42)
    control = md.run(standard, disabled=False, seed=42)
    for result in (disabled, control):
        assert len(result.exit_times) == md.N_ZONE1 + 1
        assert len(result.zone1_exit_times()) == md.N_ZONE1
        assert list(result.trajectory.columns) == ["id", "time", "x", "y"]
        assert result.layout.ramp_length == md.RAMP_LENGTH[standard]
    assert max(disabled.exit_times.values()) > max(control.exit_times.values())
    # The disabled occupant is slower on the ramp than on the flat.
    ramp_x0, ramp_x1 = disabled.layout.ramp_x
    zone2 = disabled.trajectory[disabled.trajectory.id == disabled.zone2_id]
    on_ramp = zone2[(zone2.x > ramp_x0 + 0.5) & (zone2.x < ramp_x1 - 0.5)]
    speed = np.hypot(np.diff(on_ramp.x), np.diff(on_ramp.y)) / np.diff(
        on_ramp.time
    )
    assert np.median(speed) <= md.DISABLED_SPEED_RAMP * 1.05
