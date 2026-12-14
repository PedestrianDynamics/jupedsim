// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once

#include "kernel.hpp"
#include "operational_model_state.hpp"
#include "operational_model_type.hpp"
#include "simulation_error.hpp"

#include <fmt/core.h>

#include <string>

class AgentStep;
class AgentView;
struct GenericAgent;

/// Throws unless @p value lies in [value_min, value_max], or (value_min, value_max] with
/// @p exclude_min. NaN is never in range.
template <typename T>
void validate_constraint(
    T value,
    T value_min,
    T value_max,
    const std::string& name,
    bool exclude_min = false)
{
    if(exclude_min) {
        if(!(value > value_min && value <= value_max)) {
            throw InvalidValueError(
                "Model constraint violation: {} {} not in allowed range, "
                "{} needs to be in ({},{}]",
                name,
                value,
                name,
                value_min,
                value_max);
        }

    } else {
        if(!(value >= value_min && value <= value_max)) {
            throw InvalidValueError(
                "Model constraint violation: {} {} not in allowed range, "
                "{} needs to be in [{},{}]",
                name,
                value,
                name,
                value_min,
                value_max);
        }
    }
}

class OperationalModel
{
public:
    OperationalModel() = default;
    virtual ~OperationalModel() = default;

    virtual OperationalModelType type() const = 0;

    /// Computes the agent's model state for the next iteration and returns how far it
    /// wants to move during this step. "next" arrives as an exact copy of "current";
    /// implementations overwrite only the fields they change. The returned movement is
    /// binding: the framework applies it as is.
    virtual Vector compute_next_state(
        const OperationalModelState& current,
        OperationalModelState& next,
        const AgentStep& step) const = 0;

    /// Throws if a value of @p state is not allowed, whatever surrounds the agent. Called before
    /// check_model_constraint() for a new agent, and for every value set on an agent later.
    virtual void check_state(const OperationalModelState& /*state*/) const {}

    /// Throws if @p agent, whose state passed check_state(), cannot be added where it stands.
    virtual void check_model_constraint(const GenericAgent& agent, const AgentView& view) const = 0;

    /// Called once for every agent added to a simulation, after it passed validation. Models
    /// drawing random numbers give the agent its own stream here, the next one of a sequence
    /// seeded with the model's seed.
    virtual void seed_agent_state(OperationalModelState& /*state*/) {}
};
