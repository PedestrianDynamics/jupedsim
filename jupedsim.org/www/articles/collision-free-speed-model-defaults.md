---
date: "2026-11-18"
author: "Mohcine Chraibi"
description: "Where the default parameters of the CollisionFreeSpeedModel come from, what they reproduce and where they do not, and what that means for your simulations."
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# How the CollisionFreeSpeedModel defaults were calibrated

A default parameter set is what you get when you set nothing. In this article, we
explain where the defaults of the `CollisionFreeSpeedModel` in JuPedSim 2.0 come
from, what they reproduce, and where they do not. The full calibration, with all
intermediate results, is described in a series of three notes on
pedestriandynamics.org, listed at the end of this article.

```{note}
This article was updated on 5 December 2026. The defaults were calibrated a
second time after a change of the routing made the first set clog, and the
model got a mechanism that releases agents that block each other. Both are
described below.
```

## The defaults

Until JuPedSim 1.4, the parameters of the collision-free speed model (there
`CollisionFreeSpeedModelV2`) were chosen by hand. In 2.0, they come from a calibration against two open experiments, and
the model has one more parameter, the vision factor described below. The
first calibration gave the set in the middle column; it was replaced before
the release by the set on the right.

| parameter | until 1.4 | first 2.0 calibration | 2.0 |
|---|---|---|---|
| `radius` [m] | 0.2 | 0.155 | 0.119 |
| `time_gap` [s] | 1.0 | 0.956 | 1.01 |
| `strength_neighbor_repulsion` | 8.0 | 2.83 | 3.34 |
| `range_neighbor_repulsion` [m] | 0.1 | 0.15 | 0.129 |
| `strength_geometry_repulsion` | 5.0 | 5.95 | 5.77 |
| `range_geometry_repulsion` [m] | 0.02 | 0.021 | 0.052 |
| `neighbor_repulsion_anisotropy` | (not available) | 0.5 | 0.5 |
| `desired_speed` [m/s] | 1.2 | 1.2 | 1.2 |

All of them are per-agent parameters of `CollisionFreeSpeedModelState`. Any value
you pass replaces the default for that agent.

## The model

In each time step, agent $i$ first chooses a direction $\mathbf{e}_i$ and then a
speed along it. The direction is the normalised sum of the desired direction
$\mathbf{e}_0$, given by the route, and the repulsion from neighbors and walls:

```{math}
:label: cfsm-direction

\mathbf{e}_i = \frac{\mathbf{u}_i}{\lVert \mathbf{u}_i \rVert}, \qquad
\mathbf{u}_i = \mathbf{e}_0 + \sum_j w_{ij}\, \mathbf{R}_{ij} + \sum_w \mathbf{R}_{iw}.
```

The repulsion of neighbor $j$ and of wall $w$ decays exponentially with the
distance:

```{math}
:label: cfsm-repulsion

\mathbf{R}_{ij} = -k \exp\left(\frac{\ell_{ij} - d_{ij}}{D}\right) \mathbf{e}_{ij}, \qquad
\mathbf{R}_{iw} = k_w \exp\left(\frac{r_i - d_{iw}}{D_w}\right) \mathbf{n}_{iw},
```

where $d_{ij}$ is the distance between the centres of $i$ and $j$,
$\mathbf{e}_{ij}$ the unit vector from $i$ to $j$, $\ell_{ij} = r_i + r_j$ the
sum of the radii, $d_{iw}$ the distance from $i$ to wall $w$, and
$\mathbf{n}_{iw}$ the unit vector from the wall to the agent. Neighbors count
within 3 m if no wall lies between them, walls if they lie ahead of or beside
the agent within 4 m.

The speed is the optimal velocity function of the spacing $s_i$ to the closest
neighbor in front:

```{math}
:label: cfsm-speed

\mathbf{v}_i = V(s_i)\, \mathbf{e}_i, \qquad
V(s) = \min\left(\max\left(\frac{s}{T},\, 0\right),\, v_0\right), \qquad
s_i = \min_{j \in J_i} \left(d_{ij} - \ell_{ij}\right).
```

