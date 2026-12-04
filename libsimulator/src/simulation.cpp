// SPDX-License-Identifier: LGPL-3.0-or-later
#include "simulation.hpp"

#include "destination.hpp"
#include "floorfield_routing_engine.hpp"
#include "generic_agent.hpp"
#include "geometry/area_piece.hpp"
#include "geometry/location.hpp"
#include "id_and_name.hpp"
#include "iterator_pair.hpp"
#include "kernel.hpp"
#include "operational_model.hpp"
#include "operational_model_state.hpp"
#include "operational_model_type.hpp"
#include "polygon.hpp"
#include "records.hpp"
#include "route.hpp"
#include "routing_engine.hpp"
#include "simulation_clock.hpp"
#include "simulation_error.hpp"
#include "stage.hpp"
#include "stage_description.hpp"
#include "stage_manager.hpp"
#include "timing.hpp"
#include "tracing.hpp"
#include "visitor.hpp"

#include <fmt/format.h>
#include <fmt/ranges.h>

#include <algorithm>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <tuple>
#include <utility>
#include <variant>
#include <vector>

namespace
{
std::vector<AreaPiece> pieces_of(const Geometry& geometry, const std::vector<StageArea>& areas)
{
    if(areas.empty()) {
        throw InvalidValueError("A target needs at least one area.");
    }
    std::vector<AreaPiece> pieces{};
    for(const auto& area : areas) {
        const auto clipped = geometry.clip_to_region(area.polygon, area.region_id);
        pieces.insert(pieces.end(), clipped.begin(), clipped.end());
    }
    return pieces;
}

/// The agent with @p id in @p agents, or their end. Agents are sorted by id: ids only grow,
/// agents are appended, and removal keeps their order.
template <typename Agents>
auto find_agent(Agents& agents, GenericAgent::ID id)
{
    const auto iter = std::lower_bound(
        std::begin(agents),
        std::end(agents),
        id,
        [](const GenericAgent& agent, GenericAgent::ID wanted) { return agent.id < wanted; });
    return iter != std::end(agents) && iter->id == id ? iter : std::end(agents);
}

/// Whether @p agents are sorted by id, as find_agent() requires.
template <typename Agents>
bool sorted_by_id(const Agents& agents)
{
    return std::is_sorted(
        std::begin(agents), std::end(agents), [](const GenericAgent& a, const GenericAgent& b) {
            return a.id < b.id;
        });
}
} // namespace

void Simulation::check_open(const char* operation) const
{
    if(_closed) {
        throw SimulationError("{} is not allowed in state Closed", operation);
    }
}

void Simulation::check_not_running(const char* operation) const
{
    if(_running != nullptr) {
        throw SimulationError("{} is not allowed while {} is running", operation, _running);
    }
}

void Simulation::check_can_enter(const char* operation) const
{
    check_open(operation);
    check_not_running(operation);
}

Simulation::ReentrancyGuard Simulation::enter(const char* operation)
{
    check_can_enter(operation);
    return ReentrancyGuard{_running, operation};
}

void Simulation::check_region(std::size_t region_id) const
{
    if(region_id >= _geometry->region_count()) {
        throw NotFoundError("Unknown region ID {}", region_id);
    }
}

Simulation::Simulation(
    std::unique_ptr<OperationalModel>&& operational_model,
    std::shared_ptr<const Geometry> geometry,
    double dt,
    FloorfieldOptions floorfield_options)
    : _clock(dt)
    , _operational_decision_system(std::move(operational_model))
    , _geometry(std::move(geometry))
    , _routing_engine(std::make_unique<RoutingEngine>(*_geometry, floorfield_options))
{
}

const SimulationClock& Simulation::clock() const
{
    check_open("clock");
    return _clock;
}

void Simulation::set_tracing(bool status)
{
    check_open("set_tracing");
    if(status) {
        Profiler::instance().enable();
    } else {
        Profiler::instance().disable();
    }
};

