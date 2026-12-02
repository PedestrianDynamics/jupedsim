# Test 14: Choice of route

**Standard:** [RiMEA 4.1.1](index.md) · **Kind:** documentation

## Definition

A start area and a target area are joined by two flights of stairs and a corridor on the ground floor, which is the shorter route, and by a longer corridor on the upper floor. The test documents whether the pedestrians take the shorter route via another storey or stay on the longer route on one storey. The answer is one of 'short', 'long', 'mixed' or 'configurable'.

Source: RiMEA 4.1.1, Test 14, p. 44, Fig. 18. This is a paraphrase, not the text of the standard.

## Expected result

RiMEA names no expected route: it asks for one of the four answers to be documented. It sets no pass limit (p. 28).

## Deviations

- The scenario is a single-level 2D hall with a start area and a target area and no stairs or storeys, so there is no stair-speed trade-off between the routes.
- Agents do not choose between routes. The long route is set by a chain of five checkpoints that the agents visit before the exit, and the direct route has only the exit. The result supports the answer 'configurable'.
- The test replaces the scenario's flow spawning (100 agents) with a batch of 30 agents and counts an agent on the long route when its largest y exceeds 12 m. The pass rule is the suite's own: with the direct journey all 30 agents take the short route, and with the checkpoint journey more agents take the long route than the short one.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/rimea/rimea-14.json`

```{vv-figures} rimea-14
:tag: vv-scenario
```

## Result

```{vv-row} rimea-14
```
