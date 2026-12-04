# Test 12: Stair flow rates

**Standard:** [ISO 20414:2020](index.md) · **Kind:** emergent

## Definition

Two floors 3 m apart are joined by a stair at 45 degrees with a diagonal of 4.24 m. Five stair widths are tested: 1.0, 1.2, 1.4, 1.6 and 1.8 m. Two scenarios are run for each width: stair down and stair up. In each, 100 occupants with no pre-evacuation time and a speed of 1 m/s start uniformly distributed on one side of the stair. The average flow on the stair is determined for every combination. The tester reports whether the flow is emergent or user-defined.

Source: ISO 20414:2020, Test 12, Table 13, pp. 22-23, Fig. 8. This is a paraphrase, not the text of the standard.

## Expected result

A wider stair gives a higher flow rate. ISO sets no numeric limit.

## Deviations

- Only one scenario is run. The stair is a flat zone, so up and down are identical by construction.
- The stair is a flat 6 m strip with a speed factor of 0.5, so agents walk it at 0.5 m/s instead of 1 m/s. The feeding room is 10 m by 8 m.
- The pass rule is the suite's own: the flow across the middle of the stair, (n - 1) / (t\_last - t\_first), has a positive linear trend over the five widths, the widest stair has a higher flow than the narrowest, and every width yields a flow value. It does not require an increase at every width step.
- The scenario is built in code (standards/iso/scenario\_builders/iso12\_stair\_flow.py) rather than loaded from a scenario file. One seed (42) is run.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} iso-12
:tag: vv-scenario
```

## Result

```{vv-row} iso-12
```
