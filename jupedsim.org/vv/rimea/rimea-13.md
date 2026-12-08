# Test 13: Fundamental diagram on stairs

**Standard:** [RiMEA 4.1.1](index.md) · **Kind:** emergent

## Definition

Two geometries differ only in the direction of the stair (Fig. 17): a room of 10 m by 10 m opens into a corridor 2 m wide that holds a stair 5 m long between a 2 m approach and a 2 m exit leg. The captions of Fig. 17 disagree (German: downwards, English: upwards); the sketch serves both directions. 100 agents of the RiMEA standard population, with no response time, start in the room and walk to the goal. Speed and density refer to the horizontally projected stair area. Field data (Fig. 16) show lower speeds upwards than downwards. The test shows that the walking speeds lie within the spread of Fig. 16 and that they are higher downwards than upwards.

Source: RiMEA 4.1.1, Test 13, pp. 42-43, Figs. 16 and 17; stair speeds: Table 3, p. 15. This is a paraphrase, not the text of the standard.

## Expected result

The speeds lie within the spread of the field data in Fig. 16 and are higher on the way down than on the way up. RiMEA sets no further pass limit (p. 28).

## Deviations

- The stair is a flat zone of 5 m by 2 m in the corridor with speed factors of 0.5 (up) and 0.7 (down), not a stair object. That the downward speed exceeds the upward speed is largely set by these input factors.
- The 100 agents form seven groups with desired speeds from 0.96 to 1.34 m/s, labelled after the groups of Table 3. This is not the RiMEA standard population (section 3.2.4, p. 16: 50 % men and 50 % women, age normally distributed with mean 50 and standard deviation 20 years, 10 to 85 years). Agents have the default radius of 0.15 m.
- The spread of Fig. 16 is replaced by a coded envelope (mean plus or minus one standard deviation of a fast and a slow sub-population, function corbetta\_envelope\_bounds in standards/rimea/scenario\_builders/rimea13\_stairs.py). Its coefficients are not yet checked against Fig. 16.
- The pass rule is the suite's own (decision D13): at least 25 % of the speed samples of each direction lie inside the coded envelope, at least 70 % of the shared density bins (0.6 to 1.5 persons per m²) show a higher speed downwards, and the mean over those bins is higher downwards. The test publishes the fraction inside the envelope for each direction. RiMEA asks for all speeds to lie within the spread.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} rimea-13
:tag: vv-scenario
```

## Result

```{vv-row} rimea-13
```
