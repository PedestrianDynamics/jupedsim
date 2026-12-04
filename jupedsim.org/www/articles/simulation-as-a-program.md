---
date: "2026-12-04"
author: "JuPedSim team"
description: "Why JuPedSim is a Python library and not a graphical interface, what coding agents change, and why the expert still has to read the code."
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Simulation as a program, not as a set of buttons

Much of the software used to simulate evacuations follows the same pattern.
In a normal day at the office, the user defines the geometry, sets the population and runs the simulation through a graphical interface.
For recurring questions, this works well.
However, things quickly get tricky when the engineer wants to change details depending on dynamic situations.
Suppose an exit closes 30 seconds after the alarm.

What should happen to the people already walking towards it?

For the sake of argument, let us assume that they turn around as soon as the exit closes.
Another engineer might want them to continue until they can see that the door is closed.
Both assumptions are easy to state. Whether the user can study them depends on what the software (or rather its GUI) lets them change.

## Programmatic access

How to give users the largest possible flexibility? 

In our view, the answer is full programmatic access.
A script can express any scenario that the underlying
model supports, and it can be versioned, reviewed and run again. 
Until recently, the cost of this flexibility was that an untrained user had to write the
code.  This is no longer the bottleneck. With coding agents, an engineer can
describe a scenario in plain language, e.g. "exit B is blocked 30 s after the
alarm, and everyone heading to it turns around", and obtain a script that
implements it.

One may object that a good interface handles such a change as well: click on
exit B, close it, change the speed of a fifth of the population. 
For a single change of a property that the developers anticipated, this is certainly possible. 
However, the questions of an assessment are rarely of this kind. "Exit B is blocked
30 s after the alarm, and everyone heading to it has to turn around" is an
event in time, not a property. 
"Find the smallest width of exit C that keeps the evacuation time below the base case, with three seeds per width" is a
study of 27 runs, not a click. 
Sure, some interfaces offer batch runs with varying seeds. 
However, they vary only the parameters that the interface exposes, and the analysis of the ensemble usually ends in an export to a spreadsheet,
i.e. in scripting by hand. 
A question becomes simple in an interface only when somebody has built a button for it.

That means a domain expert who knows exactly what should be evaluated (an evacuation of a building still in planning, the egress of a concert, a safety concept for a large event) can state the question in the way they think about
it. 
They do not have to learn an interface first, only to find later that it cannot express what they had in mind.

## A recorded session

JuPedSim lets researchers express a study in Python, whether they write the script themselves or ask a coding agent to draft it.
We recorded a session in which we asked an agent to investigate a concert-hall foyer with 1,500 visitors and three exits.
What would happen if one exit closed while people were still heading towards it?
The agent used the JuPedSim API documentation to write and run the scenarios.

Closing exit B after 30 seconds added more than a minute to the evacuation time.
The exit counts helped explain why.
Exit C was the nearest door for almost half the visitors, yet it accounted for only a fifth of the total exit width.
That suggested a follow-up question: how much wider would C have to be to recover the original evacuation time?
The agent varied the width in the script, repeated the runs with different random seeds and identified a candidate width for further study.

<div class="yt-facade" style="position:relative; aspect-ratio:16/9; margin:1.5rem 0;">
<button type="button" aria-label="Play the video of the recorded session (loads YouTube)" onclick="this.parentElement.innerHTML='<iframe src=&quot;https://www.youtube-nocookie.com/embed/2Dw8jNz9D8c?autoplay=1&quot; title=&quot;Recorded session: an exit closes during an evacuation&quot; style=&quot;position:absolute; inset:0; width:100%; height:100%; border:0;&quot; allow=&quot;autoplay; encrypted-media; picture-in-picture&quot; allowfullscreen></iframe>'" style="position:absolute; inset:0; width:100%; height:100%; padding:0; border:0; cursor:pointer; background:#000 url('../_static/simulation-as-a-program-poster.jpg') center/cover no-repeat;"><span style="display:inline-block; padding:0.6rem 1.2rem; background:rgba(0,0,0,0.75); color:#fff; font:600 1rem/1 sans-serif; border-radius:4px;">▶ Play the recorded session</span></button>
</div>
<p style="font-size:0.85rem;">The video is played from YouTube (youtube-nocookie.com) only after you press play. You can also <a href="https://youtu.be/2Dw8jNz9D8c">watch it on YouTube</a>.</p>

## The expert reads the code

However, an agent does not replace the expert.
The scripts encode modelling choices (the operational model, its parameters, the route choice, the initial distribution of the agents), and these choices determine the result.
Therefore, the expert has to read the code, in the same way as a reviewer reads a report.
The difference from a graphical interface is that every choice can be read, and together with the software version, the results can be reproduced.
In other words, the flexibility does not come at the cost of traceability; it makes the assumptions visible.

In the recorded session, the agent itself stated that the absolute times are optimistic, since the flow through the doors in the simulation (2.4–2.5 P/(m·s)) is higher than measured values (1.5–2.25 P/(m·s) in the door experiments of [Daamen and Hoogendoorn](https://doi.org/10.1007/s10694-010-0202-9); see also [RiMEA test 12d, Fig. 15](https://rimea.de/wp-content/uploads/2025/09/rimea-4.1.1-d-e-1.pdf#page=41)).
It also stated that it would not sign off on the candidate width before the exit choice and the door flow had been checked.
These are the right objections, and an expert has to be able to judge them.

## What remains open

Two points remain open. 
First, a simulation result is only as reliable as the model behind it, and the validation of JuPedSim against experimental data
is still work in progress (and probably will always be).

Second, guidelines for the use of agent-written simulations in safety assessments, e.g. what has to be documented and reviewed, do not
exist yet. They should be developed together with practitioners and authorities. 

This too is work in progress.
