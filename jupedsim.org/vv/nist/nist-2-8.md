# Verif.2.8: Horizontal counter-flows in rooms

**Standard:** [NIST TN 1822](index.md) · **Kind:** emergent

## Definition

Two 10 m by 10 m rooms are joined by a 10 m long, 2 m wide corridor. 100 occupants with no response time fill room 1 from the left at the highest possible density and move to room 2; the time the last of them enters room 2 is recorded. The run is repeated with 10, 50 and 100 additional occupants in room 2 who move to room 1 at the same time and have the same characteristics.

Source: NIST TN 1822, Verif.2.8, pp. 26-27, Fig. 5. This is a paraphrase, not the text of the standard.

## Expected result

The recorded time increases with the number of people in counter-flow. The tester discusses qualitatively how large the increase is.

## Deviations

- Decision D10: a level at which room-1 occupants block and do not all reach room 2 within the time budget is reported as 'blocking documented', as ISO 20414 asks for the same scenario, and counts as later than any level that completes. In the result table such a level shows as "— (not reached)".
- Desired speed is a constant 1.2 m/s instead of a building-population distribution.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/nist/nist-2-8-counterflow-0.json`
- `scenarios/nist/nist-2-8-counterflow-10.json`
- `scenarios/nist/nist-2-8-counterflow-50.json`
- `scenarios/nist/nist-2-8-counterflow-100.json`

```{vv-figures} nist-2-8
:tag: vv-scenario
```

## Result

```{vv-row} nist-2-8
```
