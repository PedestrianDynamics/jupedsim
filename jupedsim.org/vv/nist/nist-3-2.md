# Verif.3.2: Social Influence

**Standard:** [NIST TN 1822](index.md) · **Kind:** emergent

## Definition

A room of 10 m by 15 m has two 1 m wide exits on the 15 m walls, with their centres 12 m from the bottom 10 m wall. Scenario 1: one occupant (occupant 1) without pre-evacuation time, walking at 1 m/s, stands 1 m from the bottom wall at the same position in every run, equidistant from both exits and with no preferred exit. Scenario 2: a second occupant stands 2 m from the bottom wall and is assigned to Exit 2. Each scenario is repeated until the exit usage changes by no more than 1 % with one more run. The test needs an exit-choice model that includes social interaction.

Source: NIST TN 1822, Verif.3.2, pp. 32-33, Fig. 9. This is a paraphrase, not the text of the standard.

## Expected Result

The usage of Exit 2 by occupant 1 is higher in Scenario 2 than in Scenario 1. The result is a quantitative comparison of exit usage. A model whose exit choice is a user input or the shortest distance should document that limitation, because it then always chooses the closest exit.

## Deviations

- The criterion is not met by this model. CollisionFreeSpeedModelTordeux2016 has no social-influence mechanism, so the two free occupants draw their exit from fixed 50/50 route weights, independent of other occupants, and the Exit 2 usage in Scenario 2 is not raised.
- Scenario 1 has two free occupants instead of one. They start at random positions in a 1.3 m by 1.0 m area around x = 5 m, 0.5 m to 1.5 m from the bottom wall, instead of one fixed position. Scenario 2 adds one occupant, assigned to Exit 2, at about 2 m from the bottom wall.
- The pass rule is the suite's own: over 40 seeds (1 to 40), the Exit 2 fraction of the two free occupants in Scenario 2 must be larger than in Scenario 1. TN 1822 asks to repeat until the usage changes by no more than 1 %, and the suite uses a fixed number of seeds.
- Occupants use the suite's default body radius of 0.15 m.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/nist/nist-3-2-social-influence-1.json`
- `scenarios/nist/nist-3-2-social-influence-2.json`

```{vv-figures} nist-3-2
:tag: vv-scenario
```

## Result

```{vv-row} nist-3-2
```
