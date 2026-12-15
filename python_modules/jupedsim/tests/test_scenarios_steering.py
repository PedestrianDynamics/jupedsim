# SPDX-License-Identifier: LGPL-3.0-or-later
"""Direct steering, waiting and zone speed factors on the current API.

1.4 steered agents through ``agent.target`` of a direct-steering stage; the
port uses ``add_agent(steer_to=...)`` and ``agent.update_navigation(steer_to=...)``.
These tests pin the per-tick behaviour the V+V scenarios rely on.
"""

import math

import pytest
from jupedsim.internal.scenarios import ScenarioRunner, run_scenario
from jupedsim.internal.scenarios import direct_steering_runtime as dsr
from shapely.geometry import Point, Polygon

ZONE = [[8, 0], [12, 0], [12, 5], [8, 5], [8, 0]]
CHECKPOINT = [[9, 1.5], [11, 1.5], [11, 3.5], [9, 3.5], [9, 1.5]]


def _one_agent(corridor_scenario):
    scenario = corridor_scenario.copy()
    scenario.raw["distributions"]["jps-distributions_0"]["parameters"][
        "number"
    ] = 1
    return scenario


def _evacuation_time(scenario):
    result = run_scenario(scenario, seed=42)
    try:
        assert result.success, result.metrics["message"]
        return result.evacuation_time
    finally:
        result.cleanup()


def test_agents_are_steered_to_their_first_target(corridor_scenario):
    with ScenarioRunner(corridor_scenario, seed=42) as runner:
        wait_info = runner._spawning_info["agent_wait_info"]
        assert wait_info
        for agent in runner.agents():
            info = wait_info[agent.id]
            assert info["target_assigned"]
            target = agent.current_target
            assert (target.x, target.y) == pytest.approx(info["target"])


def test_exit_removes_agents(corridor_scenario):
    with ScenarioRunner(corridor_scenario, seed=42) as runner:
        total = runner.agent_count
        runner.run_until()
        result = runner.result()
    assert result.success
    assert result.agents_evacuated == total
    result.cleanup()


def _with_zone(scenario, factor):
    scenario = scenario.copy()
    scenario.raw["zones"] = {
        "jps-zones_0": {
            "type": "polygon",
            "coordinates": ZONE,
            "speed_factor": factor,
        }
    }
    return scenario


def test_zone_speed_factor_slows_and_restores(corridor_scenario):
    scenario = _with_zone(_one_agent(corridor_scenario), 0.5)
    zone = Polygon(ZONE)
    seen_inside, seen_after = [], []
    with ScenarioRunner(scenario, seed=42) as runner:
        (agent,) = runner.agents()
        v0 = agent.state.desired_speed
        while runner.agent_count and runner.elapsed_time < 60:
            runner.step()
            if not runner.agent_count:
                break
            x, y = agent.location.xy
            speed = agent.state.desired_speed
            if zone.contains(Point(x, y)):
                seen_inside.append(speed)
            elif x > 12.5:
                seen_after.append(speed)
    # Applied in the tick after the agent enters / leaves the zone.
    assert seen_inside and seen_after
    assert seen_inside[-1] == pytest.approx(0.5 * v0)
    assert seen_after[-1] == pytest.approx(v0)


def test_zone_speed_factor_changes_evacuation_time(corridor_scenario):
    base = _evacuation_time(_one_agent(corridor_scenario))
    slow = _evacuation_time(_with_zone(_one_agent(corridor_scenario), 0.5))
    # 4 m at half speed take about 4 m / v0 longer.
    assert slow > base + 2.0


def test_checkpoint_waiting_time_holds_agents(corridor_scenario):
    def with_checkpoint(waiting_time):
        scenario = _one_agent(corridor_scenario)
        scenario.raw["checkpoints"] = {
            "jps-checkpoints_0": {
                "type": "polygon",
                "coordinates": CHECKPOINT,
                "waiting_time": waiting_time,
                "speed_factor": 1,
                "enable_throughput_throttling": False,
            }
        }
        for journey in scenario.raw["journeys_v2"]:
            exits = [k for k in journey["sequence"] if "exits" in k]
            journey["sequence"] = ["jps-checkpoints_0", *exits]
        return scenario

    passing = _evacuation_time(with_checkpoint(0))
    waiting = _evacuation_time(with_checkpoint(5))
    assert waiting > passing + 4.0


