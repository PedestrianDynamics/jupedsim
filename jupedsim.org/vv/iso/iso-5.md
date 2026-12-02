# Test 5: Assigned occupant demographics

**Standard:** [ISO 20414:2020](index.md) · **Kind:** analytical

## Definition

A square room of 100 m by 100 m holds 100 occupants spread evenly. Walking speeds are assigned from a population chosen to match the expected building occupancy, and the data source is documented (ISO points to Lord et al., 2005, for example distributions). The test checks that the walking speeds the model produces agree with the assigned distribution, over several runs, with a statistical method chosen by the tester.

Source: ISO 20414:2020, Test 5, Table 6, pp. 14-15. This is a paraphrase, not the text of the standard.

## Expected result

The simulated walking-speed distribution is consistent with the distribution specified in the scenario.

## Deviations

- Desired speeds follow a Gaussian with mean 1.2 m/s and standard deviation 0.2 m/s. This is the suite's choice and is not tied to a published building population.
- The scenario file has no exit. The test adds a full-width exit along the x = 100 m wall and measures each agent's median step speed while it walks the room.
- The pass rule is the suite's own: over 3 seeded runs, the pooled mean and standard deviation of the measured speeds are each within 0.05 m/s of the assigned values, and the median of the per-run two-sample Kolmogorov-Smirnov p-values is above 0.05.
- Agents are placed at random positions in the central 90 m by 90 m area, not on a regular grid.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/iso/iso-05-demographics.json`

```{vv-figures} iso-5
:tag: vv-scenario
```

## Result

```{vv-row} iso-5
```
