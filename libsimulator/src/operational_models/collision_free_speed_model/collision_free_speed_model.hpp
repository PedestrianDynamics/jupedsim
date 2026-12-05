// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once

#include "collision_free_speed_model_state.hpp"
#include "kernel.hpp"
#include "operational_model.hpp"
#include "operational_model_state.hpp"
#include "operational_model_type.hpp"

#include <fmt/core.h>

#include <vector>

struct NeighborView;
struct WallView;

class CollisionFreeSpeedModel : public OperationalModel
{
public:
    using State = CollisionFreeSpeedModelState;

private:
    double _cut_off_radius{3};

public:
    CollisionFreeSpeedModel() = default;
    ~CollisionFreeSpeedModel() override = default;
    OperationalModelType type() const override;
    Vector compute_next_state(
        const OperationalModelState& current,
        OperationalModelState& next,
        const AgentStep& step) const override;
    void check_model_constraint(const GenericAgent& agent, const AgentView& view) const override;
    /// The largest fraction in [0, 1] of 'displacement' that approaches a neighbor at
    /// 'relative_position' by at most half of their gap beyond the contact distance 'contact',
    /// measured along the line between the two.
    static double
    clearance_fraction(const Vector& relative_position, double contact, const Vector& displacement);

private:
    double optimal_speed(const State& current_state, double spacing, double time_gap) const;
    /// Whether the agent, stuck along its heading and 'route_direction', yields to the
    /// neighbor that blocks it.
    bool yields(
        const State& current_state,
        const std::vector<NeighborView>& neighborhood,
        const Vector& route_direction) const;
    /// The displacement of an agent that yields: a step back against 'route_direction'.
    Vector yield_step(
        const State& current_state,
        State& next_state,
        const std::vector<NeighborView>& neighborhood,
        const Vector& route_direction,
        double speed_behind,
        const AgentStep& step) const;
    /// 'displacement', shortened so that no neighbor loses more than half of its gap.
    Vector within_clearance(
        const State& current_state,
        const std::vector<NeighborView>& neighborhood,
        const Vector& displacement) const;
    double get_spacing(
        const State& current_state,
        const NeighborView& neighbor,
        const Vector& direction) const;
    Vector neighbor_repulsion(
        const State& current_state,
        const NeighborView& neighbor,
        const Vector& view_direction) const;
    Vector boundary_repulsion(const State& current_state, const WallView& boundary) const;
};
