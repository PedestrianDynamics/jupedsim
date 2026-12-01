// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once

#include "destination.hpp"
#include "geometry/location.hpp"
#include "kernel.hpp"
#include "line_segment.hpp"
#include "visitor.hpp"

#include <fmt/core.h>

#include <variant>

using RoutingTarget = std::variant<Destination, Location>;

/// How close an agent must come to a location it is steered to, to have reached it, in m.
/// Reaching it does not change how the agent moves: it keeps steering to the location.
constexpr double steering_arrival_tolerance = 0.05;
constexpr double steering_arrival_tolerance_squared =
    steering_arrival_tolerance * steering_arrival_tolerance;

/// Whether an agent that walked straight from @p from to @p to came within
/// steering_arrival_tolerance of @p target. @p from or @p to must be in the region of @p target.
inline bool came_close_to_target(const Location& from, const Location& to, const Location& target)
{
    if(from.region() != target.region() && to.region() != target.region()) {
        return false;
    }
    const Point closest = LineSegment{from.xy(), to.xy()}.shortest_point(target.xy());
    return distance_squared(closest, target.xy()) <= steering_arrival_tolerance_squared;
}

template <>
struct fmt::formatter<RoutingTarget> {
    constexpr auto parse(format_parse_context& ctx) { return ctx.begin(); }

    template <typename FormatContext>
    auto format(const RoutingTarget& target, FormatContext& ctx) const
    {
        return std::visit(
            Overloaded{
                [&ctx](const Destination& d) { return fmt::format_to(ctx.out(), "{}", d); },
                [&ctx](const Location& l) { return fmt::format_to(ctx.out(), "{}", l); }},
            target);
    }
};
