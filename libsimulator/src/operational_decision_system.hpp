// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once

#include "agent_generations.hpp"
#include "agent_view.hpp"
#include "environment_query.hpp"
#include "generic_agent.hpp"
#include "geometry/geometry.hpp"
#include "kernel.hpp"
#include "neighborhood_search.hpp"
#include "operational_model.hpp"
#include "operational_model_state.hpp"
#include "operational_model_type.hpp"

#include <memory>
#include <utility>

class OperationalDecisionSystem
{
    std::unique_ptr<OperationalModel> _model{};

public:
    OperationalDecisionSystem(std::unique_ptr<OperationalModel>&& model) : _model(std::move(model))
    {
    }
    ~OperationalDecisionSystem() = default;
    OperationalDecisionSystem(const OperationalDecisionSystem& other) = delete;
    OperationalDecisionSystem& operator=(const OperationalDecisionSystem& other) = delete;
    OperationalDecisionSystem(OperationalDecisionSystem&& other) = delete;
    OperationalDecisionSystem& operator=(OperationalDecisionSystem&& other) = delete;

    OperationalModelType model_type() const { return _model->type(); }

    void
    run(double dt,
        double /*t_in_sec*/,
        const NeighborhoodSearch<GenericAgent>& neighborhood_search,
        const Geometry& geometry,
        AgentGenerations& agents)
    {
        const EnvironmentQuery env_query{geometry, neighborhood_search};
        // No caller retains pointers/references to agents across an iteration (Python-side agent
        // handles resolve per access), and Simulation::iterate rebuilds the neighborhood grid right
        // after this step.
        agents.step([&](const GenericAgent& current, GenericAgent& next) {
            const AgentStep step{env_query, current, dt};
            const Vector movement = _model->compute_next_state(current.state, next.state, step);
            next.location.move_on_surface(movement);
        });
    }

    void validate_agent(
        const GenericAgent& agent,
        const NeighborhoodSearch<GenericAgent>& neighborhood_search,
        const Geometry& geometry) const
    {
        check_state(agent.state);
        const EnvironmentQuery env_query{geometry, neighborhood_search};
        _model->check_model_constraint(agent, AgentView{env_query, agent});
    }

    void check_state(const OperationalModelState& state) const { _model->check_state(state); }

    void seed_agent_state(OperationalModelState& state) { _model->seed_agent_state(state); }
};
