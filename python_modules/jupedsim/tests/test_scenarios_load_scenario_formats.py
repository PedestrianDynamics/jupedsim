# SPDX-License-Identifier: LGPL-3.0-or-later
"""``load_scenario`` accepts self-contained JSON only.

Ported from jupedsim-scenarios ``test_load_scenario_formats.py``: the ZIP
and directory-pair forms are not supported here (design Decision 3), so
their positive tests are replaced by tests that the old shapes are refused.
"""

from __future__ import annotations

import json
import pathlib
import zipfile

import pytest
from jupedsim.internal.scenarios import load_scenario

FIXTURE = (
    pathlib.Path(__file__).parent
    / "data"
    / "scenarios"
    / "corridor_simple.json"
)


def test_load_self_contained_json():
    s = load_scenario(str(FIXTURE))
    assert s.walkable_area_wkt.startswith("POLYGON")
    assert s.model_type == "CollisionFreeSpeedModel"
    assert s.seed == 42


def test_load_self_contained_json_without_walkable_area_wkt_raises(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"config": {}}))
    with pytest.raises(ValueError, match="walkable_area_wkt"):
        load_scenario(str(bad))


def test_load_zip_is_refused(tmp_path):
    data = json.loads(FIXTURE.read_text())
    wkt = data.pop("walkable_area_wkt")
    archive = tmp_path / "scenario.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("scenario.json", json.dumps(data))
        zf.writestr("geometry.wkt", wkt)
    with pytest.raises(ValueError, match="self-contained scenario .json"):
        load_scenario(str(archive))


def test_load_directory_is_refused(tmp_path):
    data = json.loads(FIXTURE.read_text())
    wkt = data.pop("walkable_area_wkt")
    (tmp_path / "scenario.json").write_text(json.dumps(data))
    (tmp_path / "geometry.wkt").write_text(wkt)
    with pytest.raises(ValueError, match="self-contained scenario .json"):
        load_scenario(str(tmp_path))
