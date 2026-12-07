# Test 3: Walking speed down stairs

**Standard:** [RiMEA 4.1.1](index.md) · **Kind:** analytical

## Definition

One person descends a staircase 2 m wide and 10 m long, measured along the slope, at a defined walking speed. The test shows that the person covers the distance in the corresponding time. The considerations of Test 1 apply with adjusted distance, time and speed.

Source: RiMEA 4.1.1, Test 3, p. 29; stair speeds: section 3.2.2.3 and Table 3, pp. 14-15. This is a paraphrase, not the text of the standard.

## Expected result

The person covers the 10 m in the time that follows from the defined stair speed. RiMEA names no stair speed and no time window for this test; Table 3 (p. 15) gives example stair speeds after Fruin, 0.42 to 0.81 m/s downwards. RiMEA sets no fixed pass limit (p. 28).

## Deviations

- The stair is a flat corridor 2 m wide with a speed-factor zone of 0.75, not a stair object. A desired speed of 1.0 m/s then gives 0.75 m/s, inside the Fruin range for descent. The model has no incline.
- The zone covers the whole 10.4 m corridor and the agent walks about 10 m from its start to the exit strip.
- The pass rule is the suite's own: the travel time lies between 13.0 and 13.7 s (10 m at 0.75 m/s is 13.3 s). RiMEA gives no window for this test.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/rimea/rimea-03-downstairs.json`

```{vv-figures} rimea-3
:tag: vv-scenario
```

## Result

```{vv-row} rimea-3
```
