# SPDX-License-Identifier: LGPL-3.0-or-later
"""``ScenarioResult`` on SQLite trajectories: DataFrame, frame rate, deps."""

from __future__ import annotations

import subprocess
import sys

import jupedsim as jps
import numpy as np
import pytest
from jupedsim.internal.scenarios import run_scenario


@pytest.fixture(scope="module")
def corridor_result(request):
    scenario = request.getfixturevalue("corridor_scenario")
    result = run_scenario(scenario, seed=42, every_nth_frame=5)
    yield result
    result.cleanup()


@pytest.fixture(scope="module")
def corridor_scenario():
    # Module-scoped copy of the conftest fixture for the shared run.
    import json
    import pathlib

    from jupedsim.internal.scenarios import Scenario

    path = pathlib.Path(__file__).parent / "data" / "scenarios"
    path = path / "corridor_simple.json"
    data = json.loads(path.read_text())
    sim_params = data["config"]["simulation_settings"]["simulationParams"]
    sim_params.setdefault("max_simulation_time", 60)
    return Scenario(
        raw=data,
        walkable_area_wkt=data["walkable_area_wkt"],
        model_type=sim_params.get("model_type", "CollisionFreeSpeedModel"),
        seed=data.get("seed", 42),
        sim_params=dict(sim_params),
        source_path=str(path),
    )


def test_trajectory_dataframe_columns_and_dtypes(corridor_result):
    df = corridor_result.trajectory_dataframe()
    assert list(df.columns) == ["id", "frame", "x", "y", "ori_x", "ori_y"]
    assert len(df) > 0
    for column in ("id", "frame"):
        assert df[column].dtype == np.int64
    for column in ("x", "y", "ori_x", "ori_y"):
        assert df[column].dtype == np.float64
    assert not df.isna().any().any()
    # One row per (agent, recorded frame).
    assert not df.duplicated(["id", "frame"]).any()


def test_trajectory_dataframe_matches_file(corridor_result):
    df = corridor_result.trajectory_dataframe()
    with jps.SqliteTrajectoryLoader(corridor_result.trajectory_file) as loader:
        (region,) = loader.load_region_ids()
        raw = loader.load_region_trajectory(region)["frame"]["data"]
    assert len(df) == len(raw)
    merged = df.sort_values(["frame", "id"]).reset_index(drop=True)
    order = np.lexsort((raw["id"], raw["frame"]))
    np.testing.assert_array_equal(merged["id"], raw["id"][order])
    np.testing.assert_array_equal(merged["frame"], raw["frame"][order])
    np.testing.assert_array_equal(merged["x"], raw["x"][order])
    np.testing.assert_array_equal(merged["y"], raw["y"][order])


def test_orientation_follows_displacement(corridor_result):
    df = corridor_result.trajectory_dataframe().sort_values(["id", "frame"])
    norm = np.hypot(df["ori_x"], df["ori_y"])
    # Unit vectors (every corridor agent moves).
    np.testing.assert_allclose(norm, 1.0, atol=1e-9)
    for _, agent in df.groupby("id"):
        dx = np.diff(agent["x"].to_numpy())
        dy = np.diff(agent["y"].to_numpy())
        moved = np.hypot(dx, dy) > 0
        ori = agent[["ori_x", "ori_y"]].to_numpy()[1:][moved]
        step = np.column_stack([dx, dy])[moved]
        step /= np.linalg.norm(step, axis=1)[:, None]
        np.testing.assert_allclose(ori, step, atol=1e-9)
    # The corridor exit is in +x.
    assert (df["ori_x"] > 0).mean() > 0.9


def test_frame_rate_matches_file(corridor_result):
    with jps.SqliteTrajectoryLoader(corridor_result.trajectory_file) as loader:
        (region,) = loader.load_region_ids()
        fps = loader.load_region_trajectory(region)["fps"]
    assert isinstance(corridor_result.frame_rate, float)
    assert corridor_result.frame_rate == pytest.approx(fps)
    assert corridor_result.frame_rate == pytest.approx(
        1.0 / (corridor_result.dt * 5)
    )


