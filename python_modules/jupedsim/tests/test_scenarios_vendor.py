# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for the vendored scenario runner in jupedsim.internal.scenarios."""

import json
import subprocess
import sys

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


def test_load_scenario_rejects_zip_and_dir(tmp_path):
    from jupedsim.internal.scenarios import load_scenario

    zip_file = tmp_path / "x.zip"
    zip_file.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    directory = tmp_path / "scenario_dir"
    directory.mkdir()
    (directory / "config.json").write_text("{}")

    with pytest.raises(ValueError):
        load_scenario(zip_file)
    with pytest.raises(ValueError):
        load_scenario(directory)


def test_load_scenario_requires_walkable_area_wkt(tmp_path):
    from jupedsim.internal.scenarios import load_scenario

    path = tmp_path / "scenario.json"
    path.write_text(json.dumps({"config": {}}))

    with pytest.raises(ValueError):
        load_scenario(path)
