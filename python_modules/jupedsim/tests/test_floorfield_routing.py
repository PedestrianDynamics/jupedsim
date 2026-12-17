# SPDX-License-Identifier: LGPL-3.0-or-later
import jupedsim as jps
import numpy as np
import pytest
import shapely

MODELS = {
    "collision_free_speed": jps.CollisionFreeSpeedModel,
    "social_force": jps.SocialForceModel,
    "generalized_centrifugal_force": jps.GeneralizedCentrifugalForceModel,
    "anticipation_velocity": jps.AnticipationVelocityModel,
}


def _pillar(axis):
    room = shapely.box(0, 0, 10, 10)
    pillar = shapely.box(4, axis - 1, 6, axis + 1)
    exit_area = shapely.box(9, axis - 1, 10, axis + 1)
    return room.difference(pillar), exit_area, (1, axis), None


def _diagonal():
    room = shapely.box(0, 0, 10, 10).difference(shapely.box(4, 4, 6, 6))
    return room, shapely.box(7.5, 7.5, 8.5, 8.5), (2, 2), None


def _slow_area():
    def slow(x, y):
        return (8 < x) & (x < 12) & (2 < y) & (y < 8)

    return shapely.box(0, 0, 20, 10), shapely.box(19, 4, 20, 6), (2, 5), slow


# Mirror-symmetric about the agent's line of sight. The default floor-field
# cells are 0.2 m, centered at k * 0.2 + 0.1: y = 5.0 is a cell border,
# y = 5.1 a cell center.
LAYOUTS = {
    "pillar_axis_on_cell_border": lambda: _pillar(5.0),
    "pillar_axis_on_cell_center": lambda: _pillar(5.1),
    "pillar_on_a_diagonal_axis": _diagonal,
    "slow_area_of_a_speed_field": _slow_area,
}


def _run(model, layout, seconds=40, floorfield_options=None):
    area, exit_area, start, slow = layout
    builder = jps.GeometryBuilder()
    room = builder.add_region(polygon=area, height=0.0)
    simulation = jps.Simulation(
        model=model,
        geometry=builder.build(),
        floorfield_options=floorfield_options,
    )
    exit_ = simulation.add_target(jps.Exit([(exit_area, room)]))
    if slow is not None:
        grid = simulation.default_speed_fields()[room]
        factor = np.where(slow(*grid.cell_centers), 0.1, 1.0)
        simulation.set_default_speed_field(room, factor * grid.values)
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )
    agent = simulation.add_agent(room.at(*start), route=route)
    track = []
    steps = round(seconds / simulation.delta_time())
    while simulation.agent_count() > 0 and len(track) < steps:
        track.append(agent.location.xy)
        simulation.iterate()
    return simulation.agent_count(), np.array(track)


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("model", MODELS)
def test_an_agent_on_a_symmetry_axis_gets_around_the_obstacle(model, layout):
    area, exit_area, start, slow = LAYOUTS[layout]()
    remaining, track = _run(MODELS[model](), (area, exit_area, start, slow))
    assert remaining == 0, f"stalled at {track[-1]}"
    if slow is not None:
        # The slow area is walkable: the way leads around it, on either side.
        assert not np.any(slow(track[:, 0], track[:, 1]))


@pytest.mark.parametrize("start_x", [3.6, 3.8])
@pytest.mark.parametrize("model", MODELS)
def test_an_agent_on_the_axis_close_to_the_obstacle_gets_around_it(
    model, start_x
):
    # With a narrow wall band the agent gets close to the pillar before the
    # way turns round it.
    area, exit_area, _, slow = _pillar(5.0)
    remaining, track = _run(
        MODELS[model](),
        (area, exit_area, (start_x, 5.0), slow),
        floorfield_options=jps.FloorfieldOptions(wall_influence_radius=0.1),
    )
    assert remaining == 0, f"stalled at {track[-1]}"


def test_the_way_around_a_symmetric_obstacle_is_deterministic():
    first = _run(jps.CollisionFreeSpeedModel(), _pillar(5.0))[1]
    second = _run(jps.CollisionFreeSpeedModel(), _pillar(5.0))[1]
    np.testing.assert_array_equal(first, second)


def test_an_agent_in_a_narrow_corridor_keeps_to_its_center_line():
    # Within the wall influence radius of both walls, the way runs along the
    # center line.
    corridor = shapely.box(0, 0, 20, 0.6)
    layout = corridor, shapely.box(19, 0, 20, 0.6), (1, 0.3), None
    remaining, track = _run(jps.CollisionFreeSpeedModel(), layout)
    assert remaining == 0
    assert np.max(np.abs(np.asarray(track)[:, 1] - 0.3)) < 0.01
