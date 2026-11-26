// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once
#include "anticipation_velocity_model_state.hpp"
#include "collision_free_speed_model_state.hpp"
#include "collision_free_speed_model_tordeux2016_state.hpp"
#include "custom_model_state.hpp"
#include "generalized_centrifugal_force_model_state.hpp"
#include "geometry/location.hpp"
#include "kernel.hpp"
#include "motivation_collision_free_speed_model_state.hpp"
#include "operational_models/operational_model_state.hpp"
#include "operational_models/operational_model_type.hpp"
#include "routing_target.hpp"
#include "social_force_model_state.hpp"
#include "unique_id.hpp"
#include "visitor.hpp"
#include "warp_driver_model_state.hpp"

#include <boost/container/deque.hpp>
#include <boost/container/options.hpp>
#include <fmt/core.h>

#include <string>
#include <utility>
#include <variant>
class Route;
class BaseStage;

struct GenericAgent {
    using ID = jps::UniqueID<GenericAgent>;
    ID id{};
    /// Unique among the agents of a simulation; empty if the agent has no name. Given when the
    /// agent is added and not to be changed afterwards: Simulation indexes its agents by name
    /// then (Simulation::agent_named) and never learns of another one.
    std::string name;

    /// Invalid, as is stage_id, while the agent is steered to the location in current_target.
    jps::UniqueID<Route> route_id{jps::UniqueID<Route>::invalid};
    jps::UniqueID<BaseStage> stage_id{jps::UniqueID<BaseStage>::invalid};
    /// Whether the agent has reached its current target; until it moves on or is rerouted,
    /// reaching it again is not reported.
    bool target_reached{false};
    /// Whether the agent leaves the simulation at the beginning of the next iteration: it
    /// reached an exit, or was marked for removal.
    bool leaving{false};

    /// Where the agent stands. Only the geometry can say that, so only it can build one.
    Location location;

    // This is evaluated by the "operational level"
    /// Unit vector along the route to the final target. Zero if the agent has reached it.
    Vector route_orientation{};
    RoutingTarget current_target;

    OperationalModelState state{};

    GenericAgent(
        ID id,
        jps::UniqueID<Route> route_id,
        jps::UniqueID<BaseStage> stage_id,
        Location location,
        OperationalModelState state,
        std::string name = {})
        : id(id != ID::invalid ? id : ID{})
        , name(std::move(name))
        , route_id(route_id)
        , stage_id(stage_id)
        , location(location)
        , current_target(location)
        , state(std::move(state))
    {
    }
};

/// Maps agent model data to the operational model type it belongs to. Kept
/// exhaustive on purpose: adding a model type will not compile until the
/// mapping is extended.
inline OperationalModelType model_type_of(const OperationalModelState& model)
{
    return std::visit(
        Overloaded{
            [](const GeneralizedCentrifugalForceModelState&) {
                return OperationalModelType::GeneralizedCentrifugalForce;
            },
            [](const CollisionFreeSpeedModelTordeux2016State&) {
                return OperationalModelType::CollisionFreeSpeedTordeux2016;
            },
            [](const CollisionFreeSpeedModelState&) {
                return OperationalModelType::CollisionFreeSpeed;
            },
            [](const MotivationCollisionFreeSpeedModelState&) {
                return OperationalModelType::MotivationCollisionFreeSpeed;
            },
            [](const AnticipationVelocityModelState&) {
                return OperationalModelType::AnticipationVelocityModel;
            },
            [](const SocialForceModelState&) { return OperationalModelType::SocialForce; },
            [](const WarpDriverModelState&) { return OperationalModelType::WarpDriver; },
            [](const CustomModelState&) { return OperationalModelType::CustomModel; }},
        model);
}

// Chunk size of std::deque is fixed in bytes, leaving room for only a few large elements
template <class Agent>
using AgentContainer = boost::container::
    deque<Agent, void, boost::container::deque_options_t<boost::container::block_size<256>>>;

template <>
struct fmt::formatter<GenericAgent> {
    constexpr auto parse(format_parse_context& ctx) { return ctx.begin(); }

    template <typename FormatContext>
    auto format(const GenericAgent& agent, FormatContext& ctx) const
    {
        return std::visit(
            [&ctx, &agent](const auto& m) {
                return fmt::format_to(
                    ctx.out(),
                    "Agent[id={}, name={}, route={}, stage={}, route_orientation={}, target={}, "
                    "pos={}, "
                    "state={}]",
                    agent.id,
                    agent.name,
                    agent.route_id,
                    agent.stage_id,
                    agent.route_orientation,
                    agent.current_target,
                    agent.location,
                    m);
            },
            agent.state);
    }
};
