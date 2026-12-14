# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for run_sweep.

Split into:
- Pure-logic tests that don't need jupedsim (cartesian product, validation,
  dataframe shape with stub trials).
- One end-to-end test that does need jupedsim — gated with importorskip.
"""

from __future__ import annotations

import json
import pathlib

import pytest
from jupedsim.internal.scenarios import sweep as sweep_module
from jupedsim.internal.scenarios.runner import ScenarioResult
from jupedsim.internal.scenarios.sweep import (
    SweepResult,
    Trial,
    _iter_axis_combinations,
    _validate_axes,
    run_sweep,
)

FIXTURES = pathlib.Path(__file__).parent / "data" / "scenarios"


# --- pure-logic ------------------------------------------------------------


def test_cartesian_product_order():
    combos = list(_iter_axis_combinations({"a": [1, 2], "b": ["x", "y", "z"]}))
    assert len(combos) == 6
    # Inner axis ("b") varies fastest.
    assert combos[:3] == [
        {"a": 1, "b": "x"},
        {"a": 1, "b": "y"},
        {"a": 1, "b": "z"},
    ]


def test_empty_axes_yields_one_empty_combo():
    combos = list(_iter_axis_combinations({}))
    assert combos == [{}]


def test_validate_axes_rejects_missing_apply():
    with pytest.raises(ValueError, match="without an entry"):
        _validate_axes({"v0": [0.8]}, {})


def test_validate_axes_rejects_extra_apply():
    with pytest.raises(ValueError, match="not declared"):
        _validate_axes({}, {"v0": lambda s, v: None})


def test_validate_axes_rejects_empty_axis_values():
    with pytest.raises(ValueError, match="no values"):
        _validate_axes({"v0": []}, {"v0": lambda s, v: None})


def test_sweep_result_to_dataframe_shape():
    pytest.importorskip("pandas")
    trials = [
        Trial(
            index=i,
            axis_values={"v0": v},
            seed=42,
            result=ScenarioResult(
                metrics={
                    "success": True,
                    "evacuation_time": 10.0 + i,
                    "total_agents": 5,
                    "agents_evacuated": 5,
                    "agents_remaining": 0,
                    "seed": 42,
                },
                trajectory_file=None,
            ),
        )
        for i, v in enumerate([0.8, 1.2, 1.6])
    ]
    sweep = SweepResult(trials=trials, axes={"v0": [0.8, 1.2, 1.6]}, seeds=[42])
    df = sweep.to_dataframe()

    assert list(df.columns) == [
        "v0",
        "seed",
        "trial_index",
        "success",
        "evacuation_time",
        "total_agents",
        "agents_evacuated",
        "agents_remaining",
        "trajectory_path",
    ]
    assert len(df) == 3
    assert df["v0"].tolist() == [0.8, 1.2, 1.6]
    assert df["success"].all()


def test_sweep_result_save_roundtrip(tmp_path):
    trials = [
        Trial(
            index=0,
            axis_values={"v0": 1.2},
            seed=7,
            result=ScenarioResult(
                metrics={"seed": 7, "success": True}, trajectory_file=None
            ),
        )
    ]
    sweep = SweepResult(trials=trials, axes={"v0": [1.2]}, seeds=[7])
    out = tmp_path / "sweep.json"
    sweep.save(out)
    data = json.loads(out.read_text())
    assert data["axes"] == {"v0": [1.2]}
    assert data["seeds"] == [7]
    assert data["trials"][0]["axis_values"] == {"v0": 1.2}


def test_sweep_result_load_reattaches_metadata(tmp_path):
    # Save / load roundtrip rebuilds the SweepResult with the same
    # axes, seeds, trials, and metrics. Sqlite paths are preserved
    # verbatim — missing files raise on demand, not at load.
    original = SweepResult(
        trials=[
            Trial(
                index=0,
                axis_values={"v0": 1.2},
                seed=7,
                result=ScenarioResult(
                    metrics={
                        "seed": 7,
                        "success": True,
                        "evacuation_time": 12.34,
                        "total_agents": 5,
                        "agents_evacuated": 5,
                        "agents_remaining": 0,
                    },
                    trajectory_file="/nonexistent/path.h5",
                ),
            ),
            Trial(
                index=1,
                axis_values={"v0": 1.5},
                seed=8,
                result=ScenarioResult(
                    metrics={
                        "seed": 8,
                        "success": False,
                        "evacuation_time": 0.0,
                        "total_agents": 5,
                        "agents_evacuated": 0,
                        "agents_remaining": 5,
                    },
                    trajectory_file=None,
                ),
            ),
        ],
        axes={"v0": [1.2, 1.5]},
        seeds=[7, 8],
    )
    out = tmp_path / "sweep.json"
    original.save(out)

    reloaded = SweepResult.load(out)
    assert reloaded.axes == {"v0": [1.2, 1.5]}
    assert reloaded.seeds == [7, 8]
    assert len(reloaded.trials) == 2
    assert reloaded.trials[0].axis_values == {"v0": 1.2}
    assert reloaded.trials[0].seed == 7
    assert reloaded.trials[0].result.success is True
    assert reloaded.trials[0].result.evacuation_time == 12.34
    assert reloaded.trials[0].result.trajectory_file == "/nonexistent/path.h5"
    assert reloaded.trials[1].result.trajectory_file is None


def test_sweep_result_supports_indexing_and_slicing():
    # R3.9: SweepResult[i] / SweepResult[a:b] just delegate to the
    # underlying trials list.
    trials = [
        Trial(
            index=i,
            axis_values={"v0": v},
            seed=42,
            result=ScenarioResult(
                metrics={"seed": 42, "success": True}, trajectory_file=None
            ),
        )
        for i, v in enumerate([0.8, 1.2, 1.6])
    ]
    sweep = SweepResult(trials=trials, axes={"v0": [0.8, 1.2, 1.6]}, seeds=[42])
    assert sweep[0] is trials[0]
    assert sweep[-1] is trials[-1]
    assert sweep[1:].count(trials[1]) == 1
    assert len(sweep[1:]) == 2


def test_trial_no_success_proxy_use_result():
    # R3.6: Trial.success was removed; trial.result.success is the
    # single canonical path.
    t = Trial(
        index=0,
        axis_values={"v0": 1.2},
        seed=42,
        result=ScenarioResult(
            metrics={"success": True, "seed": 42}, trajectory_file=None
        ),
    )
    assert not hasattr(t, "success")
    assert t.result.success is True


def test_sweep_cleanup_returns_removed_count(tmp_path):
    real_a = tmp_path / "a.h5"
    real_b = tmp_path / "b.h5"
    real_a.write_bytes(b"")
    real_b.write_bytes(b"")
    trials = [
        Trial(
            index=i,
            axis_values={"v0": 1.0},
            seed=0,
            result=ScenarioResult(metrics={}, trajectory_file=path),
        )
        for i, path in enumerate([str(real_a), str(real_b), None])
    ]
    sweep = SweepResult(trials=trials, axes={"v0": [1.0]}, seeds=[0])
    # Two real files removed; the third trial without a trajectory file contributes 0.
    assert sweep.cleanup() == 2
    assert not real_a.exists() and not real_b.exists()
    # Idempotent: a second call finds nothing left to remove.
    assert sweep.cleanup() == 0


def test_workers_negative_raises(corridor_scenario):
    with pytest.raises(ValueError, match="workers must be >= 0"):
        run_sweep(corridor_scenario, workers=-1)


def test_run_sweep_parallel_matches_sequential(corridor_scenario, tmp_path):
    """Two-worker run produces the same per-trial outcomes as the sequential path."""
    seq = run_sweep(
        corridor_scenario,
        seeds=[1, 2, 3],
        output_dir=tmp_path / "seq",
        workers=1,
    )
    par = run_sweep(
        corridor_scenario,
        seeds=[1, 2, 3],
        output_dir=tmp_path / "par",
        workers=2,
    )
    try:
        # Both runs return trials in plan order, indexed identically.
        assert [t.index for t in seq.trials] == [0, 1, 2]
        assert [t.index for t in par.trials] == [0, 1, 2]
        # Determinism check: same seed → same evacuation_time on a deterministic scenario.
        seq_times = [t.result.evacuation_time for t in seq.trials]
        par_times = [t.result.evacuation_time for t in par.trials]
        assert seq_times == par_times
    finally:
        seq.cleanup()
        par.cleanup()


# --- end-to-end ------------------------------------------------------------


def test_run_sweep_seed_only_replicates(corridor_scenario, tmp_path):
    sweep = run_sweep(corridor_scenario, seeds=[1, 2, 3], output_dir=tmp_path)

    assert len(sweep) == 3
    seen_seeds = [t.seed for t in sweep.trials]
    assert seen_seeds == [1, 2, 3]
    trajectory_paths = [
        pathlib.Path(t.result.trajectory_file) for t in sweep.trials
    ]
    for t, p in zip(sweep.trials, trajectory_paths, strict=True):
        assert t.result.success, t.result.metrics.get("message")
        assert p.exists()

    sweep.cleanup()
    for p in trajectory_paths:
        assert not p.exists()


def test_run_sweep_axis_isolation(corridor_scenario, tmp_path):
    """Mutations to one trial's scenario copy must not leak to other trials."""
    dist_id = next(iter(corridor_scenario.distributions))

    def _count(scenario) -> int:
        return scenario.distributions[dist_id]["parameters"]["number"]

    original_count = _count(corridor_scenario)
    seen_counts: list[int] = []

    def apply_count(scenario, value):
        # Each trial's scenario must start at the base count — confirms .copy() isolation.
        seen_counts.append(_count(scenario))
        scenario.set_agent_count(dist_id, value)

    sweep = run_sweep(
        corridor_scenario,
        axes={"count": [original_count, original_count + 1]},
        apply={"count": apply_count},
        seeds=[42],
        output_dir=tmp_path,
    )

    assert seen_counts == [original_count, original_count]
    assert _count(corridor_scenario) == original_count
    assert len(sweep) == 2
    sweep.cleanup()