void Simulation::iterate()
{
    const auto guard = enter("iterate");
    JPS_SCOPED_TIMER_AND_TRACE(_timer, "Total Iteration", General);

    _reached_targets.clear();
    {
        JPS_SCOPED_TIMER_AND_TRACE(_timer, "Agent Removal System", Detailed);
        _removals.clear();
        std::swap(_removals, _marked_for_removal);
        if(!_removals.empty()) {
            // Nothing may throw between taking the removals above and removing the agents, or
            // the agents stay while their records are gone.
            _agent_removal_system.run(_agents, _stage_manager, _agent_ids_by_name);
            assert(sorted_by_id(_agents));
        }
    }

    {
        JPS_SCOPED_TIMER_AND_TRACE(_timer, "Neighborhood Search", Detailed);
        _neighborhood_search.update(_agents);
    }

    {
        JPS_SCOPED_TIMER_AND_TRACE(_timer, "Strategical Decision System", General);
        _stategical_decision_system.run(_routes, _agents, _stage_manager);
    }

    {
        JPS_SCOPED_TIMER_AND_TRACE(_timer, "Tactical Decision System", General);
        _tactical_decision_system.run(*_routing_engine, _agents);
    }

    {
        JPS_SCOPED_TIMER_AND_TRACE(_timer, "Operational Decision System", General);
        _operational_decision_system.run(
            _clock.dt(), _clock.elapsed_time(), _neighborhood_search, *_geometry, _agents);
        // Agents moved during the operational step; rebuild the grid so cell membership
        // reflects the new positions for queries before the next iteration (agents_in_range,
        // add_agent validation).
        _neighborhood_search.update(_agents);
        assert(sorted_by_id(_agents));
    }
    _clock.advance();

    {
        JPS_SCOPED_TIMER_AND_TRACE(_timer, "Strategical Decision System", General);
        _stategical_decision_system.record_reached(
            _agents, _stage_manager, _clock.elapsed_time(), _reached_targets, _marked_for_removal);
    }
}

void Simulation::close()
{
    // Closing twice is fine, closing from within an operation is not.
    check_not_running("close");
    const ReentrancyGuard guard{_running, "close"};
    _closed = true;
    _routing_engine.reset();
}

BaseStage::ID Simulation::add_stage(const StageDescription& stage_description, std::string name)
{
    const auto guard = enter("add_target");
    JPS_SCOPED_TIMER_AND_TRACE(_timer, "Add Target", Detailed);
    if(!name.empty()) {
        for(const auto& [_, stage] : _stage_manager.stages()) {
            if(stage->name() == name) {
                throw InvalidValueError("The target name '{}' is already used.", name);
            }
        }
    }
    auto stage = std::visit(
        Overloaded{
            [this, &name](const WaypointDescription& d) -> std::unique_ptr<BaseStage> {
                const auto pieces = pieces_of(*_geometry, d.areas);
                return std::make_unique<Waypoint>(
                    _routing_engine->register_destination(pieces), std::move(name));
            },
            [this, &name](const ExitDescription& d) -> std::unique_ptr<BaseStage> {
                const auto pieces = pieces_of(*_geometry, d.areas);
                return std::make_unique<Exit>(
                    _routing_engine->register_destination(pieces), std::move(name));
            }},
        stage_description);
    return _stage_manager.add_stage(std::move(stage));
}

Route::ID
Simulation::add_route(const std::vector<RouteTransitionDescription>& transitions, std::string name)
{
    const auto guard = enter("add_route");
    JPS_SCOPED_TIMER_AND_TRACE(_timer, "Add Route", Detailed);
    if(!name.empty()) {
        for(const auto& [_, route] : _routes) {
            if(route->name() == name) {
                throw InvalidValueError("The route name '{}' is already used.", name);
            }
        }
    }
    auto route = std::make_unique<Route>(transitions, std::move(name), _stage_manager);
    const auto id = route->id();
    _routes.emplace(id, std::move(route));
    return id;
}

GenericAgent::ID Simulation::add_agent(
    const Location& location,
    Route::ID route_id,
    std::optional<BaseStage::ID> first_stage,
    OperationalModelState model,
    std::string name)
{
    const auto guard = enter("add_agent");
    JPS_SCOPED_TIMER_AND_TRACE(_timer, "Add Agent", Detailed);
    check_routable(location, "location");
    check_agent_name(name);
    auto& route = this->route(route_id);
    auto* stage = first_stage ? stage_in(route, *first_stage) : nullptr;
    GenericAgent agent{
        GenericAgent::ID::invalid,
        Route::ID::invalid,
        BaseStage::ID::invalid,
        location,
        std::move(model),
        std::move(name)};
    validate_new_agent(agent);
    seed(agent);
    // Only now, so that a rejected agent takes no turn in the route's first transition: nothing
    // from here on can reject it.
    follow(agent, route_id, stage != nullptr ? *stage : *route.first_stage());
    return emplace_agent(std::move(agent));
}

GenericAgent::ID Simulation::add_agent(
    const Location& location,
    const Location& steer_to,
    OperationalModelState model,
    std::string name)
{
    const auto guard = enter("add_agent");
    JPS_SCOPED_TIMER_AND_TRACE(_timer, "Add Agent", Detailed);
    check_routable(location, "location");
    check_routable(steer_to, "steer_to");
    check_agent_name(name);
    GenericAgent agent{
        GenericAgent::ID::invalid,
        Route::ID::invalid,
        BaseStage::ID::invalid,
        location,
        std::move(model),
        std::move(name)};
    agent.current_target = steer_to;
    validate_new_agent(agent);
    seed(agent);
    return emplace_agent(std::move(agent));
}

