# SPDX-License-Identifier: LGPL-3.0-or-later
"""Verification and validation (V+V) of JuPedSim against published standards.

Experimental: the API may change without notice.
"""

from jupedsim.validation_verification._expected import EXPECTED as _EXPECTED
from jupedsim.validation_verification._outcome import Outcome
from jupedsim.validation_verification._records import (
    check,
    not_supported,
    outcome,
    pending,
)

__all__ = [
    "Outcome",
    "check",
    "expected_outcomes",
    "not_supported",
    "outcome",
    "pending",
]


def expected_outcomes() -> dict[str, Outcome]:
    """Return the expected outcome of every V+V row.

    The expected outcomes are those of the published V+V run of 2026-11-19
    against jupedsim 1.4.2.

    Returns:
        A new dict mapping each row slug to its expected outcome, in
        coverage order.
    """
    return dict(_EXPECTED)
