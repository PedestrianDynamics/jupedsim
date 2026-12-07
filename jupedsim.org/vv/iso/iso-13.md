# Test 13: Relationship between flow rate, density and walking speeds in a corridor

**Standard:** [ISO 20414:2020](index.md) · **Kind:** emergent

## Definition

A corridor of 60 m by 2 m is split into three zones of 20 m, with line A between zones 1 and 2 and line B between zones 2 and 3. Occupants with no pre-evacuation time and a speed of 1 m/s are spread uniformly over the whole corridor and walk to the exit on the right. The runs use 60, 120, 240, 360 and 480 occupants (initial densities 0.5, 1, 2, 3 and 4 persons per square metre). The last occupant in zone 2 is placed near line A, and the time it needs from A to B gives its walking speed. The flow at line B is averaged from the start until that occupant reaches B. The density in zone 2 is recorded when that occupant reaches the centre of the zone. The tester may vary the averaging intervals.

Source: ISO 20414:2020, Test 13, Table 14, pp. 23-24, Fig. 9. This is a paraphrase, not the text of the standard.

## Expected result

The speed against density and the flow against density in zone 2 are plotted and compared with the assumptions built into the model. ISO calls the test qualitative and sets no pass limit.

## Deviations

- The test runs 60, 120 and 240 occupants only. The 360 and 480 cases are not run.
- The pass rule is the suite's own: the mean zone-2 speed over line A to line B must not exceed the assigned 1.0 m/s by more than 0.05 m/s. Only agents that start upstream of line A and cross both lines are timed. Agents that start inside zone 2 are left out, because timing them from their first frame would overstate their speed.
- ISO's protocol for the last occupant in zone 2 is not implemented: the speed is the mean over all agents that cross both lines. Density and flow at line B are computed by the scenario builder and not asserted.
- Agents spawn inside a strip inset 0.3 m from the walls, so the initial density is about 1.4 times the nominal value. The scenario is built in code (standards/iso/scenario\_builders/iso13\_corridor\_fd.py) rather than loaded from a scenario file. One seed (42) is run.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} iso-13
:tag: vv-scenario
```

## Result

```{vv-row} iso-13
```