void Simulation::validate_new_agent(const GenericAgent& agent) const
{
    if(const auto agent_model_type = model_type_of(agent.state);
       agent_model_type != _operational_decision_system.model_type()) {
        throw InvalidTypeError(
            "Agent model data of type '{}' does not match the simulation's operational model "
            "'{}'",
            to_string(agent_model_type),
            to_string(_operational_decision_system.model_type()));
    }
    _operational_decision_system.validate_agent(agent, _neighborhood_search, *_geometry);
}

void Simulation::check_agent_name(const std::string& name) const
{
    if(!name.empty() && agent_named(name)) {
        throw InvalidValueError("The agent name '{}' is already used.", name);
    }
}

std::optional<GenericAgent::ID> Simulation::agent_named(const std::string& name) const
{
    check_open("agent_named");
    const auto iter = _agent_ids_by_name.find(name);
    return iter == std::end(_agent_ids_by_name) ? std::nullopt : std::optional{iter->second};
}

void Simulation::seed(GenericAgent& agent)
{
    _operational_decision_system.seed_agent_state(agent.state);
}

GenericAgent::ID Simulation::emplace_agent(GenericAgent&& agent)
{
    if(!agent.name.empty()) {
        _agent_ids_by_name.emplace(agent.name, agent.id);
    }
    _agents.emplace_back(std::move(agent));
    assert(sorted_by_id(_agents));
    _neighborhood_search.add_agent(_agents.back());
    const IteratorPair added(std::prev(std::end(_agents)), std::end(_agents));
    _stategical_decision_system.record_reached(
        added, _stage_manager, _clock.elapsed_time(), _reached_targets, _marked_for_removal);
    _tactical_decision_system.run(*_routing_engine, added);
    return _agents.back().id;
}

Location Simulation::get_location(double x, double y, std::size_t region_id) const
{
    check_open("get_location");
    return _geometry->get_location(x, y, region_id);
}

void Simulation::reroute(
    GenericAgent::ID agent_id,
    Route::ID route_id,
    std::optional<BaseStage::ID> first_stage)
{
    const auto guard = enter("reroute");
    auto& agent = reroutable(agent_id);
    auto& route = this->route(route_id);
    follow(agent, route_id, first_stage ? *stage_in(route, *first_stage) : *route.first_stage());
}

void Simulation::reroute(GenericAgent::ID agent_id, BaseStage::ID first_stage)
{
    const auto guard = enter("reroute");
    auto& agent = reroutable(agent_id);
    if(agent.route_id == Route::ID::invalid) {
        throw InvalidValueError("The agent has no route; pass route=.");
    }
    follow(agent, agent.route_id, *stage_in(route(agent.route_id), first_stage));
}

void Simulation::reroute(GenericAgent::ID agent_id, const Location& steer_to)
{
    const auto guard = enter("reroute");
    check_routable(steer_to, "steer_to");
    auto& agent = reroutable(agent_id);
    if(agent.stage_id != BaseStage::ID::invalid) {
        _stage_manager.handle_remove_agent(agent.stage_id);
    }
    agent.route_id = Route::ID::invalid;
    agent.stage_id = BaseStage::ID::invalid;
    agent.current_target = steer_to;
    agent.target_reached = false;
}

GenericAgent& Simulation::reroutable(GenericAgent::ID agent_id)
{
    auto& agent = this->agent(agent_id);
    if(agent.leaving) {
        throw SimulationError(
            "Agent {} leaves the simulation at the beginning of the next iteration; it cannot be "
            "rerouted.",
            id_and_name(agent_id, agent.name));
    }
    return agent;
}

void Simulation::follow(GenericAgent& agent, Route::ID route_id, BaseStage& stage)
{
    if(agent.stage_id != BaseStage::ID::invalid) {
        _stage_manager.migrate_agent(agent.stage_id, stage.id());
    } else {
        _stage_manager.handle_new_agent(stage.id());
    }
    agent.route_id = route_id;
    agent.stage_id = stage.id();
    agent.current_target = stage.destination();
    agent.target_reached = false;
}

void Simulation::check_on_own_geometry(const Location& location, const char* what) const
{
    if(!location.belongs_to(*_geometry)) {
        throw InvalidValueError("{} {} belongs to another geometry.", what, location);
    }
}

