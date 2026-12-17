# Verif.5.2: Maximum Flow Rates

**Standard:** [NIST TN 1822](index.md) · **Kind:** emergent

## Definition

A room of 8 m by 5 m has a 1 m exit, centered on a 5 m wall. 100 occupants are placed in the room and assigned to the exit. The test is based on IMO Test 4. The test sets a conservative upper limit on the flow through the exit.

Source: NIST TN 1822, Verif.5.2, pp. 38-39. This is a paraphrase, not the text of the standard.

## Expected Result

The flow at the exit over the whole period does not exceed a predefined maximum. TN 1822 gives 1.33 persons/m/s of IMO MSC/Circ.1238 as an example. A model that restricts door flows makes this a verification. A model with emergent flows makes it an external validation requirement. The tester documents the assumptions made for the flow, and for network models shows the sensitivity to the discretization.

## Deviations

- The restricted-flow reading is tested (decision D12): the jupedsim-scenarios exit throughput limiter is switched on at 1.33 persons/s, which is 1.33 persons/m/s for the 1 m exit, and the measured flow must not exceed it. This shows that the limiter enforces its cap. It does not show that the flow of the model without a limiter stays below the threshold.
- The flow without the limiter is reported and not asserted, because the model alone produces a flow well above 1.33 persons/m/s.
- The measured flow is (N - 1) / (t\_last - t\_first) / 1 m over the exit times of the 100 occupants. The pass rule is the suite's own: it must not exceed 1.33 persons/m/s by more than 1 %, an allowance for the 0.1 s trajectory sampling.
- The 100 occupants stand in a 6.6 m by 4.6 m area of the room with the constant desired speed 1.2 m/s and the suite's default body radius of 0.15 m. The test runs one seed (42).

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/nist/nist-5-2-max-flow.json`

```{vv-figures} nist-5-2
:tag: vv-scenario
```

## Result

```{vv-row} nist-5-2
```
