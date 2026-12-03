# SPDX-License-Identifier: LGPL-3.0-or-later
import os
import pathlib
import subprocess
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).parents[3]
EXAMPLES_DIR = REPO_ROOT / "examples"
TOPICS = ("basics", "geometry", "agents", "routing", "models", "output")
# Recipes live beside their pages in the documentation.
DOCS_DIR = REPO_ROOT / "jupedsim.org" / "docs"
DOCS_SCRIPTS = ("cookbook/*/*.py", "pedestrian_models/*.py")
EXAMPLES = sorted(
    [path for topic in TOPICS for path in EXAMPLES_DIR.glob(f"{topic}_*.py")]
    + [path for pattern in DOCS_SCRIPTS for path in DOCS_DIR.glob(pattern)]
)
# The end of a line a script must print, for scripts that promise a result.
ALL_AGENTS_LEFT = ": 0 agents still inside"
EXPECTED_OUTPUT = {
    "cookbook/basics/minimal_simulation": [ALL_AGENTS_LEFT],
    "cookbook/basics/time_and_output": [
        "Stopped at t = 5.00 s after 500 iterations of 0.01 s; 4 agents left"
    ],
    "cookbook/basics/errors": ["0 agents in the simulation"],
    "cookbook/geometry/obstacles": [ALL_AGENTS_LEFT],
    "cookbook/geometry/from_wkt": [ALL_AGENTS_LEFT],
    "cookbook/geometry/multi_level": [ALL_AGENTS_LEFT],
    "cookbook/agents/change_state": [ALL_AGENTS_LEFT],
    "cookbook/agents/add_and_remove": ["13 agents still walking at the end"],
    "cookbook/output/custom_writer": ["frame,id,x,y,z,region_id"],
    "cookbook/routing/round_robin": ["Agents per exit: east 8, north 4"],
    "cookbook/routing/least_targeted": ["Agents per exit: east 6, west 6"],
    "cookbook/routing/first_target": [
        "from_b heads for B",
        "jumper now heads for exit",
    ],
    "cookbook/routing/direct_steering": ["0 agents still inside"],
    "cookbook/routing/travel_times": ["Same as the live grid: True"],
    "cookbook/routing/shortest_path": ["Is (9, 2) walkable? False"],
    "cookbook/models/custom_python": [ALL_AGENTS_LEFT],
    "pedestrian_models/collision_free_speed": [ALL_AGENTS_LEFT],
    "pedestrian_models/anticipation_velocity": [ALL_AGENTS_LEFT],
    "pedestrian_models/generalized_centrifugal_force": [ALL_AGENTS_LEFT],
    "pedestrian_models/social_force": [ALL_AGENTS_LEFT],
    "pedestrian_models/warp_driver": [ALL_AGENTS_LEFT],
}


def _example_id(path):
    if path.is_relative_to(DOCS_DIR):
        return path.relative_to(DOCS_DIR).with_suffix("").as_posix()
    return path.stem


def test_examples_are_found():
    assert len(EXAMPLES) > len(TOPICS)


def test_expected_output_names_existing_examples():
    assert set(EXPECTED_OUTPUT) <= {_example_id(path) for path in EXAMPLES}


@pytest.mark.parametrize("example", EXAMPLES, ids=_example_id)
def test_example_runs(example, tmp_path):
    result = subprocess.run(
        [sys.executable, str(example)],
        cwd=tmp_path,
        env={**os.environ, "MPLBACKEND": "Agg"},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    printed = result.stdout.splitlines()
    for end in EXPECTED_OUTPUT.get(_example_id(example), []):
        assert any(line.endswith(end) for line in printed), result.stdout
