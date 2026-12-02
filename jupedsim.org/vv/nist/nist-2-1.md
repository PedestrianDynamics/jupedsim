# Verif.2.1: Speed in a corridor

**Standard:** [NIST TN 1822](index.md) · **Kind:** analytical

## Definition

One occupant with an assigned walking speed of 1 m/s walks along a corridor of 2 m by 40 m. The test checks that the model keeps an assigned walking speed over time. It is based on IMO Test 1.

Source: NIST TN 1822, Verif.2.1, pp. 17-18. This is a paraphrase, not the text of the standard.

## Expected result

The occupant covers the corridor in 40 s. The result is a quantitative comparison of the simulated and the expected time. For grid-based models TN 1822 asks for at least two orientations of the geometry (for example 0 and 45 degrees), and for a check of the sensitivity to cell size.

## Deviations

- The corridor is 60 m long: a 10 m buffer at each end surrounds the 40 m measurement segment, so the occupant has reached its desired speed when timing starts. The speed is taken from the time between x = 10 m and x = 50 m.
- The pass rule is the suite's own: the measured speed must be within 0.05 m/s of 1.0 m/s, which equals a time of 38.1 s to 42.1 s over 40 m. TN 1822 sets no tolerance.
- The test runs one orientation and one seed (42). The orientation and cell-size checks are written for grid-based models and do not apply to the continuous-space model.
- The occupant has the suite's default body radius of 0.15 m and starts in a 1 m by 0.5 m box at the corridor entrance.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/nist/nist-2-1-corridor-speed.json`

```{vv-figures} nist-2-1
:tag: vv-scenario
```

## Result

```{vv-row} nist-2-1
```
