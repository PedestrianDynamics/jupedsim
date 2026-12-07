# Test 16: Affiliation to familiar exits

**Standard:** [ISO 20414:2020](index.md) · **Kind:** emergent

## Definition

A room of 10 m by 15 m has two 1 m exits on the 15 m walls, at equal distance from the short end wall. In Scenario 1 one occupant who is unfamiliar with the exits (no pre-evacuation time, 1 m/s) starts 1 m from the short wall at a fixed position equidistant from both exits. In Scenario 2 one occupant affiliated with Exit 2 starts at a position that ISO's text places in the central area at the start of the corridor. Each scenario is repeated until the exit usage changes by less than 1 % with an additional run. The test needs an exit-choice sub-model that represents familiarity. The tester documents whether affiliation has its own sub-model and whether exit choice is deterministic or predictive.

Source: ISO 20414:2020, Test 16, Table 18, pp. 27-28, Fig. 12. This is a paraphrase, not the text of the standard.

## Expected result

The usage of Exit 2 in Scenario 2 is higher than in Scenario 1.

## Deviations

- Affiliation is represented by journey weights. Scenario 1 uses weights of 50 / 50. The affiliated case uses 20 / 80 in favour of Exit 2. The result follows from these input weights and from the harness's proportional split of agents over journeys. No affiliation sub-model is involved, as in NIST Verif.3.3.
- Each scenario has two occupants instead of one. Both scenarios use the same start region.
- The pass rule is the suite's own: with 50 / 50 weights the two exits differ in use by no more than 10 % of all arrivals, and with 20 / 80 weights Exit 2 is used more than Exit 1, over 20 fixed seeds. ISO's repeat-until-stable rule is not used.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/iso/iso-16-familiar-exits.json`

```{vv-figures} iso-16
:tag: vv-scenario
```

## Result

```{vv-row} iso-16
```
