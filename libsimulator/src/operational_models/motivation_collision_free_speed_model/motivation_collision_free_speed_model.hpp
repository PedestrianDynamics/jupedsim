// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once

#include "kernel.hpp"
#include "motivation_collision_free_speed_model_state.hpp"
#include "operational_model.hpp"
#include "operational_model_state.hpp"
#include "operational_model_type.hpp"

#include <fmt/core.h>

struct NeighborView;
struct WallView;

class MotivationCollisionFreeSpeedModel : public OperationalModel
{
public:
    using State = MotivationCollisionFreeSpeedModelState;

private:
    double _cut_off_radius{3};

public:
    MotivationCollisionFreeSpeedModel() = default;
    ~MotivationCollisionFreeSpeedModel() override = default;
    OperationalModelType type() const override;
    Vector compute_next_state(
        const OperationalModelState& current,
        OperationalModelState& next,
        const AgentStep& step) const override;
    void check_state(const OperationalModelState& state) const override;
    void check_model_constraint(const GenericAgent& agent, const AgentView& view) const override;

private:
    double optimal_speed(const State& current_state, double spacing, double time_gap) const;
    double get_spacing(
        const State& current_state,
        const NeighborView& neighbor,
        const Vector& direction) const;
    Vector boundary_repulsion(const State& current_state, const WallView& boundary) const;
};
