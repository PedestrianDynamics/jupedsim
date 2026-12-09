<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Strategies for route branching

## Round-robin transition

- Use a weighted transition to distribute agents among multiple targets.
- Show how weights determine the proportion of choices.
- Show how the transition works at route entry and after a waypoint.

## Least-targeted transition

- Choose the candidate with the fewest agents currently heading toward it.
- Explain how agents on other routes count and how ties are resolved.
- Show how the choice changes when one exit already has agents heading toward it.
