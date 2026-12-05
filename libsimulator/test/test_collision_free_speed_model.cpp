// SPDX-License-Identifier: LGPL-3.0-or-later
#include "collision_free_speed_model.hpp"
#include "kernel.hpp"

#include <gtest/gtest.h>

TEST(ClearanceFraction, MovingAwayIsNotLimited)
{
    EXPECT_EQ(CollisionFreeSpeedModel::clearance_fraction({1, 0}, 0.4, {-1, 0}), 1.0);
    EXPECT_EQ(CollisionFreeSpeedModel::clearance_fraction({1, 0}, 0.4, {0, 1}), 1.0);
}

TEST(ClearanceFraction, FarNeighborIsNotLimited)
{
    // Approach 0.1 * 2 / sqrt(5) along the line, well below half the gap of about 0.92.
    EXPECT_EQ(CollisionFreeSpeedModel::clearance_fraction({2, 1}, 0.4, {0.1, 0}), 1.0);
}

TEST(ClearanceFraction, ShortStepIsNotLimited)
{
    EXPECT_EQ(CollisionFreeSpeedModel::clearance_fraction({1, 0}, 0.4, {0.1, 0}), 1.0);
}

TEST(ClearanceFraction, HeadOnStopsAtHalfTheGap)
{
    // Gap 0.6: the agent may close 0.3 of it.
    const auto fraction = CollisionFreeSpeedModel::clearance_fraction({1, 0}, 0.4, {1, 0});
    EXPECT_NEAR(fraction, 0.3, 1e-12);
}

TEST(ClearanceFraction, PassingCloseStopsAtHalfTheGap)
{
    // The neighbor is beside the path, outside a corridor of width 2 * contact.
    const Vector neighbor{0.5, 0.35};
    const auto contact = 0.3;
    const Vector displacement{1, 0};
    const auto fraction =
        CollisionFreeSpeedModel::clearance_fraction(neighbor, contact, displacement);
    ASSERT_GT(fraction, 0.0);
    ASSERT_LT(fraction, 1.0);
    const auto approach = neighbor.normalized().scalar_product(displacement * fraction);
    EXPECT_NEAR(approach, 0.5 * (neighbor.norm() - contact), 1e-12);
}

TEST(ClearanceFraction, InContactNoStepTowards)
{
    EXPECT_NEAR(
        CollisionFreeSpeedModel::clearance_fraction({0.4, 0}, 0.4, {0.1, 0.05}), 0.0, 1e-12);
}

namespace
{
/// Distance between two agents after both moved by their clearance-limited displacement.
double distance_after_both_move(
    const Vector& a_to_b,
    double contact,
    const Vector& move_a,
    const Vector& move_b)
{
    const auto fa = CollisionFreeSpeedModel::clearance_fraction(a_to_b, contact, move_a);
    const auto fb = CollisionFreeSpeedModel::clearance_fraction(-a_to_b, contact, move_b);
    return (a_to_b + move_b * fb - move_a * fa).norm();
}
} // namespace

TEST(ClearanceFraction, TwoAgentsMovingTowardsEachOtherDoNotOverlap)
{
    EXPECT_GE(distance_after_both_move({0.5, 0.1}, 0.4, {0.2, 0.05}, {-0.15, -0.1}), 0.4);
}

TEST(ClearanceFraction, TwoAgentsSidestepTowardsEachOtherDoNotOverlap)
{
    // Both move mostly sideways and a little towards each other. Measured against the
    // neighbor's old position each move looks harmless; together they close the gap.
    const auto after =
        distance_after_both_move({0.240001, 0}, 0.24, {0.0000006, 0.001}, {-0.0000006, 0.001});
    EXPECT_GE(after, 0.24);
}
