# IMO 7: Assignment of population demographics

**Standard:** [IMO MSC.1/Circ.1533](index.md) · **Kind:** analytical

## Definition

A panel of males aged 30 to 50 is taken from Table 3.4, whose walking speed on flat terrain is a uniform distribution between 0.97 m/s and 1.62 m/s. The speeds are distributed over a population of 50 persons. The standard intends the assigned speeds to be consistent with the table.

Source: IMO MSC.1/Circ.1533, Annex 3, Appendix 2, Test 7, para. 9, p. 10; Table 3.4, p. 5. This is a paraphrase, not the text of the standard.

## Expected result

The assigned speeds follow the uniform distribution of Table 3.4 (0.97 m/s to 1.62 m/s). IMO gives no statistical test or tolerance.

## Deviations

- The scenario harness offers only constant and Gaussian speed distributions, so the test builds the simulation with jps.Simulation directly. It draws 50 speeds from Uniform(0.97, 1.62) m/s with NumPy (seed 42), assigns them as the agents' desired speeds and reads them back from the simulation.
- The pass rule is the suite's own: every assigned speed lies in \[0.97, 1.62\] m/s and a Kolmogorov-Smirnov test against Uniform(0.97, 1.62) gives p \>= 0.05 (seed 42: p = 0.52). Because the test draws the speeds itself, it verifies that JuPedSim keeps the assigned speeds, not a demographic sampler of JuPedSim.
- The simulation is not advanced. The room is 40 m by 10 m with 50 agents near one wall; default body radius 0.15 m. The scenario is built in code (tests/vv/test\_imo.py).

## Scenario

The notebook builds the scenario in code.

```{vv-figures} imo-7
:tag: vv-scenario
```

## Result

```{vv-row} imo-7
```
