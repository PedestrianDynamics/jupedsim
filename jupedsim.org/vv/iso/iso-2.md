# Test 2: Walking speed in a corridor

**Standard:** [ISO 20414:2020](index.md) · **Kind:** analytical

## Definition

A corridor 2 m wide and 40 m long holds one occupant with an assigned walking speed of 1 m/s. The occupant walks the corridor and the covered distance is compared with the assigned speed. Models on a grid should repeat the test with the corridor rotated (for example 0 and 45 degrees) and consider cell-size sensitivity. The tester reports how the destination is set and whether agents accelerate to the assigned speed.

Source: ISO 20414:2020, Test 2, Table 3, p. 12. This is a paraphrase, not the text of the standard.

## Expected result

The occupant covers the corridor in 40 s. ISO gives no numeric tolerance; the comparison is the difference between expected and simulated result.

## Deviations

- The corridor is 60 m long. The speed is measured over a 40 m segment (x = 10 m to 50 m), which excludes the start-up phase, instead of timing the whole corridor.
- The pass rule is the suite's own: the mean transit speed over that segment is 1.0 m/s within 0.05 m/s.
- Only the unrotated corridor is run. JuPedSim has no grid, so the rotation and cell-size checks do not apply, and the test does not record whether the agent accelerates.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/iso/iso-02-corridor.json`

```{vv-figures} iso-2
:tag: vv-scenario
```

## Result

```{vv-row} iso-2
```
