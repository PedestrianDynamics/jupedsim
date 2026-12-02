# Test 19: Occupant incapacitation by fire/smoke

**Standard:** [ISO 20414:2020](index.md) · **Kind:** analytical

## Definition

A 10 m by 10 m room, 3 m high, has no fire source. In step 1 one occupant stands in the centre, held in place by a very large pre-evacuation time. Hazardous conditions, such as toxic gases, irritants, heat or radiation, are imposed according to the incapacitation sub-model in use, and the time at which the occupant's fractional effective dose (FED) reaches 1 is determined. In step 2 the same FED is computed at the same location by hand calculation or by an independent validated fire model using the same FED formulation. The test is repeated for each hazard the sub-model contains. Moving occupants may be added as an extension. A model without such a sub-model documents the limitation.

Source: ISO 20414:2020, Test 19, Table 22, pp. 30-31, Fig. 14. This is a paraphrase, not the text of the standard.

## Expected result

The time to FED = 1 in the evacuation model equals the time to FED = 1 at the measurement point in step 2, for every hazard in the sub-model.

## Deviations

- Not implemented: there is no test for it in this suite. JuPedSim has no built-in FED model.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} iso-19
:tag: vv-scenario
```

## Result

```{vv-row} iso-19
```
