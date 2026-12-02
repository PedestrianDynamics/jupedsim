# Test 7: Overtaking people with movement disabilities

**Standard:** [ISO 20414:2020](index.md) · **Kind:** emergent

## Definition

Room 1 (5 m by 4 m) and room 2 (5 m by 4 m) are joined by a ramp 12 m long and 1.5 m wide, with a 1 m exit at the end of room 2. Room 1 contains zone 1, which holds 24 occupants walking at 1.25 m/s with the model's default body size, and zone 2, a 1 m strip at the ramp entrance. In Scenario 1 zone 2 holds one occupant with a disability: 0.8 m/s on flat ground, 0.4 m/s on the ramp, occupying more than half the ramp width (0.75 m), for example a wheelchair user. In Scenario 2 the zone-2 occupant is like the other 24. Everyone must reach the exit. A model that cannot represent such occupants documents that limitation.

Source: ISO 20414:2020, Test 7, Table 8, pp. 16-18, Fig. 4. This is a paraphrase, not the text of the standard.

## Expected result

The zone-1 occupants reach the exit later in Scenario 1 than in Scenario 2. ISO calls the test a qualitative verification of emergent behaviour and sets no numeric limit.

## Deviations

- The pass rule is the suite's own (decision D8): both the last and the mean exit time of the 24 zone-1 occupants are later in Scenario 1 than in Scenario 2. The disabled occupant is not part of either measure.
- The scenario is built in code (standards/utils/movement\_disability.py) rather than loaded from a scenario file. The builder sets the disabled occupant's desired speed at every step from its position, because the scenario harness applies speed zones to all agents.
- The disabled occupant has a radius of 0.4 m (0.8 m wide) and a desired speed of 0.8 m/s on the flat and 0.4 m/s on the ramp. The other 24 occupants walk at 1.25 m/s everywhere, including on the ramp, with the suite's default radius of 0.15 m.
- The ramp is flat. The 1 m height difference between the rooms is not modelled. One seed (42) is run.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} iso-7
:tag: vv-scenario
```

## Result

```{vv-row} iso-7
```
