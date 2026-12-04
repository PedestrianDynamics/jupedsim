---
template: landing
toc: false
kicker: JuPedSim
description: "Open-source framework for simulating pedestrian dynamics: a C++ core with several operational models, driven from a Python API with shapely geometry, routes and targets, and HDF5 trajectory output."
cta_primary: "Get started|/docs/stable/"
cta_secondary: "GitHub|https://github.com/PedestrianDynamics/jupedsim"
hero_kicker: "Jülich Pedestrian Simulator"
hero_caption: "Fig. 1 — Trajectories through a bottleneck"
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Pedestrian dynamics, simulated

## Docs

Quickstart, user guide, cookbook, examples and the API reference of the current release.

% Raw <a>: MyST would resolve /docs/… as a local cross-reference. The 1.x
% row ends in ↗ via components.css (rows into /docs/v1x/), not in its text.

:::{container} rows
- <a href="/docs/stable/notebooks/getting_started.html">Quickstart</a>
- <a href="/docs/stable/user_guide/index.html">User guide</a>
- <a href="/docs/stable/cookbook/index.html">Cookbook</a>
- <a href="/docs/stable/notebooks/index.html">Examples</a>
- <a href="/docs/stable/api/jupedsim/index.html">API reference</a>
- <a href="/docs/v1x/v1.4.2/">1.x documentation (archive)</a>
:::

## Articles

Longer pieces on modelling, validation and the use of JuPedSim.

```{notes-list}
:dirs: articles
:limit: 5
:style: rows
```

## Notes

News about releases and the project.

```{notes-list}
:dirs: notes
:limit: 5
:style: rows
```

<p><a class="btn" href="/notes/">All notes →</a> <a class="btn" href="/notes/feed.xml">RSS</a></p>

```{toctree}
:hidden:

articles/index
notes/index
```
