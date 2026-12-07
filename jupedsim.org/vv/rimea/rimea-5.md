# Test 5: Premovement time

**Standard:** [RiMEA 4.1.1](index.md) · **Kind:** analytical

## Definition

Ten persons stand in a room of 8 m by 5 m with an exit 1 m wide in the middle of a 5 m wall. Their premovement times are drawn uniformly between 10 s and 100 s. The test verifies that each person starts moving at an appropriate time.

Source: RiMEA 4.1.1, Test 5, p. 30. This is a paraphrase, not the text of the standard.

## Expected result

Each person starts moving at a time consistent with its premovement time, which lies between 10 s and 100 s. RiMEA gives no tolerance for 'appropriate' and sets no fixed pass limit (p. 28).

## Deviations

- The pass rule is the suite's own: each agent's observed start (the first frame with a displacement above 0.05 m from its spawn point) is within 0.5 s of that agent's own sampled premovement time, and every start lies between 9.9 and 101 s.
- The test pairs agents with their draws by id order, because the runner assigns ids in spawn order and the scenario result does not expose per-agent premovement times.
- RiMEA does not fix where the persons start. The scenario file places them in a 6.6 m by 4.6 m area that covers most of the room, with a constant desired speed of 1.2 m/s, the default radius of 0.15 m and premovement seed 12345 (so the test can recompute each agent's draw).
- The notebook loads the same scenario file but applies a different acceptance rule: a two-sample Kolmogorov-Smirnov test of the start times against the uniform distribution (alpha 0.05).

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/rimea/rimea-05-premovement.json`

```{vv-figures} rimea-5
:tag: vv-scenario
```

## Result

```{vv-row} rimea-5
```
