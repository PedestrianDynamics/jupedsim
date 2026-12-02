# Test 18: Reduced visibility vs walking speed

**Standard:** [ISO 20414:2020](index.md) · **Kind:** analytical

## Definition

A corridor 2 m wide and 100 m long has a 1 m exit at its end. One occupant has a smoke-free walking speed of 1.25 m/s. A constant extinction coefficient of 1.0 per metre fills the corridor from the start, and no light sources are present. The occupant walks to the exit. The tester must know which speed-versus-visibility correlation the model uses and calculates the expected travel time by hand beforehand. The test is repeated with other combinations of smoke-free speed and extinction coefficient; ISO suggests speeds of 1.0, 0.75, 0.5 and 0.25 m/s and extinction coefficients of 10, 7.5, 3.0 and 0.5 per metre. Irritant and toxic effects are outside the test. A model without a visibility-speed sub-model documents the limitation.

Source: ISO 20414:2020, Test 18, Table 21, p. 30. This is a paraphrase, not the text of the standard.

## Expected result

The simulated travel time equals the hand-calculated time from the model's own correlation, that is, it agrees with the model's speed reduction factor.

## Deviations

- Not implemented: there is no test for it in this suite. JuPedSim has no built-in speed reduction by visibility.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} iso-18
:tag: vv-scenario
```

## Result

```{vv-row} iso-18
```
