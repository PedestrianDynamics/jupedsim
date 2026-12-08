# SPDX-License-Identifier: LGPL-3.0-or-later
"""
NIST TN 1822 Verif.2.8 - Horizontal counter-flows.

100 agents move from room 1 to room 2 along a 10 m x 2 m corridor; a second
population moves simultaneously in the opposite direction. The test sweeps the
counterflow population size: 0, 10, 50, 100. The four base scenarios are
stored as separate packaged scenario files.

Ported from ``standards/nist/scenario_builders/nist2_8_counterflow.py`` of
jupedsim-web-community (7e7bd6f); the ZIPs are now the packaged JSON files
``scenario_path("nist", "nist-2-8-counterflow-<n>")`` and the branch field
``scenario_zip`` is ``scenario_file``. Internal, no API guarantees.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from jupedsim.internal.validation_verification.helpers import scenario_path


@dataclass(frozen=True)
class CounterflowBranch:
    label: str
    counterflow_agents: int
    scenario_file: Path


def load_branches() -> list[CounterflowBranch]:
    return [
        CounterflowBranch(
            f"counterflow={n}",
            n,
            scenario_path("nist", f"nist-2-8-counterflow-{n}"),
        )
        for n in (0, 10, 50, 100)
    ]
