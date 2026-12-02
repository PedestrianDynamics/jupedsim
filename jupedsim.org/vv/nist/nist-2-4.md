# Verif.2.4: Assigned occupant demographics

**Standard:** [NIST TN 1822](index.md) · **Kind:** analytical

## Definition

A square room of 100 m by 100 m holds 100 occupants spread evenly. Their walking speeds are assigned from a population chosen to match the building's expected occupants. The test checks that the model assigns these demographic parameters correctly; it is a modified version of IMO Test 7.

Source: NIST TN 1822, Verif.2.4, pp. 20-21. This is a paraphrase, not the text of the standard.

## Expected result

The walking speeds used in the simulation are consistent with the distribution specified in the scenario. The tester chooses a suitable quantitative method to compare the simulated and assigned distributions.

## Deviations

- The scenario has no exit, and ScenarioRunner needs one to place the agents. The test adds an exit with zero throughput, places the 100 agents and reads their desired speeds; it does not advance the simulation.
- The pass rule is the suite's own: the sample mean is within 0.06 m/s of 1.2 m/s, the sample standard deviation within 0.05 m/s of 0.2 m/s, and a Kolmogorov-Smirnov test against Normal(1.2, 0.2) gives p \>= 0.05 (seed 42: mean 1.179 m/s, standard deviation 0.182 m/s, p = 0.22). One seed (42).

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/nist/nist-2-4-demographics.json`

```{vv-figures} nist-2-4
:tag: vv-scenario
```

## Result

```{vv-row} nist-2-4
```
