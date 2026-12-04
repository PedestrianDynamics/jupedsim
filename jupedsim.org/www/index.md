---
template: landing
toc: false
kicker: JuPedSim
description: "JuPedSim is open-source research software for simulating how people move through buildings and public spaces. 
In Python, you define the scenario, describe the people in it and specify how they choose their routes. JuPedSim calculates each person's trajectory and records it for analysis."
cta_primary: "Run your first simulation|/docs/stable/notebooks/getting_started.html"
cta_secondary: "Verification results|https://pedestriandynamics.org/jupedsim-web-community/"
hero_kicker: "Jülich Pedestrian Simulator"
hero_caption: "Fig. 1 — Trajectories through a bottleneck"
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Pedestrian dynamics for research

## Research software from Jülich

JuPedSim began in 2010 at the Institute for Civil Safety (IAS-7) of
Forschungszentrum Jülich, where we run experiments on pedestrian dynamics and
develop the models that describe them. It grew with every project, every
Master's and PhD thesis, and with the contributions of a lively community of researchers and practitioners. 
It is free under the LGPL-3.0, and we have nothing to sell.

We think a simulation should be written down, not clicked together. In
JuPedSim a scenario is a Python script: the geometry, the people, the model and
its parameters, the routes, and every rule you add, for example closing an exit
during the run and sending the people heading for it elsewhere. Nobody decided
in advance which questions you are allowed to ask. The models and the routing
run in C++ and Rust for computational reasons; Python keeps the study readable, and verifiable. 
Everyone can change one assumption and run it again if necessary. 
Even a coding agent can write such a script from your description, and you read what it wrote.
[Why we think so →](articles/simulation-as-a-program.md)

We also think results must be open to checking. Verification tests from IMO,
RiMEA, NIST and ISO run on continuous integration so that the developement of the software is measured and tested with each commit. 
The <a href="https://pedestriandynamics.org/jupedsim-web-community/">results page</a>
shows, test by test, what the standard asks, what JuPedSim produced and which
version was tested.

```{toctree}
:hidden:

articles/index
notes/index
```
