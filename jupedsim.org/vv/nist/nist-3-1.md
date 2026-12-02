# Verif.3.1: Exit route allocation

**Standard:** [NIST TN 1822](index.md) · **Kind:** analytical

## Definition

Twelve rooms of 3.0 m by 5.0 m lie on both sides of a 1.0 m wide corridor, with 0.9 m wide doors, as in Fig. 8. The rooms hold 23 occupants: two in each room except room 3, which holds one. They have no pre-evacuation time and speeds that follow the expected demographics of the building. Occupants of rooms 1, 2, 3, 4, 7, 8, 9 and 10 are allocated to the main exit and those of rooms 5, 6, 11 and 12 to the secondary exit. The test is based on IMO Test 10 and verifies the assignment of exits.

Source: NIST TN 1822, Verif.3.1, pp. 30-31, Fig. 8. This is a paraphrase, not the text of the standard.

## Expected result

Every occupant moves to its allocated exit. The evaluation is qualitative, by visual inspection if possible. The tester states whether the exit choice of the model is deterministic or predictive.

## Deviations

- The geometry is the layout of the RiMEA Test 10 scenario. Read from geometry.wkt, the rooms are about 3 m wide and 3.9 m deep (Fig. 8: 5.0 m) and the corridor is about 0.9 m wide (Fig. 8: 1.0 m). The main exit lies above room 3 and the secondary exit at the end of the corridor, as in the figure.
- The allocation is an input. Each room has its own journey that ends at its exit, so the test verifies that occupants follow their assigned journey and not that the model chooses an exit.
- The pass rule is the suite's own: all 23 occupants evacuate, and each one leaves through the exit that its journey assigns (100 % match). TN 1822 asks for a visual check.
- All occupants have the constant desired speed 1.3 m/s and the suite's default body radius of 0.15 m. TN 1822 asks for speeds from a population distribution.
- The test runs one seed (42).

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/nist/nist-3-1-route-allocation.json`

```{vv-figures} nist-3-1
:tag: vv-scenario
```

## Result

```{vv-row} nist-3-1
```
