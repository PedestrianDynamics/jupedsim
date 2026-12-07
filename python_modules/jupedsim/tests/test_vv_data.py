# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for the data of jupedsim.validation_verification."""

import collections
import importlib.resources
import json
import subprocess
import sys

import shapely.wkt

ROW_SLUGS = [
    "imo-1",
    "imo-2",
    "imo-3",
    "imo-4",
    "imo-5",
    "imo-6",
    "imo-7",
    "imo-8",
    "imo-9",
    "imo-10",
    "imo-11",
    "imo-12",
    "rimea-1",
    "rimea-2",
    "rimea-3",
    "rimea-4",
    "rimea-5",
    "rimea-6",
    "rimea-7",
    "rimea-8",
    "rimea-9",
    "rimea-10",
    "rimea-11",
    "rimea-12a",
    "rimea-12b",
    "rimea-12c",
    "rimea-12d",
    "rimea-13",
    "rimea-14",
    "rimea-15",
    "rimea-16",
    "nist-1-1",
    "nist-2-1",
    "nist-2-2-stairs-up",
    "nist-2-2-stairs-down",
    "nist-2-3",
    "nist-2-4",
    "nist-2-5",
    "nist-2-6",
    "nist-2-7",
    "nist-2-8",
    "nist-2-9",
    "nist-2-10",
    "nist-3-1",
    "nist-3-2",
    "nist-3-3",
    "nist-4-1",
    "nist-5-1",
    "nist-5-2",
    "iso-1",
    "iso-2",
    "iso-3",
    "iso-4",
    "iso-5",
    "iso-6",
    "iso-7",
    "iso-8",
    "iso-9",
    "iso-10",
    "iso-11",
    "iso-12",
    "iso-13",
    "iso-14",
    "iso-15",
    "iso-16",
    "iso-17",
    "iso-18",
    "iso-19",
    "iso-20",
    "iso-21",
]


def test_scenario_files():
    root = (
        importlib.resources.files("jupedsim.validation_verification")
        / "scenarios"
    )
    files = [
        f
        for std in root.iterdir()
        if std.is_dir()
        for f in std.iterdir()
        if f.name.endswith(".json")
    ]
    assert len(files) == 60
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        wkt = data["walkable_area_wkt"]
        assert wkt.strip(), f.name
        assert not shapely.wkt.loads(wkt).is_empty, f.name


def test_coverage_slugs():
    from jupedsim.validation_verification._outcome import row_slugs

    slugs = row_slugs()
    assert len(slugs) == 70
    assert len(set(slugs)) == 70
    assert slugs == ROW_SLUGS


def test_expected_outcomes():
    from jupedsim.validation_verification import expected_outcomes
    from jupedsim.validation_verification._outcome import row_slugs

    expected = expected_outcomes()
    assert list(expected) == row_slugs()
    counts = collections.Counter(o.value for o in expected.values())
    assert counts == {"Pass": 52, "Pending": 9, "Scripted": 6, "Fail": 3}
    assert expected_outcomes() is not expected_outcomes()


def test_outcome_values():
    from jupedsim.validation_verification import Outcome

    assert [o.value for o in Outcome] == [
        "Pass",
        "Fail",
        "Scripted",
        "Pending",
        "Not supported",
        "Error",
    ]


def test_import_needs_no_vv_deps():
    code = (
        "import jupedsim.validation_verification, sys; print(sorted(m for m "
        "in ('pandas','pedpy','nbclient','joblib') if m in sys.modules))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        capture_output=True,
        text=True,
    )
    assert out.stdout.strip() == "[]"


def test_rimea16_reference_csv():
    # Read at run time by the RiMEA 16 builder (load_reference_band).
    path = (
        importlib.resources.files("jupedsim.validation_verification")
        / "scenarios"
        / "rimea"
        / "rimea16_percentile_reference.csv"
    )
    rows = [
        line.split(";")
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
    assert rows[1][0].strip() == "RiMEA Test Case 16"
    data = [r for r in rows[5:] if r[0].strip()]
    assert len(data) > 20
    for r in data:
        # German decimal commas and non-breaking spaces, as in the source.
        [float(c.replace("\xa0", "").replace(",", ".")) for c in r[:4]]


def test_import_jupedsim_does_not_load_vv_package():
    code = (
        "import jupedsim, sys; print(sorted(m for m in "
        "('jupedsim.validation_verification','nbclient') "
        "if m in sys.modules))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        capture_output=True,
        text=True,
    )
    assert out.stdout.strip() == "[]"
