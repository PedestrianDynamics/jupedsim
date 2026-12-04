# IMO 12: Flow-density relation

**Standard:** [IMO MSC.1/Circ.1533](index.md) · **Kind:** emergent

## Definition

The software is tested on a corridor without obstructions. The test must demonstrate that the flow of persons in the corridor is generally smaller at very high population densities than at moderate densities.

Source: IMO MSC.1/Circ.1533, Annex 3, Appendix 2, Test 12, para. 18, p. 14. This is a paraphrase, not the text of the standard.

## Expected result

Flow at very high density is smaller than flow at moderate density. IMO gives no density values and no numeric limits. The standard does not say how "very high" and "moderate" are defined.

## Deviations

- The corridor is 30 m by 2 m with an exit at its end. Five runs start with 0.5, 1, 2, 3 and 3.5 p/m2 (counted over the full corridor), desired speed 1.2 m/s, default body radius 0.15 m, one seed (42). The corridor empties during each run, so the flow is not measured in a steady state.
- Density is measured in the area x = 13 m to 17 m and flow as crossings of x = 15 m, both averaged over 5 s windows of all runs. The pass rule is the suite's own: the mean flow of windows with a measured density of at least 3 p/m2 is lower than that of windows with 1.5 to 2.5 p/m2 (seed 42: 1.95 against 2.53 persons/s). The standard does not define very high or moderate density.
- The scenario is built in code (tests/vv/test\_imo.py).

## Scenario

The notebook builds the scenario in code.

```{vv-figures} imo-12
:tag: vv-scenario
```

## Result

```{vv-row} imo-12
```
