# IMO 6: Rounding corners

**Standard:** [IMO MSC.1/Circ.1533](index.md) · **Kind:** emergent

## Definition

Twenty persons walk toward a left-hand corner. They start spread uniformly in a patch 4 m long and 2 m wide at the start of a corridor 2 m wide. The corridor runs 10 m, then turns left into a leg 2 m wide that continues 10 m beyond the corridor (Fig. 1, p. 10). The persons must get around the corner without penetrating the boundaries.

Source: IMO MSC.1/Circ.1533, Annex 3, Appendix 2, Test 6, para. 8, p. 10, Fig. 1. This is a paraphrase, not the text of the standard.

## Expected result

All twenty persons navigate the corner without penetrating the walls. IMO gives no numeric limit.

## Deviations

- The leg above the corridor is 8 m long (the exit strip is at y = 8 m to 10 m), not 10 m.
- The walkable polygon has a 2 m by 2 m pocket below the corridor's end that is not in Fig. 1.
- The pass rule is the suite's own: all twenty agents reach the exit, and every agent's centre stays at least its radius, less 1 mm, inside the walkable polygon (decision D16). Because the polygon is not convex, the check also detects cutting across the inner corner.
- Constant desired speed 1.2 m/s, default body radius 0.15 m; one seed (42). The scenario is built in code (tests/vv/test\_imo.py).

## Scenario

The notebook builds the scenario in code.

```{vv-figures} imo-6
:tag: vv-scenario
```

## Result

```{vv-row} imo-6
```
