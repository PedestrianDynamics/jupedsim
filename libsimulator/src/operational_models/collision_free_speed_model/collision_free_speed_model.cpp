// SPDX-License-Identifier: LGPL-3.0-or-later
#include "collision_free_speed_model.hpp"

#include "agent_view.hpp"
#include "generic_agent.hpp"
#include "kernel.hpp"
#include "operational_model.hpp"
#include "operational_model_state.hpp"
#include "operational_model_type.hpp"
#include "simulation_error.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <limits>
#include <vector>

namespace
{
/// How far ahead to look for a wall. The repulsion decays with `range_geometry_repulsion`, a few
/// centimetres by default, so a wall this far off contributes "nothing".
constexpr double wall_search_radius = 4.0;
/// How far beyond the body the side lines run, in units of `range_geometry_repulsion`. A wall
/// just outside them pushes with at most exp(-5) of the strength at contact.
constexpr double wall_margin_in_ranges = 5.0;
/// Below this speed [m/s] an agent counts as stuck.
constexpr double stuck_speed = 0.03;
/// Speed [m/s] at which an agent that yields steps back.
constexpr double yield_speed = 0.1;
/// How long [s] an agent that yields keeps stepping back.
constexpr double yield_duration = 0.5;
/// How long [s] an agent waits for a yielding neighbor to make room before it yields itself.
constexpr double yield_patience = 0.3;
} // namespace

OperationalModelType CollisionFreeSpeedModel::type() const
{
    return OperationalModelType::CollisionFreeSpeed;
}

Vector CollisionFreeSpeedModel::compute_next_state(
    const OperationalModelState& current,
    OperationalModelState& next,
    const AgentStep& step) const
{
    const auto& current_state = std::get<State>(current);
    auto neighborhood = step.other_agents_in_range(
        _cut_off_radius, [&step](const NeighborView& n) { return step.no_geometry_between(n); });

    const auto desired_direction = step.route_orientation();
    // The route orientation is a unit vector, or zero when the agent stands on its target or
    // inside an area destination. Normalizing keeps the vision factor a cosine in any case.
    const auto view_direction = desired_direction.normalized();
    Vector neighbor_repulsion{};
    for(const auto& neighbor : neighborhood) {
        neighbor_repulsion += this->neighbor_repulsion(current_state, neighbor, view_direction);
    }

    // The orientation along 'v'; where 'v' has no direction, the current one.
    const auto orientation_along = [&current_state](Vector v) {
        const Vector heading = v.normalized();
        return heading == Vector{} ? current_state.orientation : heading;
    };
    Vector boundary_repulsion{};
    for(const auto& wall : step.walls_ahead(
            orientation_along(desired_direction + neighbor_repulsion) * wall_search_radius,
            current_state.radius +
                wall_margin_in_ranges * current_state.range_geometry_repulsion)) {
        boundary_repulsion += this->boundary_repulsion(current_state, wall);
    }

    auto direction = orientation_along(desired_direction + neighbor_repulsion + boundary_repulsion);
    const auto speed_along = [&](Vector towards) {
        auto spacing = std::numeric_limits<double>::max();
        for(const auto& neighbor : neighborhood) {
            spacing = std::min(spacing, get_spacing(current_state, neighbor, towards));
        }
        return this->optimal_speed(current_state, spacing, current_state.time_gap);
    };

    auto& next_state = std::get<State>(next);
    next_state.yield_time = std::max(current_state.yield_time - step.dt(), 0.0);
    if(current_state.yield_time > 0.0) {
        return yield_step(
            current_state,
            next_state,
            neighborhood,
            view_direction,
            speed_along(-view_direction),
            step);
    }

    auto optimal_speed = speed_along(direction);
    if(optimal_speed < stuck_speed && view_direction != Vector{}) {
        // Stuck along the heading, e.g. two agents in contact, each in the other's way. The
        // speed would stay zero forever. Take the route direction if the agent is not stuck along
        // it; otherwise one of the two yields. The spacing is always measured along the direction
        // of motion, so the agent still cannot run into anyone.
        const auto route_speed = speed_along(view_direction);
        if(route_speed >= stuck_speed) {
            const auto escape = within_clearance(
                current_state, neighborhood, view_direction * route_speed * step.dt());
            // Along the route the wall repulsion no longer steers the agent, so the move itself
            // must keep the radius to the walls.
            if(!step.hits_wall(escape, current_state.radius)) {
                next_state.orientation = view_direction;
                return escape;
            }
        }
        if(yields(current_state, neighborhood, view_direction)) {
            next_state.yield_time = yield_duration;
            return yield_step(
                current_state,
                next_state,
                neighborhood,
                view_direction,
                speed_along(-view_direction),
                step);
        }
    }
    const auto velocity = direction * optimal_speed;
    next_state.orientation = direction;
    return velocity * step.dt();
}

