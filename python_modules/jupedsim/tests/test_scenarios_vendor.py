# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for the vendored scenario runner in jupedsim.internal.scenarios."""

import json
import subprocess
import sys
import zipfile

import pytest


def test_import_internal_scenarios():
    import jupedsim.internal.scenarios as s

    assert callable(s.load_scenario)


def test_import_jupedsim_does_not_load_vv_deps():
    code = (
        "import jupedsim, sys; print(sorted(m for m in "
        "('pandas','pedpy','joblib','jupedsim.internal.scenarios') "
        "if m in sys.modules))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        capture_output=True,
        text=True,
    )
    assert out.stdout.strip() == "[]"


_REJECT = "expected a self-contained scenario"
_SQUARE = "POLYGON ((0 0, 10 0, 10 10, 0 10, 0 0))"


def test_load_scenario_rejects_zip_and_dir(tmp_path):
    # Inputs the upstream ZIP and directory loaders accepted (one *.json +
    # one *.wkt), so this fails if either loader comes back.
    from jupedsim.internal.scenarios import load_scenario

    zip_file = tmp_path / "x.zip"
    with zipfile.ZipFile(zip_file, "w") as zf:
        zf.writestr("config.json", "{}")
        zf.writestr("geometry.wkt", _SQUARE)
    directory = tmp_path / "scenario_dir"
    directory.mkdir()
    (directory / "config.json").write_text("{}")
    (directory / "geometry.wkt").write_text(_SQUARE)

    with pytest.raises(ValueError, match=_REJECT):
        load_scenario(zip_file)
    with pytest.raises(ValueError, match=_REJECT):
        load_scenario(directory)


@pytest.mark.parametrize(
    "content",
    [
        {"config": {}},
        {"config": {}, "walkable_area_wkt": ""},
        {"config": {}, "walkable_area_wkt": "  \n"},
        [{"walkable_area_wkt": _SQUARE}],
    ],
    ids=["missing", "empty", "blank", "not-an-object"],
)
def test_load_scenario_requires_walkable_area_wkt(tmp_path, content):
    from jupedsim.internal.scenarios import load_scenario

    path = tmp_path / "scenario.json"
    path.write_text(json.dumps(content))

    with pytest.raises(ValueError, match=_REJECT):
        load_scenario(path)


def test_load_scenario_accepts_self_contained_json(tmp_path):
    from jupedsim.internal.scenarios import load_scenario

    path = tmp_path / "scenario.json"
    path.write_text(json.dumps({"config": {}, "walkable_area_wkt": _SQUARE}))

    scenario = load_scenario(path)

    assert scenario.walkable_area_wkt == _SQUARE
