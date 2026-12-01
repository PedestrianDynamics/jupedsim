// SPDX-License-Identifier: LGPL-3.0-or-later
#include "agent_generations.hpp"
#include "collision_free_speed_model_tordeux2016_state.hpp"
#include "generic_agent.hpp"
#include "geometry/location.hpp"
#include "geometry_fixtures.hpp"
#include "kernel.hpp"
#include "unique_id.hpp"

#include <gtest/gtest.h>

#include <stdexcept>

class AgentGenerationsTests : public ::testing::Test
{
public:
    const test_geometries::SingleRoom room = test_geometries::rectangle({-10, -10}, {10, 10});
    AgentGenerations agents{};

    GenericAgent::ID add_agent(Point p)
    {
        agents.current().emplace_back(
            GenericAgent::ID::invalid,
            jps::UniqueID<Route>::invalid,
            jps::UniqueID<BaseStage>::invalid,
            room.geometry->get_location(p.x(), p.y(), room.room_id),
            CollisionFreeSpeedModelTordeux2016State{});
        return agents.current().back().id;
    }
};

TEST_F(AgentGenerationsTests, ThrowingStepLeavesTheAgentsAsTheyWere)
{
    const auto first = add_agent({0, 0});
    const auto second = add_agent({1, 0});

    const auto fail_at_second = [&](const GenericAgent& current, GenericAgent& next) {
        if(current.id == second) {
            throw std::runtime_error("model error");
        }
        next.location.move_on_surface({5, 0});
    };
    EXPECT_THROW(agents.step(fail_at_second), std::runtime_error);

    EXPECT_EQ(agents.find(first)->location.xy(), Point(0, 0));
    EXPECT_EQ(agents.find(second)->location.xy(), Point(1, 0));
}
