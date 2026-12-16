# Test 9: Dynamic availability of exit

**Standard:** [ISO 20414:2020](index.md) · **Kind:** analytical

## Definition

A room of 10 m by 15 m has two 1 m wide exits, one on each 15 m wall, at equal distance from the short end wall. One occupant with no pre-evacuation time and a constant speed of 1 m/s is placed as in Figure 6. Exit 1 becomes unavailable after 1 s of simulated time, and the exit used by the occupant is recorded. The tester reports how the destination is set. A model that cannot change exit availability during a run documents that limitation.

Source: ISO 20414:2020, Test 9, Table 10, pp. 19-20, Fig. 6. This is a paraphrase, not the text of the standard.

## Expected result

The occupant does not use Exit 1.

## Deviations

- Not run. The scenario harness (jupedsim-scenarios 0.7.3, the locked version) removes exits only before a run and has no runtime exit closure. The test forces the switch to Exit 2 by writing the runner's private agent state, so it would not exercise any public closure feature; it is marked not to run.
- In the scenario file the occupant's initial exit is set by two journeys with equal weights, so the premise that it first heads for Exit 1 is not fixed by the scenario.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/iso/iso-09-dynamic-exits.json`

```{vv-figures} iso-9
:tag: vv-scenario
```

## Result

```{vv-row} iso-9
```
