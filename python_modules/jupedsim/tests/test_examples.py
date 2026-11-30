# SPDX-License-Identifier: LGPL-3.0-or-later
import os
import pathlib
import subprocess
import sys

import pytest

EXAMPLES_DIR = pathlib.Path(__file__).parents[3] / "examples"
TOPICS = ("basics", "geometry", "agents", "routing", "models", "output")
EXAMPLES = sorted(
    path for topic in TOPICS for path in EXAMPLES_DIR.glob(f"{topic}_*.py")
)


def test_examples_are_found():
    assert len(EXAMPLES) > len(TOPICS)


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda path: path.stem)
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