$J_i$ contains the neighbors in front of $i$ (with
$\mathbf{e}_i \cdot \mathbf{e}_{ij} \geq 0$) whose centre lies at most
$\ell_{ij}$ to the side of the line through $i$ in direction $\mathbf{e}_i$.
Without such a neighbor, the agent walks at $v_0$. Since the speed is never
larger than $s_i / T$, an agent never steps into the neighbor in front.

The symbols map to the per-agent parameters of `CollisionFreeSpeedModelState`
as follows:

| symbol | parameter |
|---|---|
| $r_i$ | `radius` |
| $T$ | `time_gap` |
| $v_0$ | `desired_speed` |
| $k$, $D$ | `strength_neighbor_repulsion`, `range_neighbor_repulsion` |
| $k_w$, $D_w$ | `strength_geometry_repulsion`, `range_geometry_repulsion` |
| $\lambda$ | `neighbor_repulsion_anisotropy` |

Equations {eq}`cfsm-direction` to {eq}`cfsm-speed` are the model of Tordeux et
al. (2016) with per-agent parameters, except for the weight $w_{ij}$ and the
release of stuck agents, both new in JuPedSim 2.0.

## The vision factor

In the published model, every neighbor within range repels the agent, i.e.
$w_{ij} = 1$, whether the neighbor is in front or behind. In front of a narrow
bottleneck, this can block the flow: the crowd behind pushes the agents of the
front row sideways against the wall next to the opening. They turn away from
the exit, find a neighbor or a wall in their path, and stop. Since the speed
depends only on the spacing in the walking direction, nothing restarts them.

The Generalized Centrifugal Force Model (Chraibi et al. 2010) weights the force
of a neighbor by the cosine of its angle to the desired direction and ignores
neighbors behind. The `CollisionFreeSpeedModel` adopts this vision factor with
a weight $\lambda$:

```{math}
:label: cfsm-vision

w_{ij} = 1 - \lambda + \lambda \max\left(0,\, \mathbf{e}_0 \cdot \mathbf{e}_{ij}\right).
```

$\lambda = 0$ is the isotropic model of the paper, and $\lambda = 1$ is the full
vision factor. With the default $\lambda = 0.5$, a neighbor in front counts
fully, and a neighbor beside or behind counts half, see Fig. 1.

```{figure} cfsm_vision_weight.png
:alt: Polar plot of the weight of a neighbor's repulsion against its angle to the desired direction, for lambda 0, 0.5 and 1
:width: 420px

Weight $w_{ij}$ of a neighbor's repulsion, Eq. {eq}`cfsm-vision`, against the
angle $\theta$ between the desired direction and the direction to the neighbor.
```

## Releasing stuck agents

The vision factor makes a lock less likely, but it cannot undo one. Two
agents in contact, each in the other's corridor, both have $s_i = 0$ and
therefore speed 0 in Eq. {eq}`cfsm-speed`, in every following step. Walls that
press agents together at a narrow entrance make this likely. In the bottleneck
of the getting-started notebook, the first 2.0 defaults locked in this way for
radii from 0.115 m on.

JuPedSim 2.0 therefore releases such agents. An agent slower than 0.03 m/s
first tries to walk along its route direction, if it has room there and keeps
its radius to the walls. If it has no room, one agent of the blocking pair
yields: the one heading more directly into the other steps back against its
route, for 0.5 s at no more than 0.1 m/s. If the agent in front has been
yielding for 0.3 s and the agent behind is still stuck, that one yields too, so
that a yield passes back through a jam until someone has room. None of these
moves brings an agent closer to a neighbor than half of their gap, or closer
to a wall than its radius. The model description in the documentation gives
the details.

The release is a safety net. With the 2.0 defaults, agents rarely need it: in
the getting-started bottleneck, at most two agents yield per run.

## How the values were found

