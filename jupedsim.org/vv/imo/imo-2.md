# IMO 2: Maintaining a set walking speed up a staircase

**Standard:** [IMO MSC.1/Circ.1533](index.md) · **Kind:** analytical

## Definition

One person on a stair 2 m wide and 10 m long, measured along the incline, walks at a set speed of 1 m/s.

Source: IMO MSC.1/Circ.1533, Annex 3, Appendix 2, Test 2, para. 4, p. 9. This is a paraphrase, not the text of the standard.

## Expected result

The person covers the 10 m in 10 s. IMO gives no tolerance. The paragraph does not say how the set speed relates to the stair speeds of Table 3.5 (Annex 3, p. 6).

## Deviations

- The stair is a flat polygon (10.4 m by 2 m) covered by one speed-factor zone with factor 0.5. It has no incline, no steps and no direction. The test does not distinguish up from down.
- The desired speed is set to 2.0 m/s, so that desired speed times zone factor equals 1 m/s on the whole polygon (decision D14). The test checks that the zone factor is applied, not that the model reproduces a stair speed from Table 3.5.
- The agent starts in a 0.3 m by 0.4 m patch at the left end, and the exit is a strip 0.2 m deep and 0.4 m wide at the right end, so the walked distance is about 10 m in plan view.
- The pass rule is the suite's own: the evacuation time lies between 9.5 s and 10.5 s (10 s +/- 0.5 s).
- The scenario is built in code (tests/vv/test\_imo.py); one seed (42).

## Scenario

The notebook builds the scenario in code.

```{vv-figures} imo-2
:tag: vv-scenario
```

## Result

```{vv-row} imo-2
```
