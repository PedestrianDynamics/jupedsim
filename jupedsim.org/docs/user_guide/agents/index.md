<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Agents and Models

An {class}`~jupedsim.Agent` represents one pedestrian in a
{class}`~jupedsim.Simulation`. Each agent starts at a location, heads toward a
target, and has its own movement parameters.
The simulation's **movement model** determines how agents walk and respond to
neighbors and walls. All agents in a simulation use the same model. Each agent
has its own **model state**, which holds settings such as its desired speed and
radius.

## Pages in This Section

| Page | What it covers | Read it if |
|---|---|---|
| {doc}`adding_agents` | `add_agent`, model state, start positions in areas and on several floors, desired speed profiles | you place agents |
| {doc}`changing_agents` | Agent handles, changing the model state, removing agents | you change agents while the simulation runs |
| {doc}`models` | Model and model state, the built-in models, choosing a model | you choose a model or set its parameters |
| {doc}`python_models` | Developing a model step by step, random numbers with a seed, rules, community models | you want to write a model of your own or learn about the community models |

You can find short scripts for single tasks in the corresponding {doc}`Cookbook section </cookbook/agents>`.

```{toctree}
:hidden:
:maxdepth: 1

adding_agents
changing_agents
models
python_models
```
