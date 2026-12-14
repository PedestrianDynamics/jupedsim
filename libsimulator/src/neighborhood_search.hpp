// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once
#include "generic_agent.hpp"
#include "hash_combine.hpp"
#include "kernel.hpp"
#include "simulation_error.hpp"

#include <algorithm>
#include <cmath>
#include <concepts>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <iterator>
#include <limits>
#include <unordered_map>
#include <vector>

template <typename T>
T* as_ptr(T* t)
{
    return t;
}

template <typename T>
const T* as_ptr(const T* t)
{
    return t;
}

template <typename T>
T* as_ptr(T& t)
{
    return &t;
}

template <typename T>
const T* as_ptr(const T& t)
{
    return &t;
}

struct Grid2DIndex {
    std::int32_t idx;
    std::int32_t idy;

    bool operator<(const Grid2DIndex& other) const
    {
        return idx < other.idx || (idx == other.idx && idy < other.idy);
    }

    bool operator==(const Grid2DIndex& other) const { return idx == other.idx && idy == other.idy; }
};

template <>
struct std::hash<Grid2DIndex> {
    std::size_t operator()(const Grid2DIndex& id) const noexcept
    {
        std::hash<std::int32_t> hasher{};
        return jps::hash_combine(hasher(id.idx), hasher(id.idy));
    }
};

template <typename Value>
class NeighborhoodSearch
{
    using Grid = std::unordered_map<Grid2DIndex, std::vector<const Value*>>;
    using IndexType = decltype(Grid2DIndex::idx);
    static constexpr IndexType index_max = std::numeric_limits<IndexType>::max();
    static constexpr IndexType index_min = std::numeric_limits<IndexType>::min();

    double _cell_size;
    Grid _grid{};
    /// Smallest and largest cell index in use, per axis; lowest > highest while _grid is empty.
    Grid2DIndex _lowest{index_max, index_max};
    Grid2DIndex _highest{index_min, index_min};

private:
    Grid2DIndex get_index(const Point& pos) const
    {
        const int32_t idx = static_cast<int32_t>(pos.x() / _cell_size);
        const int32_t idy = static_cast<int32_t>(pos.y() / _cell_size);
        return Grid2DIndex{idx, idy};
    }

public:
    explicit NeighborhoodSearch(double cell_size) : _cell_size(cell_size) {};

    void add_agent(const Value& item)
    {
        const auto index = get_index(item.location.xy());
        _lowest = {std::min(_lowest.idx, index.idx), std::min(_lowest.idy, index.idy)};
        _highest = {std::max(_highest.idx, index.idx), std::max(_highest.idy, index.idy)};
        _grid[index].push_back(&item);
    }

    void remove_agent(const Value& item)
    {
        for(auto& [_, agents] : _grid) {
            const auto iter =
                std::find_if(std::begin(agents), std::end(agents), [item](auto& agent) {
                    return agent.id == item.id;
                });
            if(iter != std::end(agents)) {
                agents.erase(iter);
                return;
            }
        }
        throw JupedsimInternalError("Unknown agent id {}", item.id);
    }

    void update(const AgentContainer<Value>& items)
    {
        _grid.clear();
        _lowest = {index_max, index_max};
        _highest = {index_min, index_min};
        for(const auto& item : items) {
            add_agent(item);
        }
    }

    /// Calls 'fn' for every item within 'radius' of 'pos'. Throws if 'radius' is negative or not
    /// finite.
    template <std::invocable<const Value&> Fn>
    void for_each_in_range(Point pos, double radius, Fn&& fn) const
    {
        if(!std::isfinite(radius) || radius < 0.0) {
            throw InvalidValueError("Search radius must be finite and at least 0, got {}", radius);
        }
        const auto pos_idx = get_index(pos);
        // Clamped to the cells in use. An empty grid results in no cell.
        const double offset = std::ceil(radius / _cell_size);
        const auto first = [offset](IndexType center, IndexType lowest) {
            return static_cast<IndexType>(std::max(center - offset, static_cast<double>(lowest)));
        };
        const auto last = [offset](IndexType center, IndexType highest) {
            return static_cast<IndexType>(std::min(center + offset, static_cast<double>(highest)));
        };
        const IndexType x_min = first(pos_idx.idx, _lowest.idx);
        const IndexType x_max = last(pos_idx.idx, _highest.idx);
        const IndexType y_min = first(pos_idx.idy, _lowest.idy);
        const IndexType y_max = last(pos_idx.idy, _highest.idy);

        const auto radius_squared = radius * radius;

        for(int32_t x = x_min; x <= x_max; ++x) {
            for(int32_t y = y_min; y <= y_max; ++y) {
                auto it = _grid.find({x, y});
                if(it != _grid.cend()) {
                    for(const auto& item : it->second) {
                        if(distance_squared(item->location.xy(), pos) <= radius_squared) {
                            fn(*item);
                        }
                    }
                }
            }
        }
    }
};
