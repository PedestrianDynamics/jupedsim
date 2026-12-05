---
date: "2026-12-05"
author: "JuPedSim team"
description: "Why two agents of the collision-free speed model can block each other forever, and how JuPedSim 2.0 lets them get free without pushing anyone into a neighbor."
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# How stuck agents get free in CSM

In the collision-free speed model (CSM), two agents in contact, each in the
other's way, can stop and never move again. In this article, we explain where
this state comes from, why changing the parameters does not remove it, and how
`CollisionFreeSpeedModel` in JuPedSim 2.0 releases such agents.

```{note}
The release is part of the upcoming JuPedSim 2.0 and available on the
`master` branch today. It is not in the 1.x releases.
```

<div class="yt-facade" style="position:relative; aspect-ratio:2250/900; margin:1.5rem 0;">
<button type="button" aria-label="Play the video of two agents blocking a bottleneck, with and without the release (loads YouTube)" onclick="this.parentElement.innerHTML='<iframe src=&quot;https://www.youtube-nocookie.com/embed/e-4o0fH29Bw?autoplay=1&quot; title=&quot;How stuck agents get free in the collision-free speed model&quot; style=&quot;position:absolute; inset:0; width:100%; height:100%; border:0;&quot; allow=&quot;autoplay; encrypted-media; picture-in-picture&quot; allowfullscreen></iframe>'" style="position:absolute; inset:0; width:100%; height:100%; padding:0; border:0; cursor:pointer; background:#fff url('../_static/csm-stuck-agents-poster.jpg') center/contain no-repeat;"><span style="display:inline-block; padding:0.6rem 1.2rem; background:rgba(0,0,0,0.75); color:#fff; font:600 1rem/1 sans-serif; border-radius:4px;">▶ Play the video</span></button>
</div>
<p style="font-size:0.85rem;">The bottleneck of the getting-started notebook, with the parameters of the first 2.0 calibration and a radius of 0.12 m. Left: without the release, two agents block the entrance (red), and only 6 of 75 agents ever leave the room. Middle: with the release, one of them steps back (orange), and all 75 agents leave. Right: close-up of the entrance. The current defaults no longer lock in this bottleneck, therefore the video uses the earlier parameters. The video is played from YouTube (youtube-nocookie.com) only after you press play. You can also <a href="https://youtu.be/e-4o0fH29Bw">watch it on YouTube</a>.</p>

## The model in brief

In each time step, agent $i$ first chooses a direction and then a speed along
it. The direction $\mathbf{e}_i$ is the desired direction $\mathbf{e}_0$ of
the route, bent by the repulsion of neighbors and walls. The speed follows from
the free space in front of the agent:

```{math}
:label: stuck-speed

v_i = \min\left(\max\left(\frac{s_i}{T},\, 0\right),\, v_0\right),
```

where $T$ is the time gap and $v_0$ the desired speed. The spacing $s_i$ is
the distance to the closest neighbor in a corridor of width $2\ell$ along
$\mathbf{e}_i$, minus $\ell = r_i + r_j$, the sum of the two radii. The
article [How the CollisionFreeSpeedModel defaults were
calibrated](collision-free-speed-model-defaults.md) gives the full equations.

The model is of first order: the agent has no inertia and no memory. So its next
step depends only on the current positions.

## The trap

Assume two agents touch ($d_{ij} = \ell$) and each one is in the corridor of
the other. Then both spacings are zero, and Eq. {eq}`stuck-speed` gives both a
speed of zero. Since nobody moves, the positions stay the same. Therefore, the
repulsion and the directions stay the same, and the next step gives the same
result again. In other words, the state is absorbing: once reached, the pair
never leaves it.

```{figure} csm-stuck-agents/trap.svg
:alt: Two agents wedged at the entrance of a bottleneck. The wall pushes agent i towards j, the push of j away from i is weaker, so the direction of i points into j and j lies in the corridor of i.

A pair at the entrance of a bottleneck. The route points down, the neighbor
pushes $i$ away to the side, and the wall pushes $i$ towards $j$. The sum
points into $j$, so $j$ lies in the corridor of $i$, and the same holds for
$j$.
```

Walls make this state likely. At the corner of an entrance, two wall segments
push an agent towards the middle, i.e. towards its neighbor. The repulsion of
the neighbor acts against this push. However, at the side of an agent it is
weaker than in front, and in a narrow entrance it often cannot turn the agent
away before the two touch.

## Why the parameters are no remedy

The trap does not depend on the parameter values; it follows from
Eq. {eq}`stuck-speed` alone. The parameters only decide how often a crowd
reaches it.

- **Stronger repulsion.** A strong neighbor repulsion turns an agent away
  before contact. `CollisionFreeSpeedModelTordeux2016` with its default
  strength of 8 does not clog in the bottleneck of the figure. However, with
  the strength 2.83 of the first 2.0 calibration, which fits the experiments
  better, it clogs in the same way at radii above 0.12 m.
  Strong repulsion hides the trap; it does not remove it.
- **Recalibration.** The defaults of JuPedSim 2.0 were calibrated so that
  locks are rare in the bottleneck experiments we used. A narrower geometry, a
  denser crowd or other agents can still reach the trap.
- **Smaller agents.** A stuck agent could compute its spacing with a smaller
  radius $f\,r_i$ with $f < 1$ and walk on. However, the walls still push the
  pair together, so the agent walks on until the distance equals the new
  contact distance $f\,r_i + r_j$. Then its spacing is zero again: the same
  trap, now with the bodies overlapping by $(1 - f)\,r_i$.

