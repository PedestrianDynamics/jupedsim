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

Installation, concepts, notebooks and the API reference of the current release.

% Raw <a>: MyST would resolve /docs/… as a local cross-reference. The 1.x
% row ends in ↗ via components.css (rows into /docs/v1x/), not in its text.

:::{container} rows
- <a href="/docs/stable/notebooks/getting_started.html">Getting started</a>
- <a href="/docs/stable/concepts/index.html">Concepts</a>
- <a href="/docs/stable/notebooks/index.html">Notebooks</a>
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

## Cite JuPedSim

If you use *JuPedSim* in your work, please cite it with the following
information from Zenodo.

```bibtex
@software{chraibi_2026_20327414,
  author       = {Chraibi, Mohcine and
                  Kratz, Kai and
                  Steinbach, Pit and
                  Leibold, Ralf and
                  Schrödter, Tobias and
                  The JuPedSim Development Team},
  title        = {JuPedSim},
  month        = may,
  year         = 2026,
  publisher    = {Zenodo},
  version      = {v1.4.2},
  doi          = {10.5281/zenodo.20327414},
  url          = {https://doi.org/10.5281/zenodo.20327414},
}
```

Information on all versions of *JuPedSim* can be found on
[Zenodo](https://doi.org/10.5281/zenodo.1293771).

```{toctree}
:hidden:

articles/index
notes/index
```
