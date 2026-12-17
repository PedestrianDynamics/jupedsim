# Verif.2.10: People with Movement Disabilities

**Standard:** [NIST TN 1822](index.md) · **Kind:** emergent

## Definition

Room 1 (5 m by 4 m, 1 m above ground) and room 2 (5 m long, at ground level) are joined by a ramp 2 m long and 1.5 m wide. A 1 m wide exit is at the end of room 2. Scenario 1: 24 occupants in zone 1 of room 1 have an unimpeded speed of 1.25 m/s and the default body size of the model. One disabled occupant in zone 2 (a 1 m strip of room 1 at the ramp) walks at 0.8 m/s on horizontal surfaces and 0.4 m/s on the ramp, and occupies more than half the ramp width (above 0.75 m), for example a wheelchair user. Scenario 2: zone 2 holds an occupant like the 24 others. All occupants must reach the exit. The test needs a model that gives agents different sizes.

Source: NIST TN 1822, Verif.2.10, pp. 29-30, Fig. 7. This is a paraphrase, not the text of the standard.

## Expected Result

Occupants of zone 1 reach the exit later in Scenario 1 than in Scenario 2. The evaluation is qualitative: the tester judges whether the model can simulate disabled occupants and their effect on evacuation times. A model without this feature should describe that limitation.

## Deviations

- The pass rule is the suite's own (decision D8): all 25 occupants evacuate in both scenarios, and both the last and the mean exit time of the 24 zone-1 occupants are strictly later in Scenario 1. TN 1822 does not say which statistic of the zone-1 times to compare. The evacuation time of the disabled occupant itself is not used.
- The 1 m level difference is not modelled: the rooms and the ramp are flat. The ramp is a 2 m by 1.5 m region of the floor plan.
- The disabled occupant has a body radius of 0.4 m (0.8 m wide) and desired speeds of 0.8 m/s outside the ramp and 0.4 m/s on it. The suite's builder (standards/utils/movement\_disability.py) sets this desired speed on every step from the occupant's position, because jupedsim-scenarios 0.7.3 applies a speed zone to every agent. The 24 zone-1 occupants keep 1.25 m/s everywhere and the default radius of 0.15 m.
- The test runs one seed (42) with CollisionFreeSpeedModelTordeux2016 set to neighbour repulsion strength 2.6 and range 0.1. The scenario is built in code rather than loaded from a scenario file.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} nist-2-10
:tag: vv-scenario
```

## Result

```{vv-row} nist-2-10
```
