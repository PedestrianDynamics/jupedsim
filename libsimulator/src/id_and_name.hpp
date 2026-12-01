// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once

#include <fmt/format.h>

#include <string>

/// @p id, followed by @p name, e.g. "3 (name='wp1')", or "3 (name='')" without one. Messages put
/// the kind in front: "Target 3 (name='wp1') is an exit".
template <typename ID>
std::string id_and_name(const ID& id, const std::string& name)
{
    return fmt::format("{} (name='{}')", id, name);
}

/// id_and_name() of @p named, e.g. a stage or a route.
template <typename Named>
std::string id_and_name(const Named& named)
{
    return id_and_name(named.id(), named.name());
}
