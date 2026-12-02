# Test 6: Horizontal counter-flows (rooms)

**Standard:** [ISO 20414:2020](index.md) · **Kind:** emergent

## Definition

Two rooms of 10 m by 10 m are joined by a corridor 10 m long and 2 m wide, which starts and ends at the centre of one side of each room. One hundred occupants with no pre-evacuation time and speeds drawn from the building population start in room 1, packed from the left at the highest possible density, and move to room 2. The time the last of them enters room 2 is recorded. The run is repeated with 10, 50 and 100 additional occupants of the same kind starting in room 2 and moving to room 1 at the same time. The tester discusses how large the time increases are and documents any long-term blocking.

Source: ISO 20414:2020, Test 6, Table 7, pp. 15-16, Fig. 3. This is a paraphrase, not the text of the standard.

## Expected result

The recorded time increases with the number of occupants in counter-flow. ISO calls the evaluation qualitative and sets no numeric limit.

## Deviations

- Decision D10: a level in which some room-1 occupant does not reach room 2 within the 200 s budget is reported as 'blocking documented'. It counts as later than every level that completes, as ISO asks for blocking to be documented and not treated as a failure. In the result table such a level shows as "— (not reached)".
- The pass rule is the suite's own: the last room-2 entry times of the levels that complete must increase strictly, no completing level may follow a blocked one, and the level without counter-flow must complete. Room 2 is entered at the first frame with x of 20 m or more, the far end of the corridor.
- All occupants walk at a constant 1.2 m/s instead of a speed distribution from the building population.
- The 100 room-1 occupants start at random positions in a 2.5 m by 9.6 m strip along the left wall (mean density about 4.2 persons per square metre), which may be below the maximum possible density. Counter-flow occupants start in a strip against the right wall. One seed (42) is run.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/iso/iso-06-counterflow-0.json`
- `scenarios/iso/iso-06-counterflow-10.json`
- `scenarios/iso/iso-06-counterflow-50.json`
- `scenarios/iso/iso-06-counterflow-100.json`

```{vv-figures} iso-6
:tag: vv-scenario
```

## Result

```{vv-row} iso-6
```