def test_metrics_shape(corridor_result):
    metrics = corridor_result.metrics
    for key in (
        "success",
        "evacuation_time",
        "total_agents",
        "agents_evacuated",
        "agents_remaining",
        "frame_rate",
        "dt",
        "seed",
    ):
        assert key in metrics, key
    assert corridor_result.success
    assert corridor_result.total_agents == corridor_result.agents_evacuated
    assert corridor_result.agents_remaining == 0
    assert corridor_result.evacuation_time > 0


def test_orientation_of_standing_agent():
    import pandas as pd
    from jupedsim.internal.scenarios.runner import _with_orientation

    df = pd.DataFrame(
        {
            "id": [1, 1, 1, 1, 2, 2],
            "frame": [0, 1, 2, 3, 0, 1],
            "x": [0.0, 1.0, 1.0, 1.0, 5.0, 5.0],
            "y": [0.0, 0.0, 0.0, 1.0, 5.0, 5.0],
        }
    )
    out = _with_orientation(df)
    # First frame takes the first displacement; standing keeps the last
    # direction; an agent that never moves gets (0, 0).
    assert out["ori_x"].tolist() == [1.0, 1.0, 1.0, 0.0, 0.0, 0.0]
    assert out["ori_y"].tolist() == [0.0, 0.0, 0.0, 1.0, 0.0, 0.0]


@pytest.mark.parametrize(
    "module, call",
    [
        (
            "pandas",
            "ScenarioResult(metrics={}, trajectory_file=f).trajectory_dataframe()",
        ),
        (
            "pedpy",
            "ScenarioResult(metrics={}, trajectory_file=f).as_pedpy_trajectory()",
        ),
        ("pandas", "SweepResult(trials=[]).to_dataframe()"),
        ("joblib", "run_sweep(scenario, seeds=[1, 2], workers=2)"),
        ("matplotlib", "scenario.plot()"),
    ],
)
def test_missing_vv_dependency_names_extra(tmp_path, module, call):
    # The dependency is hidden in a fresh interpreter; importing the
    # internal package works, first use raises an ImportError naming
    # the jupedsim[vv] extra.
    f = tmp_path / "t.sqlite"
    f.write_bytes(b"")
    code = f"""
import sys
sys.modules[{module!r}] = None
import pathlib
from jupedsim.internal.scenarios import (
    ScenarioResult, SweepResult, load_scenario, run_sweep,
)
scenario = load_scenario(pathlib.Path({str(_corridor_path())!r}))
f = {str(f)!r}
try:
    {call}
except ImportError as exc:
    print("IMPORTERROR", exc)
"""
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stderr
    assert "IMPORTERROR" in proc.stdout, proc.stdout
    assert 'pip install "jupedsim[vv]"' in proc.stdout
    assert module in proc.stdout


def test_require_keeps_import_error_of_installed_package(tmp_path, monkeypatch):
    # An installed package that fails to import is not reported as
    # "not installed": its own error reaches the caller unchanged.
    from jupedsim.internal.scenarios._deps import require

    pkg = tmp_path / "vv_broken_pkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("import vv_missing_subdependency\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(ModuleNotFoundError) as excinfo:
        require("vv_broken_pkg")
    assert excinfo.value.name == "vv_missing_subdependency"
    assert "jupedsim[vv]" not in str(excinfo.value)


def test_require_names_extra_for_missing_package():
    from jupedsim.internal.scenarios._deps import require

    with pytest.raises(ImportError, match=r"jupedsim\[vv\]"):
        require("vv_not_installed_pkg.sub")


def test_import_internal_scenarios_needs_no_vv_dependency():
    code = """
import sys
for name in ("pandas", "pedpy", "joblib", "matplotlib", "scipy"):
    sys.modules[name] = None
import jupedsim.internal.scenarios
print("OK")
"""
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "OK"


def _corridor_path():
    import pathlib

    return (
        pathlib.Path(__file__).parent
        / "data"
        / "scenarios"
        / "corridor_simple.json"
    )
