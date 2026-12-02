# Test 20: Lift usage

**Standard:** [ISO 20414:2020](index.md) · **Kind:** analytical

## Definition

Two rooms lie 3.5 m apart in height and are joined by a lift. A 1 m exit is in room 1. One occupant with a speed of 1 m/s and no pre-evacuation time starts in room 2, and the lift is the only way out. The lift starts in room 1, travels to room 2, collects the occupant and takes it back to room 1. The tester defines the lift kinematics, such as speed, acceleration and door times. A model without a lift sub-model documents the limitation. A model that supports several lifts needs an additional test with at least two lifts, each with a capacity below the number of occupants.

Source: ISO 20414:2020, Test 20, Table 24, pp. 32-34, Figs. 15-16. This is a paraphrase, not the text of the standard.

## Expected result

The occupant first enters the lift in room 2, is discharged in room 1, and then reaches the exit of room 1. ISO calls the test a qualitative check of the model's assignment.

## Deviations

- Not implemented: there is no test for it in this suite. JuPedSim has no lift component.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} iso-20
:tag: vv-scenario
```

## Result

```{vv-row} iso-20
```