# --- failing trials --------------------------------------------------------


def _overfill(scenario, value):
    # Bypass scale_agents so the run itself raises at placement.
    dist_id = next(iter(scenario.distributions))
    scenario.distributions[dist_id]["parameters"]["number"] = value


@pytest.mark.parametrize("workers", [1, 2])
def test_run_sweep_records_raising_trial_as_failure(
    corridor_scenario, tmp_path, workers
):
    sweep = run_sweep(
        corridor_scenario,
        axes={"count": [5, 100_000]},
        apply={"count": _overfill},
        seeds=[1],
        output_dir=tmp_path,
        workers=workers,
    )
    try:
        assert [t.index for t in sweep.trials] == [0, 1]
        ok, failed = sweep.trials
        assert ok.result.success
        assert not failed.result.success
        assert failed.result.metrics["status"] == "error"
        assert "jps-distributions_0" in failed.result.metrics["message"]
        assert failed.result.trajectory_file is None
        assert failed.seed == 1
        sweep.save(tmp_path / "sweep.json")
        reloaded = SweepResult.load(tmp_path / "sweep.json")
        assert [t.result.success for t in reloaded.trials] == [True, False]
    finally:
        sweep.cleanup()


# --- live progress ---------------------------------------------------------


def _set_dt(scenario, value):
    scenario.sim_params["dt"] = value


