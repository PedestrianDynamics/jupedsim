// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once

#include "agent_generations.hpp"
#include "generic_agent.hpp"
#include "geometry/location.hpp"
#include "records.hpp"
#include "route.hpp"
#include "routing_target.hpp"
#include "stage.hpp"
#include "stage_manager.hpp"

#include <memory>
#include <unordered_map>
#include <vector>

class StrategicalDecisionSystem
{
public:
    StrategicalDecisionSystem() = default;
    ~StrategicalDecisionSystem() = default;
    StrategicalDecisionSystem(const StrategicalDecisionSystem& other) = delete;
    StrategicalDecisionSystem& operator=(const StrategicalDecisionSystem& other) = delete;
    StrategicalDecisionSystem(StrategicalDecisionSystem&& other) = delete;
    StrategicalDecisionSystem& operator=(StrategicalDecisionSystem&& other) = delete;

    /// Records in @p reached the agents in @p agents that reached their target, a stage of their
    /// route or the location they are steered to. Reaching it again is not recorded until the
    /// agent moves on or its navigation is updated. An agent reaching an exit leaves: it is
    /// recorded in @p leaving, to be removed at the beginning of the next iteration.
    template <typename Agents>
    void record_reached(
        Agents&& agents,
        const AgentGenerations& generations,
        const StageManager& stage_manager,
        double time,
        std::vector<TargetReachedRecord>& reached,
        std::vector<RemovalRecord>& leaving) const
    {
        for(auto& agent : agents) {
            if(agent.target_reached || !has_reached_target(agent, generations, stage_manager)) {
                continue;
            }
            agent.target_reached = true;
            if(agent.route_id == Route::ID::invalid) {
                const auto& target = std::get<Location>(agent.current_target);
                reached.push_back({agent.id, target, time, agent.location});
                continue;
            }
            const auto* stage = stage_manager.stage(agent.stage_id);
            reached.push_back({agent.id, stage->id(), time, agent.location});
            if(dynamic_cast<const Exit*>(stage) != nullptr) {
                agent.leaving = true;
                leaving.push_back({agent.id, stage->id(), time});
            }
        }
    }

    /// Moves the agents that reached a stage of their route on to the next one. An agent stays
    /// at the last stage of its route.
    void
    run(const std::unordered_map<Route::ID, std::unique_ptr<Route>>& routes,
        AgentContainer<GenericAgent>& agents,
        StageManager& stage_manager) const
    {
        for(auto& agent : agents) {
            if(!agent.target_reached || agent.leaving || agent.route_id == Route::ID::invalid) {
                continue;
            }
            const auto* next = routes.at(agent.route_id)->next_stage(agent.stage_id);
            if(next == nullptr) {
                continue;
            }
            stage_manager.migrate_agent(agent.stage_id, next->id());
            agent.stage_id = next->id();
            agent.current_target = next->destination();
            agent.target_reached = false;
        }
    }

private:
    static bool has_reached_target(
        const GenericAgent& agent,
        const AgentGenerations& generations,
        const StageManager& stage_manager)
    {
        if(agent.route_id != Route::ID::invalid) {
            return stage_manager.stage(agent.stage_id)->is_reached_by(agent);
        }
        const auto from = generations.previous_location(agent.id);
        return came_close_to_target(
            from.value_or(agent.location),
            agent.location,
            std::get<Location>(agent.current_target));
    }
};
