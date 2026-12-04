# Test 6: Movement around a corner

**Standard:** [RiMEA 4.1.1](index.md) · **Kind:** emergent

## Definition

Twenty persons, spread uniformly over a start area 6 m long, walk towards a corner that turns left. A corridor 10 m long and 2 m wide ends in a turn into an arm 2 m wide and 10 m long. The persons go around the corner without passing through walls.

Source: RiMEA 4.1.1, Test 6, p. 30, Fig. 6 (p. 31; the English text calls it Figure 5). This is a paraphrase, not the text of the standard.

## Expected result

All 20 persons go around the corner without passing through a wall. RiMEA states this as a yes/no outcome and sets no further pass limit (p. 28).

## Deviations

- The vertical arm runs 8 m above the corridor and nothing below it, and the start area is 4 m long. Fig. 6 labels a 10 m arm above the corridor and a start area 6 m long.
- The pass rule is the suite's own: all 20 agents evacuate, and on every sample each agent's centre stays at least its radius, less 1 mm, inside the walkable polygon, so a body overlapping the inner corner fails (decision D16).
- Agents have a constant desired speed (1.0 m/s) and the default radius of 0.15 m. RiMEA's text asks for no speed.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/rimea/rimea-06-corner.json`

```{vv-figures} rimea-6
:tag: vv-scenario
```

## Result

```{vv-row} rimea-6
```
