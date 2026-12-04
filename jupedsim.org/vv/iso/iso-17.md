# Test 17: Route choice based on geometric layout

**Standard:** [ISO 20414:2020](index.md) · **Kind:** emergent

## Definition

A two-floor structure joins a start area and a target area by two flights of stairs plus a corridor on the ground floor, and by a longer corridor on the upper floor. One occupant starts in the start area and is assigned to the target. The tester reports whether the route was specified by the user or came from the model's default route-choice algorithm. Models that handle groups in aggregate may run more than one occupant.

Source: ISO 20414:2020, Test 17, Table 19, pp. 28-29, Fig. 13. This is a paraphrase, not the text of the standard.

## Expected result

The occupant takes the short path through the lower floor or the longer path on the upper floor, and the path matches the route-choice algorithm of the model. ISO calls the test a qualitative check of the adopted behaviour.

## Deviations

- Both floors are flattened into one 2D polygon. The stairs are strips with a speed factor of 0.5, and the lower corridor is drawn as a separate strip offset below the upper ring.
- Ten agents at 1.2 m/s are run instead of one. Route choice is left to the model's default shortest-path routing.
- The pass rule is the suite's own: the shortcut must be shorter than the long way on the suite's rough plan-view length estimates (which leave out the vertical offset of the lower corridor), and more than half of the ten agents must take it. An agent counts as taking the shortcut if it enters a stair strip.
- The scenario is built in code (standards/iso/scenario\_builders/iso17\_route\_choice.py) rather than loaded from a scenario file. One seed (42) is run.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} iso-17
:tag: vv-scenario
```

## Result

```{vv-row} iso-17
```
