# Test 21: Escalator usage

**Standard:** [ISO 20414:2020](index.md) · **Kind:** analytical

## Definition

Two floors 3 m apart are joined by an escalator 2 m wide with a diagonal of 4.24 m at 45 degrees. In Scenario 1 one occupant (no pre-evacuation time, initial speed 1 m/s) rides down from the upper to the lower floor. In Scenario 2 one occupant rides up. The tester sets a modified speed on the escalator that differs from 1 m/s. The tester reports whether occupants can walk on a moving escalator and whether the model handles walkers and riders and side preference.

Source: ISO 20414:2020, Test 21, Table 25, p. 34, Fig. 17. This is a paraphrase, not the text of the standard.

## Expected result

The occupant's final speed on the escalator accounts for the speed of the escalator. ISO calls the test a quantitative check of the speeds in both directions.

## Deviations

- Not implemented: there is no test for it in this suite. JuPedSim has no escalator component.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} iso-21
:tag: vv-scenario
```

## Result

```{vv-row} iso-21
```
