# IMO 11: Staircase

**Standard:** [IMO MSC.1/Circ.1533](index.md) · **Kind:** emergent

## Definition

A room of 8 m by 6 m is connected by a corridor 2 m wide and 12 m long to a stair going up (Fig. 5, p. 13). The population is 150 persons with instant response and Table 3.4 speeds, filling the room. Congestion is identified by local densities above 4 p/m2 for a significant duration (Section 3.1, p. 1), and it is significant if it lasts longer than 10 % of the total assembly time (Section 3.2).

Source: IMO MSC.1/Circ.1533, Annex 3, Appendix 2, Test 11, para. 17, p. 13, Fig. 5; congestion definition Sections 3.1-3.2, p. 1. This is a paraphrase, not the text of the standard.

## Expected result

Congestion forms at the exit from the room. This produces a steady flow in the corridor and congestion at the base of the stairs. IMO gives no numeric limits.

## Deviations

- The room (8 m by 6 m), corridor (2 m by 12 m) and 150 agents with Uniform(0.97, 1.62) m/s speeds follow the standard. The stair is a 2 m by 4 m area after the corridor (its length is the suite's choice) with the exit at its top. JuPedSim has no stair element: the test halves every agent's desired speed while its centre is on the stair.
- The pass rule is the suite's own. Congestion: the mean density over 10 s to 50 s at the room exit and at the stair base is higher than in the middle of the corridor (seed 42: 2.72, 2.02 and 1.66 p/m2), and the mean speed at the room exit and just before the stair is below 0.85 times the corridor speed. Steady flow: the coefficient of variation of the 10 s flows across the corridor midpoint between 10 s and 60 s is below 0.15 (seed 42: 0.06). The 4 p/m2 congestion threshold of Section 3.1 is not used.
- All 150 agents must leave within 300 s. Default body radius 0.15 m; one seed (42). The scenario is built in code (tests/vv/test\_imo.py). ISO 20414 Test 10 checks a similar room-corridor-stair layout with its own scenario file.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} imo-11
:tag: vv-scenario
```

## Result

```{vv-row} imo-11
```
