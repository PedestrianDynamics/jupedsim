# Test 1: Pre-evacuation time assignment

**Standard:** [ISO 20414:2020](index.md) · **Kind:** analytical

## Definition

An 8 m by 5 m room has a 1 m exit. Ten occupants are placed at random positions in the room. A pre-evacuation time distribution (for example uniform, normal or log-normal) is imposed through the model's own input facility, and the run is repeated for every distribution family the model embeds. The test checks that each occupant starts to move at the assigned time. The tester chooses a statistical method that suits the distribution and repeats the scenario several times.

Source: ISO 20414:2020, Test 1, Table 2, pp. 11-12. This is a paraphrase, not the text of the standard.

## Expected result

Each occupant starts moving at the appropriate time, and the pre-evacuation times of the whole population fall within the specified range. ISO sets no numeric tolerance.

## Deviations

- The pass rule is the suite's own: the start times of 6 seeded runs (60 samples per case) are compared with 10 000 draws of the assigned distribution by a two-sample Kolmogorov-Smirnov test at alpha = 0.05. The start of movement is the first frame at which an agent has moved more than 0.05 m from its spawn point.
- Three families are tested: uniform U(10, 100) s, normal N(60, 20) s and log-normal (mu = 4.586, sigma = 0.967). The scenario harness also embeds gamma and Weibull, which the suite does not test, although ISO asks for every embedded family.
- The test compares the population with the distribution. It does not check each occupant's realised start time against that occupant's own assigned time.
- Occupants walk at a constant 1.2 m/s. The exit is a 1 m wide, 0.3 m deep strip on the 5 m wall.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/iso/iso-01-premovement.json`

```{vv-figures} iso-1
:tag: vv-scenario
```

## Result

```{vv-row} iso-1
```