void Simulation::check_routable(const Location& location, const char* what) const
{
    check_on_own_geometry(location, what);
    if(!_routing_engine->can_route_from(location)) {
        throw InvalidValueError(
            "{} {} cannot be routed: the floor field has no walkable cell within two cells of "
            "it.",
            what,
            location);
    }
}

Route& Simulation::route(Route::ID route_id)
{
    const auto iter = _routes.find(route_id);
    if(iter == std::end(_routes)) {
        throw NotFoundError("Unknown route id {}.", route_id);
    }
    return *iter->second;
}

const Route& Simulation::route(Route::ID route_id) const
{
    check_open("route");
    const auto iter = _routes.find(route_id);
    if(iter == std::end(_routes)) {
        throw NotFoundError("Unknown route id {}.", route_id);
    }
    return *iter->second;
}

std::vector<Route::ID> Simulation::route_ids() const
{
    check_open("route_ids");
    std::vector<Route::ID> ids{};
    ids.reserve(_routes.size());
    for(const auto& [id, _] : _routes) {
        ids.push_back(id);
    }
    std::sort(ids.begin(), ids.end());
    return ids;
}

BaseStage* Simulation::stage_in(const Route& route, BaseStage::ID stage_id) const
{
    auto* stage = _stage_manager.stage(stage_id);
    if(!route.contains(stage_id)) {
        throw InvalidValueError(
            "Target {} is not part of route {}.", id_and_name(*stage), id_and_name(route));
    }
    return stage;
}

void Simulation::mark_agent_for_removal(GenericAgent::ID id)
{
    const auto guard = enter("mark_agent_for_removal");
    JPS_TRACE_FUNC;
    const auto agent = find_agent(_agents, id);
    if(agent == std::end(_agents)) {
        throw NotFoundError("Unknown agent id {}", id);
    }
    if(!agent->leaving) {
        agent->leaving = true;
        _marked_for_removal.push_back({id, std::nullopt, _clock.elapsed_time()});
    }
}

const std::vector<TargetReachedRecord>& Simulation::reached_targets() const
{
    check_open("reached_targets");
    return _reached_targets;
}

bool Simulation::has_agent(GenericAgent::ID id) const
{
    check_open("has_agent");
    return find_agent(_agents, id) != _agents.end();
}

const GenericAgent& Simulation::agent(GenericAgent::ID id) const
{
    check_open("agent");
    JPS_TRACE_FUNC;
    const auto iter = find_agent(_agents, id);
    if(iter == _agents.end()) {
        throw NotFoundError("Trying to access unknown Agent {}", id);
    }
    return *iter;
}

GenericAgent& Simulation::agent(GenericAgent::ID id)
{
    check_open("agent");
    JPS_TRACE_FUNC;
    const auto iter = find_agent(_agents, id);
    if(iter == _agents.end()) {
        throw NotFoundError("Trying to access unknown Agent {}", id);
    }
    return *iter;
}

const std::vector<RemovalRecord>& Simulation::removed_agents() const
{
    check_open("removed_agents");
    return _removals;
}

double Simulation::elapsed_time() const
{
    check_open("elapsed_time");
    return _clock.elapsed_time();
}

double Simulation::dt() const
{
    check_open("dt");
    return _clock.dt();
}

uint64_t Simulation::iteration() const
{
    check_open("iteration");
    return _clock.iteration();
}

size_t Simulation::agent_count() const
{
    check_open("agent_count");
    return _agents.size();
}

AgentContainer<GenericAgent>& Simulation::agents()
{
    check_open("agents");
    return _agents;
};

std::vector<GenericAgent::ID> Simulation::agents_in_range(const Location& from, double distance)
{
    check_open("agents_in_range");
    JPS_SCOPED_TIMER_AND_TRACE(_timer, "Agents in Range", Debug);
    check_on_own_geometry(from, "location");
    std::vector<GenericAgent::ID> neighbor_ids{};
    _neighborhood_search.for_each_in_range(
        from.xy(), distance, [this, &from, &neighbor_ids](const GenericAgent& agent) {
            if(_geometry->no_geometry_between(from, agent.location)) {
                neighbor_ids.push_back(agent.id);
            }
        });
    return neighbor_ids;
}

std::vector<GenericAgent::ID>
Simulation::agents_in_polygon(const Polygon& polygon, std::size_t region_id)
{
    check_open("agents_in_polygon");
    JPS_SCOPED_TIMER_AND_TRACE(_timer, "Agents in Polygon", Debug);
    std::vector<GenericAgent::ID> result{};
    for(const auto& piece : _geometry->clip_to_region(polygon, region_id)) {
        const Polygon clipped{piece.polygon};
        const auto [center, radius] = clipped.containing_circle();
        _neighborhood_search.for_each_in_range(
            center, radius, [region_id, &clipped, &result](const GenericAgent& agent) {
                if(agent.location.region() == region_id && clipped.is_inside(agent.location.xy())) {
                    result.push_back(agent.id);
                }
            });
    }
    return result;
}

