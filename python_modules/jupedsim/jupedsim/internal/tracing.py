# SPDX-License-Identifier: LGPL-3.0-or-later

import functools
from contextlib import contextmanager

from jupedsim.pyjupedsim import _Simulation, end_trace_event, start_trace_event


class Timer:
    """Measures how long the parts of a simulation take.

    Get it from :attr:`~jupedsim.Simulation.timer` and print it: the table lists
    each part with its share of the total time. Which parts are measured is set
    by ``timer_log_level`` of :class:`~jupedsim.Simulation`.
    """

    def __init__(self, sim_object: _Simulation, timer_log_level: int = 0):
        self._obj = sim_object
        self._obj.set_timer_log_level(timer_log_level)
        self._obj.push_timer("Total Simulation Time", 0)

    def __repr__(self) -> str:
        """Prints the timer entries to the console. Only the contributions with more than 0.01% are printed."""
        timer_dict = self._obj.get_durations()
        if timer_dict.get("Total Simulation Time") is not None:
            ref = timer_dict["Total Simulation Time"]
            timer_dict.pop("Total Simulation Time")
        else:
            ref = timer_dict.get("Total Iteration")
            timer_dict.pop("Total Iteration")
        out = f"JuPedSim Timings:\n{'-' * 53}\n"
        for name, duration in timer_dict.items():
            if duration / ref * 100 < 0.01:
                continue
            out += f"{name:<30}| {duration / 1000000:8.2f} s ({duration / ref * 100:5.2f}%)\n"

        out += "-----------------------------------------------------\n"
        out += f"{('Total Simulation Time'):<30}| {ref / 1000000:8.2f} s\n"
        out += ""
        return out


def trace_event(func=None, *, name=None):
    """Use as either a decorator or a context-manager factory.

    Usages supported:
      @trace_event
      def f(...): ...

      @trace_event(name="custom-name")
      def f(...): ...

      with trace_event("initialisation"):
          ...
    """

    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if name is None:
                event_name = f"{fn.__name__}()"
            else:
                event_name = f"{name}()"
            start_trace_event(event_name)
            try:
                return fn(*args, **kwargs)
            finally:
                end_trace_event()

        return wrapper

    if callable(func):
        return decorator(func)
    elif func is None:
        return decorator

    @contextmanager
    def trace_region(name):
        start_trace_event(name)
        try:
            yield
        finally:
            end_trace_event()

    return trace_region(func)
