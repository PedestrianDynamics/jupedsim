# SPDX-License-Identifier: LGPL-3.0-or-later
"""``dt`` falls back to ``simulationParams.dt`` when the argument is None."""

from __future__ import annotations

import pathlib

import jupedsim as jps
import pytest
from jupedsim.internal.scenarios import load_scenario, run_scenario

# The source test read the golden-run fixture directory; same file as
# self-contained JSON.
FIXTURE = (
    pathlib.Path(__file__).parent
    / "data"
    / "scenarios"
    / "warpdrivermodel.json"
)


def test_dt_from_config_is_used(tmp_path):
    scenario = load_scenario(str(FIXTURE))
    assert scenario.sim_params["dt"] == 0.05
    out = tmp_path / "wd.sqlite"
    result = run_scenario(scenario, seed=1, every_nth_frame=10, output_path=out)
    assert result.dt == pytest.approx(0.05)
    assert result.frame_rate == pytest.approx(2.0)
    with jps.SqliteTrajectoryLoader(out) as loader:
        (region_id,) = loader.load_region_ids()
        fps = loader.load_region_trajectory(region_id)["fps"]
    assert float(fps) == pytest.approx(2.0)


def test_explicit_dt_overrides_config():
    scenario = load_scenario(str(FIXTURE))
    scenario.max_simulation_time = 1
    result = run_scenario(scenario, seed=1, dt=0.02)
    try:
        assert result.dt == pytest.approx(0.02)
    finally:
        result.cleanup()


def test_invalid_config_dt_raises():
    scenario = load_scenario(str(FIXTURE))
    scenario.sim_params["dt"] = -1
    with pytest.raises(ValueError, match="dt"):
        run_scenario(scenario, seed=1)
