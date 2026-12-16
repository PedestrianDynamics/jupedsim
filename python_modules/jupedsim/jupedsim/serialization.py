# SPDX-License-Identifier: LGPL-3.0-or-later
"""Serialization/deserialization support

In this file you will find interfaces and implementations to serialize and
deserialize different forms of input / output commonly used.
"""

from __future__ import annotations

import abc
import types
import typing

if typing.TYPE_CHECKING:
    from jupedsim.simulation import Simulation


class TrajectoryWriter(metaclass=abc.ABCMeta):
    """Interface for trajectory writers.

    Writers are context managers: leaving a ``with`` block calls
    :meth:`close`, or :meth:`close_after_error` when the block raises::

        with jps.SqliteTrajectoryWriter(output_file=path) as writer:
            sim = jps.Simulation(..., trajectory_writer=writer)
            while sim.agent_count() > 0:
                sim.iterate()
    """

    def __enter__(self) -> typing.Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: types.TracebackType | None,
    ) -> None:
        if exc_type is None:
            self.close()
        else:
            self.close_after_error()

    def close(self) -> None:
        """Write all buffered data and release the writer's resources.

        Called when leaving a ``with`` block. Must be safe to call more than
        once. Does nothing by default; override it if the writer buffers data
        or holds resources such as open files.
        """

    def close_after_error(self) -> None:
        """Close after an exception ended the ``with`` block.

        Called instead of :meth:`close`. The error is still propagating, so do only what keeps the output
        usable and skip expensive extras. Calls :meth:`close` by default.
        """
        self.close()

    @abc.abstractmethod
    def begin_writing(self, simulation: Simulation) -> None:
        """Write what is written once, before the first iteration, such as metadata.

        Args:
            simulation: The simulation to read from.
        """
        raise NotImplementedError

    @abc.abstractmethod
    def write_iteration_state(self, simulation: Simulation) -> None:
        """Write the state of the simulation after an iteration.

        Called once before the first iteration and after every iteration. Skip
        the iterations :meth:`every_nth_frame` leaves out.

        Args:
            simulation: The simulation to read from.
        """
        raise NotImplementedError

    @abc.abstractmethod
    def every_nth_frame(self) -> int:
        """Iterations between two recorded frames."""

    class Error(Exception):
        """Error raised by a trajectory writer."""

        pass