We calibrated the model with [Dakota](https://dakota.sandia.gov) against two
experiments from the Pedestrian Dynamics Data Archive (see the references):

- the Hermes bottleneck experiment (Düsseldorf 2009), widths 2.4, 3.6 and 5.0 m,
  about 350 participants per run;
- the CrowdQueue experiment (Wuppertal 2018), a 0.5 m gate in corridors of
  1.2 to 5.6 m, seven runs with normal motivation.

Experiment and simulation are analysed with the same code
([PedPy](https://pedpy.readthedocs.io)). The objective is the sum of the squared
differences of flow, density and speed, each divided by a tolerance of 6 % (flow)
or 10 % (density, speed) of the measured value. A run in which nobody passes for
20 s counts as stalled and adds a penalty. Without this penalty, the optimizer
selected sets that fit well on average but clogged in some runs.

The desired speed was fixed at 1.55 m/s, the free speed measured on the Hermes
participants, so that the other parameters could not absorb a wrong walking
speed. The default stays at 1.2 m/s, the usual value for normal walking.

**The first calibration** compared three values of the vision factor. With
$\lambda = 0$, the best set stalled in 13 of 50 runs. With $\lambda = 1$, the
fit at the gate was about twice as bad. With $\lambda = 0.5$, the selected set
stalled in none of 50 runs. This set is the middle column of the table above.

**Why we calibrated again.** A later change of the floor fields interpolates
their direction between cells and lowers the default `wall_influence_radius`
from 0.5 m to 0.3 m (pull request
[#1762](https://github.com/PedestrianDynamics/jupedsim/pull/1762)). Agents now
approach the gate along slightly different paths, and with the first set, 7 of
35 CrowdQueue runs (five seeds) stalled. With the release, no run stalled, but
agents flowed through the gate in the 3.4 and 5.6 m corridors at 0.45 to
0.8 /s instead of the measured 1.0 to 1.2 /s.

**The second calibration** used the same data, objective and stall penalty,
on the current code with the release, and kept $\lambda = 0.5$. The selected
set, the defaults in the right column, was re-evaluated with five seeds. Its
objective is 148, against 312 for the first set on the same code, and no run
stalled. With the release switched off for a test, all CrowdQueue runs still
emptied, and one of 15 Hermes runs ended with one agent left.

The calibrated forces, not the smaller radius, keep the crowd from clogging.
With the forces of the first set, the radius of 0.119 m alone made the
clogging worse: 19 of 35 CrowdQueue runs stalled without the release. With the
new forces, the radius of 0.155 m stalled in none.

How close the defaults come to the calibration data:

| experiment | flow | density | speed |
|---|---|---|---|
| Hermes, w = 2.4, 3.6, 5.0 m | 4 to 21 % too low | 9 % too low to 19 % too high | 20 to 23 % too low |
| CrowdQueue gate, seven runs | 7 to 39 % too high | 20 % too low to 17 % too high | 18 % too low to 27 % too high |

## What the defaults reproduce

The following results come from data that were not used in the calibration.

**Wide bottleneck.** At the Hermes widths 3.0 and 4.4 m, the flow is 2 and
12 % too low, and the speed about 20 % too low, as at the calibrated widths.

**Narrow bottleneck.** Fig. 2a shows the bottleneck of Xu et al. (2019), 1.0
to 2.5 m wide, with all agents at the default desired speed of 1.2 m/s and the
release active for all parameter sets. No run of any set stalls. With the
values of JuPedSim 1.4, the flow is 35 to 45 % below the experiment. Before
the release existed, 2 of 10 runs at 1.0 m stalled with these values. The first 2.0
calibration comes closest, 14 % below to 7 % above the experiment. The 2.0
defaults match the narrow widths and overestimate the wide ones, by up to 23 %
at 2.2 m.

**A run of the gate experiment not used in the fit.** The getting-started
notebook simulates the CrowdQueue run 040_c_56_h-, with the participants told
to walk without hurry. The calibration used only the runs with normal
motivation. With the defaults, all 75 agents pass, at 1.10 /s against
1.16 /s measured, Fig. 2b.

```{figure} collision-free-speed-model-defaults/bottlenecks.png
:alt: Left: flow against bottleneck width for the experiment of Xu et al. and four parameter sets. Right: agents through the getting-started bottleneck against time, experiment and defaults

(a) Flow through the bottleneck of Xu et al. (2019), all agents at 1.2 m/s,
mean of the runs that emptied the room. (b) Agents through the entrance of the
0.5 m bottleneck of the getting-started notebook, experiment 040_c_56_h- and
the defaults.
```

## What this means for your simulations

- **The defaults are a compromise.** No parameter set we found matches both
  experiments within the tolerances. The defaults do not clog in any of our
  tests, but they overestimate the flow through the 0.5 m gate by up to 39 %
  and through bottlenecks of 1.8 to 2.5 m by up to 23 %, and they
  underestimate the flow through wide bottlenecks of 4.4 and 5 m by 12 to
  21 %.
- **Calibrate for your question.** If your results depend on the flow through
  a door or on the density in front of it, compare with data from a similar
  geometry and calibrate the parameters for it. A calibration holds for the
  regime it was fitted to; part 2 of the series shows how far that regime
  reaches.
- **Keep the vision factor when you change the repulsion.** Both
  calibrations ran with $\lambda = 0.5$, and in the first one the calibrated
  parameters with $\lambda = 0$ clogged in narrow bottlenecks. If you need the
  isotropic model of the paper, use `CollisionFreeSpeedModelTordeux2016`,
  which is kept unchanged.
- **Mind very narrow passages.** The wall repulsion of the defaults reaches
  further than that of the first set. A single agent with the default radius
  stops in front of a door narrower than 0.37 m, 13 cm wider than its body.
  The floor field with the default `cell_size` of 0.2 m closes such doors
  anyway, but direct steering and finer grids do not.
- **Watch the yields.** Agents that step back have `yield_time > 0` in their
  state. A few per run are normal; many mean that your parameters or geometry
  make agents block each other, and the flow then depends on the release
  rather than on the model.
- **Use a small time step.** The calibration used $\Delta t = 0.01$ s. With
  0.02 s, the flow through a door is already 3 % lower; the documentation page
  on the time step shows more.
- **The desired speed is yours to set.** The default of 1.2 m/s is a common
  value for normal walking. Set it per agent if you know the population.

## Further reading

The calibration is described step by step in three notes on
pedestriandynamics.org:

1. [Part 1](https://pedestriandynamics.org/notes/dakota-calibration/): calibrating
   the model with Dakota on the Hermes bottleneck.
2. [Part 2](https://pedestriandynamics.org/notes/dakota-validation/): where the
   calibrated parameters stop working.
3. [Part 3](https://pedestriandynamics.org/notes/dakota-defaults/): the
   first calibration for JuPedSim 2.0.

The scripts, Dakota input files and results of both calibrations are in the
[jupedsim-dakota-calibration](https://github.com/PedestrianDynamics/jupedsim-dakota-calibration/tree/jupedsim-2.0)
repository, in [`joint2/`](https://github.com/PedestrianDynamics/jupedsim-dakota-calibration/tree/jupedsim-2.0/joint2) and [`joint3/`](https://github.com/PedestrianDynamics/jupedsim-dakota-calibration/tree/jupedsim-2.0/joint3). Fig. 2 and its numbers come from
[make_figures.py](https://github.com/PedestrianDynamics/jupedsim/blob/master/jupedsim.org/www/articles/collision-free-speed-model-defaults/make_figures.py)
next to the source of this article.

## References

- Chraibi, M., Seyfried, A., Schadschneider, A. (2010). Generalized
  centrifugal-force model for pedestrian dynamics. Physical Review E 82, 046111.
  [doi:10.1103/PhysRevE.82.046111](https://doi.org/10.1103/PhysRevE.82.046111).
- Tordeux, A., Chraibi, M., Seyfried, A. (2016). Collision-free speed model for
  pedestrian dynamics. In: Traffic and Granular Flow '15, Springer, 225–232.
  [doi:10.1007/978-3-319-33482-0_29](https://doi.org/10.1007/978-3-319-33482-0_29).
- Xu, Q., Chraibi, M., Tordeux, A., Zhang, J. (2019). Generalized collision-free
  velocity model for pedestrian dynamics. Physica A 535, 122521.
  [doi:10.1016/j.physa.2019.122521](https://doi.org/10.1016/j.physa.2019.122521).
- Experiment data: Hermes bottleneck experiment, Düsseldorf 2009,
  [doi:10.34735/ped.2009.6](https://doi.org/10.34735/ped.2009.6); CrowdQueue
  experiment, Wuppertal 2018,
  [doi:10.34735/ped.2018.1](https://doi.org/10.34735/ped.2018.1).