The trap is a spacing of zero along a direction that does not change.
Therefore, a remedy has to change the direction in which the agent moves.

## The release

After the model has computed $\mathbf{e}_i$ and $v_i$, each agent goes through
the decision in the figure below. Almost every agent takes the second branch
in almost every step, i.e. the plain model.

```{figure} csm-stuck-agents/release.svg
:alt: Decision flow of the release. A yielding agent steps back. An agent faster than 0.03 m/s walks as in the plain model. A stuck agent walks along its route if it can; otherwise it yields when the rules say so, and waits if not.

One decision per agent and time step. Red: the test for being stuck. Orange:
yielding. Blue: walking.
```

**Detecting a stuck agent.** An agent is stuck if its speed is below
0.03 m/s and it has a route direction. No history is needed: the trap shows
in a single step as a spacing close to zero.

**Escape along the route.** The direction $\mathbf{e}_i$ is bent by the
repulsion. The route direction $\hat{\mathbf{e}}_i$ itself may still be free.
In this case, the agent walks along it, with the speed that
Eq. {eq}`stuck-speed` gives for the spacing along $\hat{\mathbf{e}}_i$. Since
the walls no longer steer the agent on this move, it is taken only if the
agent stays at least its radius away from every wall. This step alone frees a
lock whenever the route direction is still open.

**Who yields.** If the route direction is blocked too, one of the two agents
steps back. The agent compares itself with its blocker, the closest neighbor
along its route:

- If the blocker is already stepping back, the agent waits for it.
- If the blocker heads away from the agent, the agent waits as well, since the
  blocker will make room by itself. In a queue, nobody steps back.
- Otherwise, the agent whose last direction points more directly into the
  other steps back. Both compare the same two directions, so exactly one of
  them yields.
- If the blocker has been stepping back for 0.3 s and the agent is still
  stuck, the blocker cannot make room, e.g. because of a wall or a third agent
  behind it. Then the agent steps back too, and the yield passes backwards
  through the jam until someone has room.

**The step back.** For 0.5 s, the agent moves against its route direction at
0.1 m/s at most, and never faster than the free space behind it allows. That
is at most 5 cm: enough to end the contact and let the other agent turn, and
little enough not to push back the crowd. The agent does not step back if this
would bring it closer than its radius to a wall behind it.

The four values are internal constants of the model, not parameters of the
agents. The state of an agent shows whether it is stepping back:
`yield_time` is the time it keeps stepping back.

## Keeping agents apart

The spacing in Eq. {eq}`stuck-speed` only sees neighbors in the corridor
along the motion. The escape and the step back move an agent close past other
agents, which may move in the same time step. Therefore, these two moves are
shortened, if needed, so that they approach no neighbor by more than half of
the gap between the two bodies, measured along the line between them:

```{math}
:label: stuck-clearance

\mathbf{n}_{ij} \cdot \Delta\mathbf{x}_i \leq \tfrac{1}{2}\,(d_{ij} - \ell),
```

where $\mathbf{n}_{ij}$ is the unit vector from $i$ to $j$ and
$\Delta\mathbf{x}_i$ the move of $i$.

```{figure} csm-stuck-agents/clearance.svg
:alt: The move of agent i split into a part along the line to neighbor j and a part across it. The part along the line may be at most half of the gap between the bodies.

Only the part of the move along the line from $i$ to $j$ counts. Agent $i$ may
use half of the gap; the other half is left for $j$.
```

This is enough to keep the two apart. After both have moved, their distance is
at least its projection on the old line between them. This projection shrinks
by the two parts of the moves along the line, and each part is at most half of
the gap. Therefore, the distance stays at least $\ell$, whatever else the two
agents do. A first version required the new distance to the neighbor's old
position to keep half of the gap. However, two agents that both move mostly
sideways and slightly towards each other passed that test and still
overlapped. The steps of the plain model are not changed by this limit.

## What the release does not do

The release is a safety net for a state that the model equations cannot
leave. But it does have the following limits:

First, its constants were tuned in one bottleneck and checked in a few
others. Second, it does not make a parameter set fit data. If many agents
step back in a run, the parameters or the geometry make agents block each
other, and the flow then depends on the release rather than on the model. 
A check is to count the agents with `yield_time > 0` over a run. 
Third, an agent that cannot step back, e.g. with a wall behind it, can only wait for its
neighbors to step back. Fourth, two agents walking side by side with slightly
converging directions can still overlap by a fraction of a millimetre in the
plain model, since each is just outside the corridor of the other.
The last limitation is especially more acceptable, since circles are just a simplication of human body and does not account for smal demormation of its shape (think moving shoulder in different angles to pass through).

Despite these limitations, the release turns a lock that lasted until the end
of the simulation into a yield of half a second. The rules
should be tested in more geometries, such as corners and counterflow, where
the blocker is not in front of the agent.

## Further reading

- The [model description](https://www.jupedsim.org/docs/stable/pedestrian_models/index.html) in the
  documentation lists the release next to the other differences from the
  published model.
- [How the CollisionFreeSpeedModel defaults were
  calibrated](collision-free-speed-model-defaults.md) gives the full model,
  its defaults and how close they come to experimental data.
- Tordeux, A., Chraibi, M., Seyfried, A. (2016). Collision-free speed model
  for pedestrian dynamics. In: Traffic and Granular Flow '15, Springer,
  225–232.
  [doi:10.1007/978-3-319-33482-0_29](https://doi.org/10.1007/978-3-319-33482-0_29).
