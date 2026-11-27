# SPDX-License-Identifier: LGPL-3.0-or-later
import jupedsim as jps
import pytest
import shapely


def test_can_query_agents_in_range():
    messages = []

    def log_msg_handler(msg):
        messages.append(msg)

    jps.set_info_callback(log_msg_handler)
    jps.set_warning_callback(log_msg_handler)
    jps.set_error_callback(log_msg_handler)

    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(0, 0), (100, 0), (100, 100), (0, 100)], height=0.0
    )
    simulation = jps.Simulation(
        model=jps.CollisionFreeSpeedModelTordeux2016(),
        geometry=surface.build(),
    )
    exit = simulation.add_target(
        jps.Exit([([(99, 45), (99, 55), (100, 55), (100, 45)], room)])
    )

    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit)]
    )

    initial_agent_positions = [
        (10, 10),
        (20, 10),
        (30, 10),
        (40, 10),
        (50, 10),
    ]

    expected_agent_ids = list()

    for new_pos, id in zip(
        initial_agent_positions,
        range(10, 10 + len(initial_agent_positions)),
    ):
        expected_agent_ids.append(
            simulation.add_agent(
                room.at(*new_pos),
                route=route,
                state=jps.CollisionFreeSpeedModelTordeux2016State(),
            ).id
        )

    actual_ids_in_range = [
        agent.id
        for agent in simulation.agents_in_range(
            room.at(*initial_agent_positions[2]),
            10,
        )
    ]

    actual_ids_in_polygon = [
        agent.id
        for agent in simulation.agents_in_polygon(
            [(39, 11), (39, 9), (51, 9), (51, 11)], region=room
        )
    ]

    assert actual_ids_in_range == [
        expected_agent_ids[1],
        expected_agent_ids[2],
        expected_agent_ids[3],
    ]
    assert actual_ids_in_polygon == [
        expected_agent_ids[3],
        expected_agent_ids[4],
    ]


def test_can_run_simulation():
    messages = []

    def log_msg_handler(msg):
        messages.append(msg)

    # jps.set_debug_callback(log_msg_handler)
    jps.set_info_callback(log_msg_handler)
    jps.set_warning_callback(log_msg_handler)
    jps.set_error_callback(log_msg_handler)

    p1 = shapely.Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
    p2 = shapely.Polygon([(10, 4), (20, 4), (20, 6), (10, 6)])
    surface = jps.GeometryBuilder()
    room = surface.add_region(polygon=p1.union(p2), height=0.0)
    simulation = jps.Simulation(
        model=jps.CollisionFreeSpeedModelTordeux2016(), geometry=surface.build()
    )
    exit_ = simulation.add_target(
        jps.Exit([([(18, 4), (20, 4), (20, 6), (18, 6)], room)])
    )

    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )

    initial_agent_positions = [(7, 7), (1, 3), (1, 5), (1, 7), (2, 7)]

    expected_agent_ids = set()

    for new_pos in initial_agent_positions:
        expected_agent_ids.add(
            simulation.add_agent(
                room.at(*new_pos),
                route=route,
                state=jps.CollisionFreeSpeedModelTordeux2016State(),
            ).id
        )

    actual_agent_ids = {agent.id for agent in simulation.agents()}

    assert actual_agent_ids == expected_agent_ids

    agent = simulation.add_agent(
        room.at(6, 6),
        route=route,
        state=jps.CollisionFreeSpeedModelTordeux2016State(),
    )

    for actual, expected in zip(simulation.agents(), initial_agent_positions):
        assert actual.location.xy == expected

    simulation.mark_agent_for_removal(agent)
    simulation.iterate()

    with pytest.raises(jps.SimulationError, match=r"Unknown agent id \d+"):
        simulation.mark_agent_for_removal(agent)

    while simulation.agent_count() > 0:
        simulation.iterate()
        assert simulation.iteration_count() < 2000


def test_get_single_agent_from_simulation():
    messages = []

    def log_msg_handler(msg):
        messages.append(msg)

    # jps.set_debug_callback(log_msg_handler)
    jps.set_info_callback(log_msg_handler)
    jps.set_warning_callback(log_msg_handler)
    jps.set_error_callback(log_msg_handler)

    p1 = shapely.Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
    p2 = shapely.Polygon([(10, 4), (20, 4), (20, 6), (10, 6)])
    surface = jps.GeometryBuilder()
    room = surface.add_region(polygon=p1.union(p2), height=0.0)
    simulation = jps.Simulation(
        model=jps.CollisionFreeSpeedModelTordeux2016(), geometry=surface.build()
    )
    exit_id = simulation.add_target(
        jps.Exit([([(18, 4), (20, 4), (20, 6), (18, 6)], room)])
    )

    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_id)]
    )
    initial_agent_positions = [(7, 7), (1, 3), (1, 5), (1, 7), (2, 7)]

    agent_ids = set()

    for new_pos in initial_agent_positions:
        agent_ids.add(
            simulation.add_agent(
                room.at(*new_pos),
                route=route,
                state=jps.CollisionFreeSpeedModelTordeux2016State(),
            ).id
        )

    for agent_id in agent_ids:
        assert simulation.agent(agent_id).id == agent_id


