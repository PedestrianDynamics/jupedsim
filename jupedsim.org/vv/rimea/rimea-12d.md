# Test 12d: Bottleneck width and flow

**Standard:** [RiMEA 4.1.1](index.md) · **Kind:** emergent

## Definition

The lower geometry of Fig. 13 has two rooms of 10 m by 10 m joined by a bottleneck 5 m long. The bottleneck width w is varied over 0.8, 1.0 and 1.2 m. 150 agents of the RiMEA standard population, with no response time, start in room 1 and the goal lies at the right edge of room 2. Real-life tests (Fig. 15) show the flow rising with the width. The test shows that the simulated flow rises with w.

Source: RiMEA 4.1.1, Test 12d, p. 41, Figs. 13 (lower geometry) and 15. This is a paraphrase, not the text of the standard.

## Expected result

The flow increases with the bottleneck width. RiMEA names no flow values and sets no pass limit (p. 28).

## Deviations

- The test uses 50 agents, not 150.
- The test takes the flow as the number of agents divided by the total evacuation time of the run, which includes the walk to the bottleneck and on to the goal, so it is not a flow measured at the bottleneck. The notebook uses the same measure.
- The pass rule is the suite's own: flow(0.8 m) \< flow(1.0 m) \< flow(1.2 m), with one run per width.
- The goal is a strip 2 m deep at 23 to 25 m rather than a line at the right edge. Agents have one desired speed (1.2 m/s), the suite's default body radius of 0.15 m and one seed (42). RiMEA's standard population (section 3.2.4, p. 16) defines sex and age; speeds follow from age (Fig. 3, p. 13) and body size is not defined.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/rimea/rimea-12d-bottleneck.json`

```{vv-figures} rimea-12d
:tag: vv-scenario
```

## Result

```{vv-row} rimea-12d
```
