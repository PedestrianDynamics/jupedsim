// SPDX-License-Identifier: LGPL-3.0-or-later
#include "conversion.hpp"
#include "generic_agent.hpp"
#include "geometry/location.hpp"
#include "operational_model_state.hpp"
#include "route.hpp"
#include "stage.hpp"
#include "type_casters.hpp" // IWYU pragma: keep

#include <pybind11/cast.h>
#include <pybind11/detail/common.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h> // IWYU pragma: keep

#include <cstdint>
#include <optional>
#include <variant>

namespace py = pybind11;

void init_agent(py::module_& m)
{
    // TRANSIENT ONLY: this class wraps a reference to an agent owned by the
    // simulation. Instances are only valid for the duration of a single
    // property access on a Python agent handle or a single custom-model
    // callback. They must never be stored across Simulation.iterate(). This is
    // not the Python-visible Agent; the public Agent is a handle that resolves
    // this wrapper freshly on every attribute access.
    py::class_<GenericAgent>(m, "_Agent")
        .def_property_readonly("id", [](const GenericAgent& agent) { return agent.id.get_id(); })
        .def_property_readonly("name", [](const GenericAgent& agent) { return agent.name; })
        .def_property_readonly(
            "route_id",
            [](const GenericAgent& agent) -> std::optional<uint64_t> {
                if(agent.route_id == Route::ID::invalid) {
                    return std::nullopt;
                }
                return agent.route_id.get_id();
            })
        .def_property_readonly(
            "target_id",
            [](const GenericAgent& agent) -> std::optional<uint64_t> {
                if(agent.stage_id == BaseStage::ID::invalid) {
                    return std::nullopt;
                }
                return agent.stage_id.get_id();
            })
        .def_property_readonly(
            "position", [](const GenericAgent& agent) { return into_tuple(agent.location.xy()); })
        .def_property_readonly(
            "location",
            // The token points into geometry the simulation owns; this agent wrapper in turn
            // keeps the simulation alive.
            [](const py::object& self) {
                return KeptAliveBy<Location>{self.cast<const GenericAgent&>().location, self};
            })
        .def_property_readonly(
            "current_target",
            // Same lifetime tie as for "location".
            [](const py::object& self) -> KeptAliveBy<std::optional<Location>> {
                const auto& agent = self.cast<const GenericAgent&>();
                if(const auto* place = std::get_if<Location>(&agent.current_target)) {
                    return {*place, self};
                }
                return {std::nullopt, self};
            })
        .def_property_readonly("leaving", [](const GenericAgent& agent) { return agent.leaving; })
        .def_property_readonly(
            "route_orientation",
            [](const GenericAgent& agent) { return into_tuple(agent.route_orientation); })
        .def_property_readonly(
            "state",
            [](GenericAgent& agent) -> OperationalModelState& { return agent.state; },
            py::return_value_policy::reference);
}
