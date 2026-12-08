# IMO 4: Exit flow rate

**Standard:** [IMO MSC.1/Circ.1533](index.md) · **Kind:** analytical

## Definition

100 persons stand in a room of 8 m by 5 m. A 1 m wide exit sits at the centre of one of the 5 m walls. The flow rate measured over the whole evacuation must not exceed 1.33 p/s. Section 3.2.6 states the same limit as a specific flow of 1.33 p/m/s for any exit.

Source: IMO MSC.1/Circ.1533, Annex 3, Appendix 2, Test 4, para. 6, p. 9; see also Section 3.2.6, p. 6. This is a paraphrase, not the text of the standard.

## Expected result

The flow does not exceed 1.33 p/s. The text does not define the averaging period beyond "the entire period".

## Deviations

- The exit throughput limiter is switched on at 1.33 p/s (decision D12). The test therefore checks that the limiter holds the flow at the cap. The flow the model produces without the limiter is printed by a second test and is not asserted.
- The flow is (N - 1) / (t\_last - t\_first) over the exit times of the 100 agents, divided by the exit width of 1 m. The standard does not name this window.
- The pass rule is the suite's own: measured flow is at most 1.33 p/s plus a 1 % tolerance.
- The exit is a 1 m by 1 m absorbing square inside the room, against the right-hand 5 m wall, not an opening in the wall. Agents are removed when they touch it.
- The 100 agents start in the left 6 m of the room (x = 0 m to 6 m), not spread over the whole room.
- Agents have a constant desired speed of 1.2 m/s and the suite's default body radius of 0.15 m; one seed (42). The scenario is built in code (tests/vv/test\_imo.py).

## Scenario

The notebook builds the scenario in code.

```{vv-figures} imo-4
:tag: vv-scenario
```

## Result

```{vv-row} imo-4
```
