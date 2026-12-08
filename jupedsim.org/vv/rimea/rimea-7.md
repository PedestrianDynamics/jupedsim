# Test 7: Allocation of demographic parameters

**Standard:** [RiMEA 4.1.1](index.md) · **Kind:** analytical

## Definition

A group of adults is chosen from Fig. 3, which gives mean walking speed on level ground as a function of age after Weidmann, with a band of one standard deviation. Walking speeds are distributed over a population of 50 persons. The test shows that the distribution of simulated walking speeds is consistent with the distribution in the figure.

Source: RiMEA 4.1.1, Test 7, p. 31; Fig. 3, p. 13 (the English text of Test 7 cites Figure 2 and a table, the German text cites Abb. 3). This is a paraphrase, not the text of the standard.

## Expected result

The simulated speed distribution is consistent with Fig. 3. RiMEA gives no measure of agreement and sets no fixed pass limit (p. 28).

## Deviations

- The population has 50 adults at the ages 20, 30, 40, 50, 60 and 70 years (10, 10, 10, 10, 5 and 5 persons); the age mix is the suite's own choice. Each age gets speeds inside a band 0.04 m/s wide around the mean curve of Fig. 3 (single values of 1.27 and 1.07 m/s at ages 60 and 70). The spread of about 0.3 m/s near age 20 shown in Fig. 3 is not reproduced.
- The pass rule is the suite's own: assigned speeds lie in the age band, the median observed speed of each agent lies in the band within 0.03 m/s, and the mean observed speed does not rise with age. The observed speeds come from free walking in a room of 70 m by 20 m, so the test shows that agents reach their assigned speed.

## Scenario

The notebook builds the scenario in code.

```{vv-figures} rimea-7
:tag: vv-scenario
```

## Result

```{vv-row} rimea-7
```