def test_run_sweep_parallel_progress_is_live(corridor_scenario, tmp_path):
    """With two workers, ``progress`` fires as trials complete, not once
    every trial is in.

    The plan is two fast trials (dt=0.01) followed by two slow ones
    (dt=0.002, about five times the iterations). The first callback
    fires when the fast pair completes, while the slow pair is still
    running; the sweep returns at least one slow trial later. A callback
    that only fires after the whole sweep would land within milliseconds
    of the return.
    """
    import time

    ticks: list[tuple[int, float]] = []

    def _progress(done, total, payload):
        ticks.append((done, time.perf_counter()))
        assert total == 4

    sweep = run_sweep(
        corridor_scenario,
        axes={"dt": [0.01, 0.002]},
        apply={"dt": _set_dt},
        seeds=[1, 2],
        output_dir=tmp_path,
        workers=2,
        progress=_progress,
    )
    finished = time.perf_counter()
    try:
        assert [done for done, _ in ticks] == [1, 2, 3, 4]
        assert [t.result.metrics["dt"] for t in sweep.trials] == [
            0.01,
            0.01,
            0.002,
            0.002,
        ]
        assert all(t.result.success for t in sweep.trials)
        assert finished - ticks[0][1] > 0.5
    finally:
        sweep.cleanup()


@pytest.mark.parametrize("from_factory", [False, True])
def test_sequential_progress_is_live(
    corridor_scenario, monkeypatch, from_factory
):
    """``progress`` fires after each trial, before the next one starts."""
    events = []

    def _run_trial(scenario, *, seed, **_):
        events.append(f"run {seed}")
        return ScenarioResult(metrics={"seed": seed})

    def _progress(done, total, payload):
        events.append(f"progress {done}/{total}")

    monkeypatch.setattr(sweep_module, "_run_trial", _run_trial)
    if from_factory:
        sweep_module.run_sweep_from_factory(
            lambda _: corridor_scenario,
            trials=[{"a": 1}],
            seeds=[1, 2],
            progress=_progress,
        )
    else:
        run_sweep(corridor_scenario, seeds=[1, 2], progress=_progress)
    assert events == ["run 1", "progress 1/2", "run 2", "progress 2/2"]
