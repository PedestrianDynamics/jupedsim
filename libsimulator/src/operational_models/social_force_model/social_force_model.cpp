// SPDX-License-Identifier: LGPL-3.0-or-later
#include "social_force_model.hpp"

#include "agent_view.hpp"
#include "force_reach.hpp"
#include "generic_agent.hpp"
#include "kernel.hpp"
#include "operational_model.hpp"
#include "operational_model_state.hpp"
#include "operational_model_type.hpp"
#include "simulation_error.hpp"

#include <algorithm>
#include <cmath>
#include <string>

namespace
{
/// How far beyond the body the side lines run, in units of `force_distance`. A wall just outside
/// them pushes with at most exp(-5) of the strength at contact.
constexpr double wall_margin_in_ranges = 5.0;
} // namespace

SocialForceModel::SocialForceModel(double body_force, double friction)
    : _body_force(body_force), _friction(friction)
{
}

OperationalModelType SocialForceModel::type() const
{
    return OperationalModelType::SocialForce;
}

Vector SocialForceModel::compute_next_state(
    const OperationalModelState& current,
    OperationalModelState& next,
    const AgentStep& step) const
{
    const auto& current_state = std::get<State>(current);
    auto forces = driving_force(current_state, step.route_orientation());
    // The repelling forces compete with the driving force from standstill.
    const double driving =
        current_state.mass * current_state.desired_speed / current_state.reaction_time;

    const double neighbor_reach =
        reach_beyond_contact(current_state.agent_scale, current_state.force_distance, driving);
    auto neighborhood = step.other_agents_in_range(_cut_off_radius, [&](const NeighborView& n) {
        const double contact = current_state.radius + std::get<State>(*n.state).radius;
        return n.relative_position.norm() < contact + neighbor_reach && step.no_geometry_between(n);
    });
    Vector f_rep;
    for(const auto& neighbor : neighborhood) {
        f_rep += agent_force(current_state, neighbor);
    }
    forces += f_rep.guarded_division(current_state.mass);
    Vector obstacle_f{};
    const double wall_reach = std::min(
        current_state.radius +
            reach_beyond_contact(
                current_state.obstacle_scale, current_state.force_distance, driving),
        max_wall_search_radius);
    for(const auto& wall : step.walls_ahead(
            (current_state.velocity + forces * step.dt()).normalized() * wall_reach,
            current_state.radius + wall_margin_in_ranges * current_state.force_distance)) {
        obstacle_f += obstacle_force(current_state, wall);
    }
    forces += obstacle_f.guarded_division(current_state.mass);

    const auto velocity = current_state.velocity + forces * step.dt();
    std::get<State>(next).velocity = velocity;
    return velocity * step.dt();
}

void SocialForceModel::check_model_constraint(const GenericAgent& agent, const AgentView& view)
    const
{
    // none of these constraint are given by the paper but are useful to create a simulation that
    // does not break immediately
    auto throw_unless_positive = [](double value, std::string name) {
        if(value <= 0) {
            throw InvalidValueError(
                "Model constraint violation: {} {} not in allowed range, "
                "{} needs to be positive",
                name,
                value,
                name);
        }
    };
    auto throw_if_negative = [](double value, std::string name) {
        if(value < 0) {
            throw InvalidValueError(
                "Model constraint violation: {} {} not in allowed range, "
                "{} must not be negative",
                name,
                value,
                name);
        }
    };

    const auto& current_state = std::get<State>(agent.state);

    const auto mass = current_state.mass;
    throw_unless_positive(mass, "mass");

    const auto desired_speed = current_state.desired_speed;
    throw_if_negative(desired_speed, "desired speed");

    const auto reaction_time = current_state.reaction_time;
    throw_unless_positive(reaction_time, "reaction time");

    const auto radius = current_state.radius;
    throw_if_negative(radius, "radius");

    const auto neighbors = view.other_agents_in_range(2.0);
    for(const auto& neighbor : neighbors) {
        const auto distance = neighbor.relative_position.norm();

        if(current_state.radius >= distance) {
            throw InvalidValueError(
                "Model constraint violation: Agent at {} too close to agent at {}: distance {}, "
                "radius {}",
                agent.location.xy(),
                agent.location.xy() + neighbor.relative_position,
                distance,
                current_state.radius);
        }
    }
    const auto max_radius = current_state.radius / 2;
    if(!view.walls_in_range(max_radius).empty()) {
        throw InvalidValueError(
            "Model constraint violation: Agent at {} too close to geometry boundaries, distance < "
            "{}/2",
            agent.location.xy(),
            current_state.radius);
    }
}

Vector SocialForceModel::driving_force(const State& current_state, Vector e0)
{
    return (e0 * current_state.desired_speed - current_state.velocity)
        .guarded_division(current_state.reaction_time);
};
double SocialForceModel::pushing_force_length(double a, double b, double r, double distance)
{
    return a * exp((r - distance) / b);
}

Vector SocialForceModel::agent_force(const State& current_state, const NeighborView& neighbor) const
{
    const auto& other = std::get<State>(*neighbor.state);

    const double total_radius = current_state.radius + other.radius;

    return force_from_separation(
        -neighbor.relative_position,
        current_state.agent_scale,
        current_state.force_distance,
        total_radius,
        other.velocity - current_state.velocity,
        this->_body_force,
        this->_friction);
};

Vector SocialForceModel::obstacle_force(const State& current_state, const WallView& wall) const
{
    return force_from_separation(
        Point{} - wall.closest_point,
        current_state.obstacle_scale,
        current_state.force_distance,
        current_state.radius,
        -current_state.velocity,
        this->_body_force,
        this->_friction);
}

Vector SocialForceModel::force_from_separation(
    const Vector separation,
    const double a,
    const double b,
    const double radius,
    const Vector velocity,
    const double body_force,
    const double friction)
{
    // todo reduce range of force to 180 degrees
    const double dist = separation.norm();
    double pushing_force_length = SocialForceModel::pushing_force_length(a, b, radius, dist);
    double friction_force_length = 0;
    const Vector n_ij = separation.normalized();
    const Vector tangent = n_ij.rotate90_deg();
    if(dist < radius) {
        pushing_force_length += body_force * (radius - dist);
        friction_force_length = friction * (radius - dist) * (velocity.scalar_product(tangent));
    }
    return n_ij * pushing_force_length + tangent * friction_force_length;
}
