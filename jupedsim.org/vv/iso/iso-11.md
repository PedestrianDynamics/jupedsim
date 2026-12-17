# Test 11: Maximum Flow Rates at an Opening/Exit

**Standard:** [ISO 20414:2020](index.md) · **Kind:** analytical

## Definition

A room of 8 m by 5 m has a 1 m exit centered on the 5 m wall. One hundred occupants are placed in the room and assigned to the exit. The flow through the exit over the whole period is compared with a predefined maximum. ISO notes that the test is a verification if the model restricts door flow, and an external validation requirement if flow is emergent. The tester documents which of the two applies and, for emergent flow, defines the threshold from the model's own assumptions. Grid models show the sensitivity to discretization.

Source: ISO 20414:2020, Test 11, Table 12, pp. 21-22. This is a paraphrase, not the text of the standard.

## Expected Result

The flow at the exit does not exceed the predefined maximum. ISO gives 1.33 persons per meter per second (MSC/Circ.1238) as an example value.

## Deviations

- Decision D12: the test switches on the scenario harness's exit throughput limiter at 1.33 persons per second and checks that the measured flow stays at or below the limit (restricted-flow reading). The limiter belongs to the scenario harness, not to the simulation model. The flow without the limiter is printed and not asserted.
- The pass rule is the suite's own: (N - 1) / (t\_last - t\_first) over the agents' last recorded frames, divided by the 1 m exit width, is at most 1.33 persons per meter per second plus a 1 % tolerance for trajectory sampling.
- Occupants walk at a constant 1.2 m/s. No grid sensitivity applies. One seed (42) is run.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/iso/iso-11-max-flow.json`

```{vv-figures} iso-11
:tag: vv-scenario
```

## Result

```{vv-row} iso-11
```
