# Verif.4.1: Dynamic availability of exits

**Standard:** [NIST TN 1822](index.md) · **Kind:** analytical

## Definition

A room of 10 m by 15 m has two 1 m wide exits on the 15 m walls, equidistant from the bottom wall. One occupant without pre-evacuation time, walking at 1 m/s, stands in the room. Exit 1 becomes unavailable after 1 s of simulation time. The usage of both exits is checked. The test checks that the model can change the availability of routes over time, for example a door closed by smoke or heat.

Source: NIST TN 1822, Verif.4.1, pp. 35-36, Fig. 11. This is a paraphrase, not the text of the standard.

## Expected result

The occupant does not use Exit 1. A model that cannot simulate dynamic exit availability should document that limitation.

## Deviations

- Not run. The public interface of jupedsim-scenarios 0.7.3 cannot make an exit unavailable during a run: it removes exits only before a run. The test code writes the private agent state of the runner to send the occupant to Exit 2 at 1 s, so it would test the redirect that the test itself makes and not a response of the model to a closed exit.
- The scenario file holds the room, both exits and one occupant with 50/50 journey weights. No time-dependent exit state is part of it.

## Scenario

Scenario files of the package `jupedsim.validation_verification`:

- `scenarios/nist/nist-4-1-dynamic-exits.json`

```{vv-figures} nist-4-1
:tag: vv-scenario
```

## Result

```{vv-row} nist-4-1
```