bool CollisionFreeSpeedModel::yields(
    const State& current_state,
    const std::vector<NeighborView>& neighborhood,
    const Vector& route_direction) const
{
    // The neighbor that blocks the route direction most closely.
    const NeighborView* blocker = nullptr;
    auto closest = std::numeric_limits<double>::max();
    for(const auto& neighbor : neighborhood) {
        const auto spacing = get_spacing(current_state, neighbor, route_direction);
        if(spacing < closest) {
            closest = spacing;
            blocker = &neighbor;
        }
    }
    if(blocker == nullptr) {
        return false;
    }
    // A yielding blocker is making room, so this agent waits. If it is still stuck after
    // 'yield_patience', something, e.g. a wall or this agent, keeps the blocker from stepping
    // back; this agent yields too, so a yield passes back through a jam until someone has room.
    // Waiting matters: the blocker's heading changed when it started to yield, so comparing
    // headings now could make both of the pair yield.
    const auto& other = std::get<State>(*blocker->state);
    if(other.yield_time > 0.0) {
        return other.yield_time <= yield_duration - yield_patience;
    }
    // Otherwise only a mutual blockage needs a yield: a blocker heading away will make room.
    const auto towards = blocker->relative_position.normalized();
    const auto theirs = other.orientation.scalar_product(-towards);
    if(theirs <= 0.0) {
        return false;
    }
    // Of the two, the one heading more directly into the other yields. Both compare the
    // headings stored in the last step, so exactly one of them yields; a tie goes by their
    // relative position.
    const auto mine = current_state.orientation.scalar_product(towards);
    if(mine != theirs) {
        return mine > theirs;
    }
    return towards.x() > 0.0 || (towards.x() == 0.0 && towards.y() > 0.0);
}

Vector CollisionFreeSpeedModel::yield_step(
    const State& current_state,
    State& next_state,
    const std::vector<NeighborView>& neighborhood,
    const Vector& route_direction,
    double speed_behind,
    const AgentStep& step) const
{
    if(route_direction == Vector{}) {
        return Vector{};
    }
    next_state.orientation = route_direction;
    // Step back against the route, never faster than the gap behind allows and never closer
    // than the radius to a wall behind.
    const auto step_back = route_direction * (-std::min(yield_speed, speed_behind) * step.dt());
    if(step.hits_wall(step_back, current_state.radius)) {
        return Vector{};
    }
    return within_clearance(current_state, neighborhood, step_back);
}

Vector CollisionFreeSpeedModel::within_clearance(
    const State& current_state,
    const std::vector<NeighborView>& neighborhood,
    const Vector& displacement) const
{
    // The spacing checks only see neighbors in a corridor along the motion. A move out of a
    // blockage goes close past others, so it is shortened until it approaches no neighbor in
    // any direction by more than half of their gap. If that neighbor approaches by at most the
    // other half in the same step, they do not overlap.
    auto fraction = 1.0;
    for(const auto& neighbor : neighborhood) {
        const auto contact = current_state.radius + std::get<State>(*neighbor.state).radius;
        fraction = std::min(
            fraction, clearance_fraction(neighbor.relative_position, contact, displacement));
    }
    return displacement * fraction;
}

double CollisionFreeSpeedModel::clearance_fraction(
    const Vector& relative_position,
    double contact,
    const Vector& displacement)
{
    // The distance after both moved is at least its projection on the line between the old
    // positions, which shrinks by exactly the two moves' components along that line. Bounding
    // each component by half the gap therefore keeps the two apart, whatever else they do.
    const auto distance = relative_position.norm();
    const auto approach = relative_position.scalar_product(displacement);
    if(approach <= 0.0) {
        return 1.0; // moving away from or past this neighbor
    }
    const auto allowed = 0.5 * std::max(distance - contact, 0.0);
    return std::clamp(allowed * distance / approach, 0.0, 1.0);
}

