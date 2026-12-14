// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once

#include "collision_free_speed_model_tordeux2016_state.hpp"
#include "kernel.hpp"
#include "operational_model.hpp"
#include "operational_model_state.hpp"
#include "operational_model_type.hpp"

#include <fmt/core.h>

struct NeighborView;
struct WallView;

class CollisionFreeSpeedModelTordeux2016 : public OperationalModel
{
public:
    using State = CollisionFreeSpeedModelTordeux2016State;

private:
    double _cut_off_radius{3};
    double _strength_neighbor_repulsion{8.0};
    double _range_neighbor_repulsion{0.1};
    double _strength_geometry_repulsion{5.0};
    double _range_geometry_repulsion{0.02};

public:
    CollisionFreeSpeedModelTordeux2016(
        double strength_neighbor_repulsion,
        double range_neighbor_repulsion,
        double strength_geometry_repulsion,
        double range_geometry_repulsion);
    ~CollisionFreeSpeedModelTordeux2016() override = default;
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
    Vector neighbor_repulsion(const State& current_state, const NeighborView& neighbor) const;
    Vector boundary_repulsion(const State& current_state, const WallView& boundary) const;
};
