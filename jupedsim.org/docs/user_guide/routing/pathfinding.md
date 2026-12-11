<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Control pathfinding

## Inspecting travel times

- Query the estimated travel time from one location or inspect the grid for a whole region.
- Plot a floor field and explain the effects of grid size and the distance over which walls influence the speed field.
- Show how to save travel-time fields with a trajectory.

## Making an area costly for all targets

- Read a region's default speed field and reduce the speeds in selected cells.
- Show how the new travel times guide agents around the area.
- Explain which targets use the region's default speed field.

## Making an area costly for one target

- Apply a custom speed field to an exit while another target uses the default field.
- Compare the paths toward those two targets.
- Restore the default speed field for the exit.

## Updating a speed field for congestion

- Estimate local density from agent positions and use it to update routing speeds between iterations.
- Explain when updated fields are recomputed and how the update interval affects that work.
- Compare the areas agents head toward with and without congestion-based updates.