def test_get_agent_non_existing_agent_from_simulation():
    messages = []

    def log_msg_handler(msg):
        messages.append(msg)

    # jps.set_debug_callback(log_msg_handler)
    jps.set_info_callback(log_msg_handler)
    jps.set_warning_callback(log_msg_handler)
    jps.set_error_callback(log_msg_handler)

    p1 = shapely.Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
    p2 = shapely.Polygon([(10, 4), (20, 4), (20, 6), (10, 6)])
    surface = jps.GeometryBuilder()
    room = surface.add_region(polygon=p1.union(p2), height=0.0)
    simulation = jps.Simulation(
        model=jps.CollisionFreeSpeedModelTordeux2016(), geometry=surface.build()
    )

    exit_id = simulation.add_target(
        jps.Exit([([(18, 4), (20, 4), (20, 6), (18, 6)], room)])
    )

    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_id)]
    )

    agent = simulation.add_agent(
        room.at(7, 7),
        route=route,
        state=jps.CollisionFreeSpeedModelTordeux2016State(),
    )

    assert simulation.agent(agent.id) == agent

    with pytest.raises(KeyError, match="no agent with id 1000"):
        simulation.agent(1000)

    simulation.mark_agent_for_removal(agent)
    simulation.iterate()
    with pytest.raises(jps.SimulationError, match="unknown Agent"):
        agent.state  # noqa: B018

    simulation.close()
    with pytest.raises(jps.SimulationError, match="in state Closed"):
        simulation.agent(agent.id)


def test_agent_can_be_removed_from_simulation():
    messages = []

    def log_msg_handler(msg):
        messages.append(msg)

    # jps.set_debug_callback(log_msg_handler)
    jps.set_info_callback(log_msg_handler)
    jps.set_warning_callback(log_msg_handler)
    jps.set_error_callback(log_msg_handler)

    p1 = shapely.Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
    p2 = shapely.Polygon([(10, 4), (20, 4), (20, 6), (10, 6)])
    surface = jps.GeometryBuilder()
    room = surface.add_region(polygon=p1.union(p2), height=0.0)
    simulation = jps.Simulation(
        model=jps.CollisionFreeSpeedModelTordeux2016(), geometry=surface.build()
    )
    exit_ = simulation.add_target(
        jps.Exit([([(18, 4), (20, 4), (20, 6), (18, 6)], room)])
    )

    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_)]
    )

    initial_agent_positions = [(7, 7), (1, 3), (1, 5), (1, 7), (2, 7)]

    expected_agent_ids = set()

    for new_pos in initial_agent_positions:
        expected_agent_ids.add(
            simulation.add_agent(
                room.at(*new_pos),
                route=route,
                state=jps.CollisionFreeSpeedModelTordeux2016State(),
            ).id
        )

    actual_agent_ids = {agent.id for agent in simulation.agents()}
    assert actual_agent_ids == expected_agent_ids

    # remove one agent form simulation
    agent_removed = simulation.agent(actual_agent_ids.pop())
    expected_agent_ids.remove(agent_removed.id)

    simulation.mark_agent_for_removal(agent_removed)
    simulation.iterate()
    actual_agent_ids = {agent.id for agent in simulation.agents()}
    assert actual_agent_ids == expected_agent_ids

    # try removing the same agent will raise an error
    with pytest.raises(jps.SimulationError, match=r"Unknown agent id \d+"):
        simulation.mark_agent_for_removal(agent_removed)

    # remove second agent form simulation
    second_agent_removed = simulation.agent(actual_agent_ids.pop())
    expected_agent_ids.remove(second_agent_removed.id)

    simulation.mark_agent_for_removal(second_agent_removed)
    simulation.iterate()
    actual_agent_ids = {agent.id for agent in simulation.agents()}
    assert actual_agent_ids == expected_agent_ids


def test_agent_can_not_be_added_outside_geometry():
    messages = []

    def log_msg_handler(msg):
        messages.append(msg)

    jps.set_info_callback(log_msg_handler)
    jps.set_warning_callback(log_msg_handler)
    jps.set_error_callback(log_msg_handler)

    surface = jps.GeometryBuilder()
    room = surface.add_region(
        boundary=[(0, 0), (100, 0), (100, 100), (0, 100)], height=0.0
    )
    simulation = jps.Simulation(
        model=jps.CollisionFreeSpeedModelTordeux2016(),
        geometry=surface.build(),
    )

    exit_id = simulation.add_target(
        jps.Exit([([(99, 45), (99, 55), (100, 55), (100, 45)], room)])
    )
    route = simulation.add_route(
        [jps.FixedTransition(jps.AGENT_LOCATION, exit_id)]
    )

    agent_position = (50, 50)

    simulation.add_agent(
        room.at(*agent_position),
        route=route,
        state=jps.CollisionFreeSpeedModelTordeux2016State(),
    )

    with pytest.raises(
        jps.SimulationError,
        match=r"Point \(-50, -50\) is not in region 0",
    ):
        assert simulation.add_agent(
            room.at(-50, -50),
            route=route,
            state=jps.CollisionFreeSpeedModelTordeux2016State(),
        )


@pytest.mark.parametrize("level", ["debug", "info", "warning", "error"])
def test_log_callback_setters_are_the_native_functions(level):
    setter = getattr(jps, f"set_{level}_callback")
    assert setter is getattr(jps.pyjupedsim, f"set_{level}_callback")
    assert f"Set receiver for {level} messages" in setter.__doc__
    setter(fn=lambda msg: None)  # the keyword name stays "fn"


def test_build_info_is_native():
    info = jps.get_build_info()
    assert type(info) is jps.BuildInfo
    assert jps.get_build_info is jps.pyjupedsim.get_build_info
    assert not hasattr(jps, "buildinfo")
    assert info.library_version == jps.__version__
    assert repr(info) == (
        f"JuPedSim {info.library_version}:\n"
        "--------------------------------\n"
        f"Commit: {info.git_commit_hash} from {info.git_branch}"
        f" on {info.git_commit_date}\n"
        f"Compiler: {info.compiler} ({info.compiler_version})"
    )
    assert repr(jps.BuildInfo()) == repr(info)
    assert "SHA1 commit hash" in jps.BuildInfo.git_commit_hash.__doc__
    assert "printable" in jps.get_build_info.__doc__
