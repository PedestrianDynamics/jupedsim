# SPDX-License-Identifier: LGPL-3.0-or-later
"""``Scenario.plot(show_journeys=...)`` journey overlay.

Journeys are drawn as curved arrows connecting the centroids of the elements
in each journey's stage sequence. The RiMEA 16 notebook draws its report
figure with this method.
"""

from __future__ import annotations

import pathlib

import jupedsim
import matplotlib
import pytest
from jupedsim.internal.scenarios import load_scenario

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.text import Annotation  # noqa: E402

RIMEA_16 = (
    pathlib.Path(jupedsim.__file__).parent
    / "validation_verification"
    / "scenarios"
    / "rimea"
    / "rimea-16-low-density.json"
)


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


def _arrow_count(ax):
    return sum(
        isinstance(t, Annotation) and t.arrow_patch is not None
        for t in ax.texts
    )


def _legend_labels(ax):
    return {t.get_text() for t in ax.get_legend().get_texts()}


def test_plot_draws_journeys_v2_arrows():
    # Current exports: routes live under ``journeys_v2`` (key
    # ``sequence``) while the legacy ``journeys`` array is empty.
    scenario = load_scenario(RIMEA_16)
    assert scenario.journeys == []
    routes = scenario.raw["journeys_v2"]
    expected = sum(len(j["sequence"]) - 1 for j in routes)
    assert expected > 0
    ax = scenario.plot()
    assert _arrow_count(ax) == expected
    assert "Journey" in _legend_labels(ax)


def test_plot_draws_legacy_journey_arrows():
    scenario = load_scenario(RIMEA_16)
    sequence = scenario.raw["journeys_v2"][0]["sequence"]
    scenario.raw["journeys_v2"] = []
    scenario.raw["journeys"] = [{"stages": list(sequence)}]
    ax = scenario.plot()
    assert _arrow_count(ax) == len(sequence) - 1
    assert "Journey" in _legend_labels(ax)


def test_plot_show_journeys_false_draws_no_arrows():
    scenario = load_scenario(RIMEA_16)
    ax = scenario.plot(show_journeys=False)
    assert _arrow_count(ax) == 0
    assert "Journey" not in _legend_labels(ax)


def test_plot_draws_into_given_axes():
    scenario = load_scenario(RIMEA_16)
    _, ax = plt.subplots()
    assert scenario.plot(ax=ax) is ax
    labels = _legend_labels(ax)
    assert {"Distribution", "Exit", "Checkpoint"} <= labels
