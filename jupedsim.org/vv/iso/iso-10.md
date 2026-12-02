# Test 10: Congestion in front of a flight of stairs

**Standard:** [ISO 20414:2020](index.md) · **Kind:** emergent

## Definition

A room 8 m wide and 5 m deep opens through a 2 m wide corridor, 12 m long, to a flight of stairs going up (dimensions from Figure 7). One hundred and fifty occupants with no pre-evacuation time and speeds distributed as in the building population start in the room and walk to the stairs. The tester documents the population data.

Source: ISO 20414:2020, Test 10, Table 11, pp. 20-21, Fig. 7. This is a paraphrase, not the text of the standard.

## Expected result

Congestion forms at the exit of the room, a steady flow follows in the corridor, and congestion forms at the base of the stairs because corridor and stair have different flow characteristics. ISO calls the evaluation qualitative.

## Deviations

- The stair is a flat zone with a speed factor of 0.5 that the test adds at y = 14 m to 20 m. The corridor is 15 m long in total, so the flat part is 9 m instead of 12 m. Congestion at the stair base is therefore driven by the input speed factor.
- The pass rule is the suite's own: the peak density over the run in a 2 square metre window at the room exit and in one at the stair base must each exceed the peak density in a window in the middle of the corridor.
- Desired speeds follow a Gaussian with mean 1.2 m/s and standard deviation 0.2 m/s, the suite's choice. One seed (42) is run.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/iso/iso-10-congestion.json`

```{vv-figures} iso-10
:tag: vv-scenario
```

## Result

```{vv-row} iso-10
```
