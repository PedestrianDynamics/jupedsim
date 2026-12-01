// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once

#include "generic_agent.hpp"
#include "geometry/location.hpp"

#include <algorithm>
#include <cstddef>
#include <iterator>
#include <optional>
#include <utility>

/// The agents of a simulation. A step computes the next generation of them from the current
/// one.
class AgentGenerations
{
    AgentContainer<GenericAgent> _current{};
    AgentContainer<GenericAgent> _previous{};

public:
    AgentContainer<GenericAgent>& current() { return _current; }
    const AgentContainer<GenericAgent>& current() const { return _current; }

    /// The current agent with @p id, or nullptr. Requires sorted_by_id().
    GenericAgent* find(GenericAgent::ID id) { return find_in(_current, id); }
    const GenericAgent* find(GenericAgent::ID id) const { return find_in(_current, id); }

    /// Location of the agent @p id in the previous generation; std::nullopt if it got added
    /// afterwards. Requires sorted_by_id().
    std::optional<Location> previous_location(GenericAgent::ID id) const
    {
        const auto* agent = find_in(_previous, id);
        return agent != nullptr ? std::optional{agent->location} : std::nullopt;
    }

    /// Whether the current agents are sorted by id. They are in a simulation: ids only grow,
    /// agents are appended, and removal keeps their order.
    bool sorted_by_id() const
    {
        return std::is_sorted(
            std::begin(_current),
            std::end(_current),
            [](const GenericAgent& a, const GenericAgent& b) { return a.id < b.id; });
    }

    /// Calls @p compute_next with each current agent and the same agent in the next generation,
    /// which starts as a copy of it. Then makes the next generation the current one. If
    /// @p compute_next throws, the current agents stay as they are.
    /// References to current agents do not stay valid.
    template <typename Fn>
    void step(Fn&& compute_next)
    {
        auto& next = _previous;
        // Reuses allocated memory, e.g. the buffers of long names.
        next.assign(std::begin(_current), std::end(_current));
        for(std::size_t index = 0; index < _current.size(); ++index) {
            compute_next(std::as_const(_current)[index], next[index]);
        }
        _current.swap(next);
    }

private:
    template <typename Agents>
    static auto find_in(Agents& agents, GenericAgent::ID id) -> decltype(&agents.front())
    {
        const auto iter = std::lower_bound(
            std::begin(agents),
            std::end(agents),
            id,
            [](const GenericAgent& agent, GenericAgent::ID wanted) { return agent.id < wanted; });
        return iter != std::end(agents) && iter->id == id ? &*iter : nullptr;
    }
};
