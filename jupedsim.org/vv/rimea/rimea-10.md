# Test 10: Allocation of escape routes

**Standard:** [RiMEA 4.1.1](index.md) · **Kind:** analytical

## Definition

A corridor section with 12 adjacent rooms (Fig. 9) holds 23 adults from Fig. 3 with immediate reaction: two persons in each room and one in room 3. The persons in rooms 1, 2, 3, 4, 7, 8, 9 and 10 are assigned to the main exit and all others to the secondary exit. Walking speeds are distributed over the 23 persons.

Source: RiMEA 4.1.1, Test 10, p. 35, Fig. 9. This is a paraphrase, not the text of the standard.

## Expected result

All persons go to the exit they are assigned to. This is a yes/no outcome; RiMEA gives no numeric limits (p. 28).

## Deviations

- Walking speeds are constant (1.3 m/s) and not drawn from the population of Fig. 3. Agents use the default radius of 0.15 m and one seed (42).
- The pass rule is the suite's own: all agents evacuate, and each agent's last recorded position is nearest to the exit it was assigned to. Each room has its own journey fixed to its exit, so the test shows that assigned routes are followed.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/rimea/rimea-10.json`

```{vv-figures} rimea-10
:tag: vv-scenario
```

## Result

```{vv-row} rimea-10
```
