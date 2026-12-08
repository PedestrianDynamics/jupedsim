# SPDX-License-Identifier: LGPL-3.0-or-later
"""Shape of the shipped population presets.

Ported from jupedsim-scenarios ``test_population_presets.py``. The
derivation tests there exercise ``scripts/population_presets/derive_presets.py``
of that repository, which is not vendored; only the shipped asset is.
"""

import json
from importlib import resources

from jupedsim.internal.scenarios import load_population_presets


def _packaged():
    path = (
        resources.files("jupedsim.internal.scenarios")
        / "assets"
        / "population_presets.json"
    )
    return json.loads(path.read_text())


def test_load_population_presets_returns_shipped_asset():
    assert load_population_presets() == _packaged()


def test_presets_shape():
    data = _packaged()
    assert set(data["profiles"]) == {
        "general_population",
        "children",
        "young_people",
        "adults",
        "older_adults",
    }
    for pid, p in data["profiles"].items():
        assert p["preset"] == f"rimea4/{pid}@1"
        assert p["radius"] == {
            "mean": 0.2,
            "std": None,
            "distribution": "constant",
        }
        assert set(p["provenance"]) == {
            "desired_speed",
            "age_range",
            "radius",
            "distribution",
        }
        assert p["desired_speed"]["std"] > 0
        assert p["desired_speed"]["distribution"] == "gaussian"
