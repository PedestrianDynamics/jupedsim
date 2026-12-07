# Test 9: Crowd leaving a large public space

**Standard:** [RiMEA 4.1.1](index.md) · **Kind:** documentation

## Definition

A public space of 30 m by 20 m has four doors, each 1 m wide: two in the top wall and two in the bottom wall, 4 m from the side walls. A population of 1000 adults from Fig. 3, with immediate reaction, is spread evenly over the room and its speeds are distributed over the 1000 persons. Step 1 records the time at which the last person leaves. In step 2 doors 1 and 2 (the top doors) are locked and step 1 is repeated.

Source: RiMEA 4.1.1, Test 9, p. 34, Fig. 8, footnotes 7 and 8. This is a paraphrase, not the text of the standard.

## Expected result

RiMEA expects the time to leave the room to roughly double with two doors locked. Footnote 7 (p. 34) says denser queues in front of the doors may raise the flow, so the test is not to be used as an exclusion criterion and only documents model behaviour. RiMEA sets no pass limit.

## Deviations

- The pass rule is the suite's own (decision D22): all agents evacuate in both runs and the evacuation with two exits takes longer than with four. The ratio of the two times is reported and is not asserted.
- The scenario is loaded from Rimea-09-large-public.zip (30 m by 20 m, doors 1 m wide as in Fig. 8, 1000 agents with Gaussian speeds, mean 1.6 m/s and standard deviation 0.2 m/s) and, for step 2, Rimea-09-large-public-locked.zip. The locked file keeps all four door polygons and locks the two doors in the top wall by routing: its journeys lead only to the two doors in the bottom wall, so no agent is sent to the others. The notebook loads the same two files.
- Agents do not choose a door. Journey weights fix the exit of each group: in the scenario files the weights split the agents evenly over the open doors.
- Agents have no premovement time, the default radius of 0.15 m and one seed (42). The speeds are not drawn from the RiMEA population of Fig. 3.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/rimea/rimea-09-large-public.json`
- `scenarios/rimea/rimea-09-large-public-locked.json`

```{vv-figures} rimea-9
:tag: vv-scenario
```

## Result

```{vv-row} rimea-9
```
