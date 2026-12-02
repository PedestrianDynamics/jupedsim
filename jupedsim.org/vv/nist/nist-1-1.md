# Verif.1.1: Pre-evacuation time distributions

**Standard:** [NIST TN 1822](index.md) · **Kind:** analytical

## Definition

A room of 8 m by 5 m has a 1 m exit. Ten occupants are placed at random positions in it. Each pre-evacuation time distribution that the model offers (for example uniform, normal or log-normal) is assigned to the occupants in turn, and the test is repeated for every such distribution. It is a modified version of IMO Test 5. The test checks that the model assigns the pre-evacuation times as specified.

Source: NIST TN 1822, Verif.1.1, pp. 16-17. This is a paraphrase, not the text of the standard.

## Expected result

Each occupant starts moving at its assigned time, and the responses of the population fall within the specified range. The tester chooses a quantitative method to compare the simulated and the assigned distributions. TN 1822 asks for several runs of the same scenario, because the required number of runs depends on the distribution.

## Deviations

- The suite tests four distributions: uniform U(10, 100) s, gamma, log-normal and Weibull. TN 1822 names only the types, so the parameters (gamma shape 1.291 and scale 103.901, log-normal 4.586 and 0.967, Weibull scale 139.285 and shape 1.195) are the suite's choice. A normal distribution, which the standard names as an example, is not run.
- The pass rule is the suite's own: a one-sample Kolmogorov-Smirnov test of the observed start times against the assigned distribution must give p \> 0.05.
- Each case is one run with 10 occupants (seed 42). TN 1822 asks for repeated runs, and a sample of 10 gives the test little power to separate distributions.
- The start time of an occupant is the first frame in which it has moved more than 0.05 m from its spawn point, so it is measured from the trajectory and not read from the model input.
- Occupants are placed in a 6.6 m by 4.6 m area inside the room, use the constant desired speed 1.2 m/s and the suite's default body radius of 0.15 m.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/nist/nist-1-1-premovement.json`

```{vv-figures} nist-1-1
:tag: vv-scenario
```

## Result

```{vv-row} nist-1-1
```
