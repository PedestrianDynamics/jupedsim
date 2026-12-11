// SPDX-License-Identifier: LGPL-3.0-or-later
#include "simulation_clock.hpp"
#include "simulation_error.hpp"
#include "test_common.hpp"

#include <gtest/gtest.h>

#include <cmath>
#include <limits>

TEST(SimulationClock, Construction)
{
    SimulationClock sc{0.5};
    ASSERT_EQ(sc.dt(), 0.5);
    ASSERT_EQ(sc.iteration(), 0);
    ASSERT_EQ(sc.elapsed_time(), 0.0);
}

TEST(SimulationClock, RejectsTimeStepsThatAreNotPositiveAndFinite)
{
    for(const double dt : {0.0, -0.1, std::nan(""), std::numeric_limits<double>::infinity()}) {
        EXPECT_THROW(SimulationClock{dt}, InvalidValueError) << "dt = " << dt;
    }
}
