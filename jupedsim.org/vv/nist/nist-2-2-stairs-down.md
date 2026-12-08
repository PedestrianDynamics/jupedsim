# Verif.2.2: Speed on stairs, downward

**Standard:** [NIST TN 1822](index.md) · **Kind:** analytical

## Definition

One occupant with a walking speed of 1 m/s walks downward along a stair that is 2 m wide and 100 m long, measured along the incline. The test checks that the model keeps an assigned speed on stairs. It is based on IMO Test 3 (downward); IMO Test 2 is the upward case.

Source: NIST TN 1822, Verif.2.2, pp. 18-19. This is a paraphrase, not the text of the standard.

## Expected result

The occupant covers the 100 m in 100 s. The result is a quantitative comparison of the simulated and the expected time. TN 1822 allows a model to run only one of the upward and downward tests when it uses the same input for both directions, and asks network models to show the sensitivity to the network and to the rotation of the geometry.

## Deviations

- Stairs are not modelled. The scenario is a flat corridor of 120 m by 2 m with no stair element, speed zone or speed factor, so the test repeats Verif.2.1 over a 100 m segment and exercises no stair behaviour.
- The corridor is 120 m long: a 10 m buffer at each end surrounds the 100 m measurement segment.
- The pass rule is the suite's own: the measured speed must be within 0.05 m/s of 1.0 m/s, which equals a time of 95.2 s to 105.3 s over 100 m. TN 1822 sets no tolerance.
- The test runs one seed (42) with the suite's default body radius of 0.15 m.
- The occupant walks in the -x direction, from about x = 119 m to the exit at x = 0 m, through the same flat corridor shape as the upward case.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/nist/nist-2-2-stairs-down.json`

```{vv-figures} nist-2-2-stairs-down
:tag: vv-scenario
```

## Result

```{vv-row} nist-2-2-stairs-down
```
