# SPDX-License-Identifier: LGPL-3.0-or-later
"""Outcome enum and access to coverage.json (internal helpers)."""

import enum
import importlib.resources
import json


class Outcome(enum.Enum):
    """Outcome of a V+V row.

    The value is the label shown in reports and stored in result files.
    """

    PASS = "Pass"
    FAIL = "Fail"
    SCRIPTED = "Scripted"
    PENDING = "Pending"
    NOT_SUPPORTED = "Not supported"
    ERROR = "Error"


def load_coverage() -> dict:
    """Return the parsed ``coverage.json`` of this package (a fresh dict)."""
    text = (importlib.resources.files(__package__) / "coverage.json").read_text(
        encoding="utf-8"
    )
    return json.loads(text)


def row_slugs() -> list[str]:
    """Return the slugs of all V+V rows in coverage order."""
    return [
        test["slug"]
        for standard in load_coverage()["standards"]
        for test in standard["tests"]
    ]
