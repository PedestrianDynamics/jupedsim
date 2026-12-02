# Verif.2.7: Elevator usage

**Standard:** [NIST TN 1822](index.md) · **Kind:** analytical

## Definition

Two rooms lie on different floors, 3.5 m apart, and are joined only by an elevator. One occupant with an unimpeded walking speed of 1 m/s and no response time starts in room 2. The elevator starts at room 1, travels to room 2, picks up the occupant and returns to room 1, where the occupant leaves through a 1 m exit. The tester defines the elevator's kinematics.

Source: NIST TN 1822, Verif.2.7, pp. 24-25, Figs. 3-4. This is a paraphrase, not the text of the standard.

## Expected result

The occupant first enters the elevator in room 2, is then discharged in room 1, and reaches the exit of room 1. A model without an elevator sub-model should document this limitation.

## Deviations

- Not implemented: JuPedSim has no elevator component.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} nist-2-7
:tag: vv-scenario
```

## Result

```{vv-row} nist-2-7
```
