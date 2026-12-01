// SPDX-License-Identifier: LGPL-3.0-or-later
#include "geometry/location.hpp"
#include "geometry_fixtures.hpp"
#include "kernel.hpp"
#include "routing_target.hpp"

#include <gtest/gtest.h>

#include <cstddef>

class CameCloseToTargetTests : public ::testing::Test
{
public:
    const test_geometries::TwoConnectedRegions rooms = test_geometries::two_rooms();

    Location at(Point p, std::size_t region) const
    {
        return rooms.geometry->get_location(p.x(), p.y(), region);
    }
};

TEST_F(CameCloseToTargetTests, TargetOnTheWayOrBesideIt)
{
    const auto from = at({2, 5}, rooms.room_1);
    const auto to = at({4, 5}, rooms.room_1);

    EXPECT_TRUE(came_close_to_target(from, to, at({3, 5}, rooms.room_1)));
    EXPECT_TRUE(came_close_to_target(from, to, at({3, 5.04}, rooms.room_1)));
    EXPECT_FALSE(came_close_to_target(from, to, at({3, 5.06}, rooms.room_1)));
    EXPECT_TRUE(came_close_to_target(from, to, at({4.04, 5}, rooms.room_1)));
    EXPECT_FALSE(came_close_to_target(from, to, at({4.06, 5}, rooms.room_1)));
}

TEST_F(CameCloseToTargetTests, AgentThatDidNotMove)
{
    const auto where = at({2, 5}, rooms.room_1);
    EXPECT_TRUE(came_close_to_target(where, where, at({2.04, 5}, rooms.room_1)));
    EXPECT_FALSE(came_close_to_target(where, where, at({2.06, 5}, rooms.room_1)));
}

TEST_F(CameCloseToTargetTests, TargetNearASeam)
{
    const auto before_seam = at({9.9, 5}, rooms.room_1);
    const auto between_seams = at({10.5, 5}, rooms.connector);
    const auto behind_seam = at({11.1, 5}, rooms.room_2);
    const auto from = at({9.5, 5}, rooms.room_1);
    const auto to = at({11.5, 5}, rooms.room_2);

    EXPECT_TRUE(came_close_to_target(from, to, before_seam));
    EXPECT_TRUE(came_close_to_target(from, to, behind_seam));

    // A target in a region the agent neither started nor ended the step in is not reached.
    EXPECT_FALSE(came_close_to_target(from, to, between_seams));
    const auto along_seam_from = at({9.99, 4}, rooms.room_1);
    const auto along_seam_to = at({9.99, 6}, rooms.room_1);
    EXPECT_FALSE(
        came_close_to_target(along_seam_from, along_seam_to, at({10.02, 5}, rooms.connector)));
}

TEST(CameCloseToTarget, TargetOnAnotherFloor)
{
    const auto floors = test_geometries::stacked_floors_with_ramp();
    const auto at = [&](Point p, std::size_t region) {
        return floors.geometry->get_location(p.x(), p.y(), region);
    };
    const auto from = at({2, 2}, floors.room_2);
    const auto to = at({4, 2}, floors.room_2);

    EXPECT_FALSE(came_close_to_target(from, to, at({3, 2}, floors.room_1)));
    EXPECT_TRUE(came_close_to_target(from, to, at({3, 2}, floors.room_2)));
}
