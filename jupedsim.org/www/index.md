---
template: landing
toc: false
kicker: JuPedSim
description: "Open-source framework for simulating pedestrian dynamics: a C++ core with several operational models, driven from a Python API with shapely geometry, routes and targets, and HDF5 trajectory output."
cta_primary: "Run your first simulation|/docs/stable/notebooks/getting_started.html"
cta_secondary: "Verification results|https://pedestriandynamics.org/jupedsim-web-community/"
cta_github: "https://github.com/PedestrianDynamics/jupedsim"
hero_kicker: "Jülich Pedestrian Simulator"
hero_caption: "Fig. 1 — Trajectories through a bottleneck"
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Pedestrian dynamics, simulated

## V+V

Verification of the current release against the test cases of IMO, RiMEA,
NIST and ISO: one page per test case with its outcome, recorded values and
executed notebook.

:::{container} rows
- <a href="/vv/stable/index.html">Summary</a>
- <a href="/vv/stable/imo/index.html">IMO MSC.1/Circ.1533</a>
- <a href="/vv/stable/rimea/index.html">RiMEA 4.1.1</a>
- <a href="/vv/stable/nist/index.html">NIST TN 1822</a>
- <a href="/vv/stable/iso/index.html">ISO 20414:2020</a>
:::

## [Articles](articles/index.md)

Longer pieces on modelling, validation and the use of JuPedSim, and release
announcements.

```{notes-list}
:dirs: articles
:limit: 5
:style: rows
```

## [Dev Notes](notes/index.md)

Pieces for developers of JuPedSim.

```{notes-list}
:dirs: notes
:limit: 5
:style: rows
```

<p><a class="btn" href="/notes/">All dev notes →</a> <a class="btn" href="/notes/feed.xml">RSS</a></p>

```{toctree}
:hidden:

articles/index
notes/index
```