# --- update_checkpoint_speed: per-tick equivalence with 1.4 -----------------


class _State:
    def __init__(self, desired_speed):
        self.desired_speed = desired_speed


class _Agent:
    def __init__(self, desired_speed):
        self.state = _State(desired_speed)


def _restore_1_4(speed_state, agent_id, agent):
    """The 1.4 restore_agent_speed (removed from the runtime)."""
    state = dsr.ensure_agent_speed_state(speed_state, agent_id, agent)
    if state.get("active_checkpoint") is None:
        return
    original_speed = state.get("original_speed")
    if original_speed is None:
        return
    if dsr.set_agent_desired_speed(agent, float(original_speed)):
        state["active_checkpoint"] = None


def _update_1_4(speed_state, info, agent_id, agent, key, cfg, x, y):
    """The 1.4 update_checkpoint_speed: eager re-read of the speed."""
    state = dsr.ensure_agent_speed_state(speed_state, agent_id, agent)
    active_key, active_factor = None, 1.0
    if key and cfg:
        factor = dsr.normalize_speed_factor(cfg.get("speed_factor", 1.0))
        if math.fabs(factor - 1.0) > 1e-9 and dsr.is_inside_polygon(
            x, y, cfg.get("polygon")
        ):
            active_key, active_factor = key, factor
    if active_key is None:
        for zone_key, zone_cfg in (info or {}).items():
            factor = dsr.normalize_speed_factor(
                zone_cfg.get("speed_factor", 1.0)
            )
            if math.fabs(factor - 1.0) <= 1e-9:
                continue
            if not dsr.is_inside_polygon(x, y, zone_cfg.get("polygon")):
                continue
            if active_key is None or math.fabs(factor - 1.0) > math.fabs(
                active_factor - 1.0
            ):
                active_key, active_factor = zone_key, factor
    if active_key is not None and math.fabs(active_factor - 1.0) > 1e-9:
        original = state.get("original_speed")
        if original is None:
            return
        if dsr.set_agent_desired_speed(
            agent, max(0.0, float(original) * active_factor)
        ):
            state["active_checkpoint"] = active_key
        return
    _restore_1_4(speed_state, agent_id, agent)


def test_update_checkpoint_speed_matches_1_4():
    zones = {
        "slow": {"polygon": Polygon(ZONE), "speed_factor": 0.5},
        "fast": {
            "polygon": Polygon([[10, 0], [11, 0], [11, 5], [10, 5]]),
            "speed_factor": 1.5,
        },
    }
    stage = {"polygon": Polygon(CHECKPOINT), "speed_factor": 0.25}
    # x positions along the corridor; None = an external speed change
    # (premovement release) between ticks.
    track = [5, 7, 8.5, None, 9.5, 10.5, 11.5, 12.5, None, 9, 13, 14]
    results = []
    for update in (dsr.update_checkpoint_speed, _update_1_4):
        agent = _Agent(1.2)
        speed_state = {}
        speeds = []
        for step, x in enumerate(track):
            if x is None:
                agent.state.desired_speed = 0.8 + step * 0.01
                entry = dsr.ensure_agent_speed_state(speed_state, 1, agent)
                entry["original_speed"] = agent.state.desired_speed
                entry["active_checkpoint"] = None
                continue
            use_stage = step % 2 == 0
            update(
                speed_state,
                zones,
                1,
                agent,
                "cp" if use_stage else None,
                stage if use_stage else None,
                x,
                2.5,
            )
            speeds.append(agent.state.desired_speed)
        results.append(speeds)
    assert results[0] == pytest.approx(results[1])