OperationalModelType Simulation::model_type() const
{
    check_open("model_type");
    return _operational_decision_system.model_type();
}

const BaseStage* Simulation::stage(BaseStage::ID stage_id) const
{
    check_open("target");
    return _stage_manager.stage(stage_id);
}
std::vector<BaseStage::ID> Simulation::stage_ids() const
{
    check_open("targets");
    std::vector<BaseStage::ID> ids{};
    ids.reserve(_stage_manager.stages().size());
    for(const auto& [id, stage] : _stage_manager.stages()) {
        ids.push_back(id);
    }
    std::sort(ids.begin(), ids.end());
    return ids;
}

std::map<std::size_t, TravelTimeGrid> Simulation::travel_times(BaseStage::ID stage_id)
{
    const auto guard = enter("travel_times");
    const auto& destination = _stage_manager.stage(stage_id)->destination();
    std::map<std::size_t, TravelTimeGrid> grids{};
    for(std::size_t region_id = 0; region_id < _geometry->region_count(); ++region_id) {
        grids.emplace(region_id, destination.travel_times(region_id));
    }
    return grids;
}

double Simulation::travel_time(BaseStage::ID stage_id, const Location& from)
{
    const auto guard = enter("travel_time");
    check_routable(from, "location");
    return _stage_manager.stage(stage_id)->destination().travel_time(from);
}

std::map<std::size_t, SpeedGrid> Simulation::default_speed_fields() const
{
    check_open("default_speed_fields");
    std::map<std::size_t, SpeedGrid> grids{};
    for(std::size_t region_id = 0; region_id < _geometry->region_count(); ++region_id) {
        grids.emplace(region_id, _routing_engine->default_speed(region_id));
    }
    return grids;
}

GridInfo Simulation::grid_info(std::size_t region_id) const
{
    check_open("grid_info");
    check_region(region_id);
    return _routing_engine->grid_info(region_id);
}

void Simulation::set_default_speed_field(std::size_t region_id, const std::vector<double>& values)
{
    const auto guard = enter("set_default_speed_field");
    check_region(region_id);
    _routing_engine->set_default_speed(region_id, values);
}

std::map<std::size_t, std::optional<SpeedGrid>>
Simulation::custom_speed_fields(BaseStage::ID stage_id) const
{
    check_open("custom_speed_fields");
    const auto& destination = _stage_manager.stage(stage_id)->destination();
    std::map<std::size_t, std::optional<SpeedGrid>> grids{};
    for(std::size_t region_id = 0; region_id < _geometry->region_count(); ++region_id) {
        // With an override in place, the destination's speed field is that override.
        grids.emplace(
            region_id,
            destination.has_speed_override(region_id) ?
                std::optional{destination.speed(region_id)} :
                std::nullopt);
    }
    return grids;
}

void Simulation::set_custom_speed_field(
    BaseStage::ID stage_id,
    std::size_t region_id,
    const std::vector<double>& values)
{
    const auto guard = enter("set_custom_speed_field");
    check_region(region_id);
    _stage_manager.stage(stage_id)->destination().set_speed_override(region_id, values);
}

bool Simulation::has_custom_speed_field(BaseStage::ID stage_id, std::size_t region_id) const
{
    check_open("has_custom_speed_field");
    check_region(region_id);
    return _stage_manager.stage(stage_id)->destination().has_speed_override(region_id);
}

void Simulation::clear_custom_speed_field(BaseStage::ID stage_id, std::size_t region_id)
{
    const auto guard = enter("clear_custom_speed_field");
    check_region(region_id);
    _stage_manager.stage(stage_id)->destination().clear_speed_override(region_id);
}

const std::shared_ptr<const Geometry>& Simulation::geo() const
{
    check_open("geo");
    return _geometry;
}

void Simulation::push_timer(const std::string_view name, size_t probe_log_level)
{
    _timer.push_timer_probe(name, probe_log_level);
}

void Simulation::pop_timer(const std::string_view name)
{
    _timer.pop_timer_probe(name);
}

TimerEntry::DurationType Simulation::get_timer_duration(const std::string_view name) const
{
    return _timer.get_duration(name);
}

std::map<std::string, TimerEntry::DurationType> Simulation::get_timer_durations() const
{
    return _timer.get_durations();
}