void CollisionFreeSpeedModel::check_model_constraint(
    const GenericAgent& agent,
    const AgentView& view) const
{
    const auto& current_state = std::get<State>(agent.state);

    const auto r = current_state.radius;
    constexpr double r_min = 0.;
    constexpr double r_max = 2.;
    validate_constraint(r, r_min, r_max, "radius", true);

    const auto v0 = current_state.v0;
    constexpr double v0_min = 0.;
    constexpr double v0_max = 10.;
    validate_constraint(v0, v0_min, v0_max, "v0");

    const auto time_gap = current_state.time_gap;
    constexpr double time_gap_min = 0.1;
    constexpr double time_gap_max = 10.;
    validate_constraint(time_gap, time_gap_min, time_gap_max, "timeGap");

    validate_constraint(
        current_state.neighbor_repulsion_anisotropy, 0.0, 1.0, "neighborRepulsionAnisotropy");

    // Both repulsion terms divide by the ranges; any finite strength and range is allowed.
    constexpr double finite_max = std::numeric_limits<double>::max();
    validate_constraint(
        current_state.strength_neighbor_repulsion, 0.0, finite_max, "strengthNeighborRepulsion");
    validate_constraint(
        current_state.range_neighbor_repulsion, 0.0, finite_max, "rangeNeighborRepulsion", true);
    validate_constraint(
        current_state.strength_geometry_repulsion, 0.0, finite_max, "strengthGeometryRepulsion");
    validate_constraint(
        current_state.range_geometry_repulsion, 0.0, finite_max, "rangeGeometryRepulsion", true);

    const auto neighbors = view.other_agents_in_range(2.0);
    for(const auto& neighbor : neighbors) {
        const auto& neighbor_state = std::get<State>(*neighbor.state);
        const auto contanctd_dist = r + neighbor_state.radius;
        const auto distance = neighbor.relative_position.norm();
        if(contanctd_dist >= distance) {
            throw InvalidValueError(
                "Model constraint violation: Agent {} too close to agent {}: distance {}",
                agent.location.xy(),
                agent.location.xy() + neighbor.relative_position,
                distance);
        }
    }

    if(!view.walls_in_range(r).empty()) {
        throw InvalidValueError(
            "Model constraint violation: Agent at {} too close to geometry boundaries, distance "
            "< {}",
            agent.location.xy(),
            r);
    }
}

double CollisionFreeSpeedModel::optimal_speed(
    const State& current_state,
    double spacing,
    double time_gap) const
{
    return std::min(std::max(spacing / time_gap, 0.0), current_state.v0);
}

double CollisionFreeSpeedModel::get_spacing(
    const State& current_state,
    const NeighborView& neighbor,
    const Vector& direction) const
{
    const auto& other = std::get<State>(*neighbor.state);
    const auto distp12 = neighbor.relative_position;
    const auto in_front = direction.scalar_product(distp12) >= 0;
    if(!in_front) {
        return std::numeric_limits<double>::max();
    }

    const auto left = direction.rotate90_deg();
    const auto l = current_state.radius + other.radius;
    bool in_corridor = std::abs(left.scalar_product(distp12)) <= l;
    if(!in_corridor) {
        return std::numeric_limits<double>::max();
    }
    return distp12.norm() - l;
}
Vector CollisionFreeSpeedModel::neighbor_repulsion(
    const State& current_state,
    const NeighborView& neighbor,
    const Vector& view_direction) const
{
    const auto& other = std::get<State>(*neighbor.state);
    const auto [distance, direction] = neighbor.relative_position.norm_and_normalized();
    const auto l = current_state.radius + other.radius;
    // Vision factor as in the GCFM: a neighbor counts with the cosine of its angle to the
    // unit view direction, and not at all when it is behind. Without a view direction every
    // neighbor counts fully.
    const auto vision =
        view_direction == Vector{} ? 1.0 : std::max(view_direction.scalar_product(direction), 0.0);
    const auto anisotropy = current_state.neighbor_repulsion_anisotropy;
    const auto weight = 1.0 - anisotropy + anisotropy * vision;
    return direction * -(weight * current_state.strength_neighbor_repulsion *
                         exp((l - distance) / current_state.range_neighbor_repulsion));
}

Vector CollisionFreeSpeedModel::boundary_repulsion(
    const State& current_state,
    const WallView& boundary) const
{
    const auto l = current_state.radius;
    const auto r_iw = -current_state.strength_geometry_repulsion *
                      exp((l - boundary.distance) / current_state.range_geometry_repulsion);
    return -boundary.normal * r_iw; // The repulsion points away from the agent
}
