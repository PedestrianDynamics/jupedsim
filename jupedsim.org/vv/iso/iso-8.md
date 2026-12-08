# Test 8: Exit route allocation

**Standard:** [ISO 20414:2020](index.md) · **Kind:** analytical

## Definition

Twelve rooms line a corridor section, six on each side, with a main exit and a secondary exit. Occupants have speeds and characteristics from the expected building population and no pre-evacuation time. The occupants of rooms 1, 2, 3, 4, 7, 8, 9 and 10 are allocated to the main exit and all others to the secondary exit. The tester reports how the destination is set and whether the allocation is a user-defined deterministic one or comes from a predictive sub-model.

Source: ISO 20414:2020, Test 8, Table 9, pp. 18-19, Fig. 5. This is a paraphrase, not the text of the standard.

## Expected result

Every occupant moves to the exit it was allocated to. ISO calls the test a qualitative verification of the model's assignment.

## Deviations

- ISO's text and its figure disagree. Table 9 gives 23 agents. Figure 5 marks one person in each room except room 3, which has two, which is 13 agents. The suite follows the text: 23 agents, two in each room except one in room 3.
- The allocation is a user-defined, deterministic journey per room. The pass rule is the suite's own: after the run every agent's nearest exit, measured from its final position, is the exit allocated to its starting room.
- All agents walk at a constant 1.3 m/s instead of a speed distribution from the building population.
- The layout is redrawn from Figure 5 only approximately: the main exit is 0.9 m wide, and room outlines and exit positions differ in detail. One seed (42) is run.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/iso/iso-08-route-allocation.json`

```{vv-figures} iso-8
:tag: vv-scenario
```

## Result

```{vv-row} iso-8
```
