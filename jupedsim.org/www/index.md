---
template: landing
toc: false
kicker: JuPedSim
description: "JuPedSim is open-source research software for simulating how people move through buildings and public spaces. 
In Python, you define the scenario, describe the people in it and specify how they choose their routes. JuPedSim calculates each person's trajectory and records it for analysis."
cta_primary: "Run your first simulation|/docs/stable/notebooks/getting_started.html"
cta_secondary: "Verification results|/vv/stable/"
hero_kicker: "Jülich Pedestrian Simulator"
hero_caption: "Fig. 1 — Trajectories through a bottleneck"
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Pedestrian Dynamics for Research

## Research Software from Jülich

JuPedSim began in 2010 at the Institute for Civil Safety (IAS-7) of
Forschungszentrum Jülich, where we run experiments on pedestrian dynamics and
develop the models that describe them. It grew with every project, every
Master's and PhD thesis, and with the contributions of a lively community of researchers and practitioners. 
It is free software: our own code is under the LGPL-3.0, and the packages also
contain parts of CGAL under the GPL-3.0. We have nothing to sell.

We think a simulation should be written down, not clicked together. In
JuPedSim a scenario is a Python script: the geometry, the people, the model and
its parameters, the routes, and every rule you add, for example closing an exit
during the run and sending the people heading for it elsewhere. Nobody decided
in advance which questions you are allowed to ask. The models and the routing
run in C++ and Rust for computational reasons; Python keeps the study readable, and verifiable. 
Everyone can change one assumption and run it again if necessary. 
Even a coding agent can write such a script from your description, and you read what it wrote.
[Why we think so →](articles/simulation-as-a-program.md)

## [Articles](articles/index.md)

```{notes-list}
:dirs: articles
:limit: 3
:style: rows
```

## [Dev Notes](notes/index.md)

```{notes-list}
:dirs: notes
:limit: 3
:style: rows
```

## Cite JuPedSim

If you use *JuPedSim* in your work, please cite it with the following
information from Zenodo.

```bibtex
@software{jupedsim,
  author       = {Chraibi, Mohcine and
                  Degenhardt, Jette and
                  Kratz, Kai and
                  Leibold, Ralf and
                  Schrödter, Tobias and
                  Steinbach, Pit and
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
