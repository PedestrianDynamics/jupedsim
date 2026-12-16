import re
import time

import jupedsim as jps
import pytest

TRACING_FUNCTIONS = [
    "enable_tracing",
    "disable_tracing",
    "is_tracing_enabled",
    "start_trace_event",
    "end_trace_event",
    "dump_traces",
]


@pytest.mark.parametrize("name", TRACING_FUNCTIONS)
def test_tracing_functions_are_native(name):
    assert getattr(jps.pyjupedsim, name) is getattr(jps, name)
    assert getattr(jps.pyjupedsim, name).__doc__
    assert name in jps.__all__


def test_is_tracing_enabled_follows_enable_and_disable():
    jps.enable_tracing()
    try:
        assert jps.is_tracing_enabled()
    finally:
        jps.disable_tracing()
    assert not jps.is_tracing_enabled()


def test_profiler_class_is_gone():
    assert not hasattr(jps, "Profiler")


def test_trace_event_balanced_when_body_raises(monkeypatch, tmp_path):
    import jupedsim.internal.tracing as tracing

    calls = []
    start = tracing.start_trace_event
    end = tracing.end_trace_event

    def record_start(name):
        calls.append("start")
        start(name)

    def record_end():
        calls.append("end")
        end()

    monkeypatch.setattr(tracing, "start_trace_event", record_start)
    monkeypatch.setattr(tracing, "end_trace_event", record_end)

    @tracing.trace_event
    def fails():
        raise RuntimeError("decorated")

    jps.enable_tracing()
    try:
        with pytest.raises(RuntimeError, match="decorated"):
            fails()
        with pytest.raises(RuntimeError, match="region"):
            with tracing.trace_event("region"):
                raise RuntimeError("region")
        assert calls == ["start", "end", "start", "end"]
        assert jps.is_tracing_enabled()
        out_file = tmp_path / "trace_out.ptrace"
        jps.dump_traces(str(out_file))
    finally:
        jps.disable_tracing()
    assert out_file.stat().st_size > 0


def _shares_in_percent(printed_timer):
    return [
        float(share) for share in re.findall(r"\(\s*([\d.]+)%\)", printed_timer)
    ]


def test_printing_the_timer_keeps_it_running():
    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(0, 0), (20, 0), (20, 20), (0, 20)], height=0.0
    )
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModel(),
        geometry=surface.build(),
        timer_log_level=1,
    )
    for x in range(1, 19):
        sim.add_agent(room.at(x, 2), steer_to=room.at(x, 18))
    for _ in range(20):
        sim.iterate()
    assert "Total Iteration" in str(sim.timer)
    for _ in range(100):
        sim.iterate()

    shares = _shares_in_percent(str(sim.timer))
    assert shares
    assert max(shares) <= 100


def test_profiler_integration_with_cpp_extension(tmp_path):
    """
    Integration test: exercise the real C++ Trace/Profiler API.
    """
    try:
        import jupedsim.internal.tracing as tracing
    except Exception:
        pytest.fail("jupedsim.internal.tracing not importable")

    # enable/disable shouldn't raise
    jps.enable_tracing()
    jps.disable_tracing()

    # push/pop probes
    jps.start_trace_event("integration_probe")

    time.sleep(0.001)
    jps.end_trace_event()

    @tracing.trace_event
    def sleep():
        time.sleep(0.001)

    sleep()

    with tracing.trace_event("test_region"):
        time.sleep(0.001)

    # dump to a temp file; some backends may not write immediately but should accept the call
    out_file = tmp_path / "trace_out.ptrace"
    jps.dump_traces(str(out_file))
