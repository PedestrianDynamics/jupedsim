// SPDX-License-Identifier: LGPL-3.0-or-later
#include "geometry/geometry.hpp"

#include "cfg_cgal.hpp"
#include "geometric_functions.hpp"
#include "geometry/area_piece.hpp"
#include "geometry/boundary_index.hpp"
#include "geometry/clearance_field.hpp"
#include "geometry/location.hpp"
#include "geometry/region_split.hpp"
#include "id_and_name.hpp"
#include "into.hpp"
#include "kernel.hpp"
#include "line_segment.hpp"
#include "simulation_error.hpp"

#include <CGAL/Boolean_set_operations_2.h>
#include <CGAL/Cartesian_converter.h>
#include <CGAL/mark_domain_in_triangulation.h>
#include <boost/iterator/function_output_iterator.hpp>
#include <boost/range/iterator_range.hpp>

#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <iterator>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <variant>
#include <vector>

Geometry::Geometry(epick::Mesh mesh) : _mesh(std::move(mesh))
{
    // Compact vertex/face indices so vertices()/triangles()/region_id_per_face() are
    // contiguous.
    _mesh.collect_garbage();
    _region_split = split_into_regions(_mesh);
    build();
}

Geometry::Geometry(
    epick::Mesh&& mesh,
    RegionSplit&& region_split,
    std::unique_ptr<RegionGraph2D> region_graph_2d,
    std::vector<std::string> region_names)
    : _mesh(std::move(mesh))
    , _region_graph_2d(std::move(region_graph_2d))
    , _region_split(std::move(region_split))
    , _region_names(std::move(region_names))
{
    // safety only: hand-crafted mesh/region-split/region_graph_2d combo should not run into this
    assert(!_mesh.has_garbage());
    build();
}

void Geometry::build()
{
    _aabb_tree =
        std::make_unique<epick::AABBTree>(_mesh.faces().begin(), _mesh.faces().end(), _mesh);
    _region = _region_split.region;
    _region_names.resize(region_count());
    _boundary_index = make_portal_boundary_index(_mesh, _region_split);
    _region_graph = create_region_graph(_mesh, _region_split);

    const auto& graph = *_region_graph;
    std::vector<std::vector<LineSegment>> boundaries(boost::num_vertices(graph));
    for(const auto region : boost::make_iterator_range(boost::vertices(graph))) {
        boundaries[region] = graph[region]->segments();
        for(const auto edge : boost::make_iterator_range(boost::out_edges(region, graph))) {
            boundaries[region].push_back(graph[edge]);
        }
    }
    _clearance = ClearanceField(boundaries);
}

epick::PolyWithHoles Geometry::polygon(size_t region_id) const
{
    if(!_region_graph_2d) {
        throw JupedsimInternalError("Geometry is built from mesh and has no 2D polygons");
    }
    if(region_id >= region_count()) {
        throw NotFoundError("Unknown region ID {}", region_id);
    }
    return (*_region_graph_2d)[region_id];
}

Geometry::FaceLocation Geometry::face_below(const epick::Point3D& p) const
{
    // first_intersection along -z returns the hit nearest to the ray source,
    // i.e. the face directly below the query point. The ray starts a hair
    // above p: a query point sitting exactly on the surface may round minimally
    // below its face's plane, and the strictly-downward ray would miss it.
    constexpr double on_surface_tolerance = 1e-9;
    const epick::Ray3D ray(
        epick::Point3D{p.x(), p.y(), p.z() + on_surface_tolerance}, epick::Direction3D(0, 0, -1));
    const auto hit = aabb_tree().first_intersection(ray);
    if(!hit) {
        return {epick::Mesh::null_face(), epick::Point3D{}};
    }
    const auto* projected = std::get_if<epick::Point3D>(&hit->first);
    // Assert against vertical faces.
    assert(projected && "FATAL: vertical face hit by the face_below line");
    return {hit->second, *projected};
}

bool Geometry::is_valid_location(const epick::Point3D& p) const
{
    return face_below(p).face != epick::Mesh::null_face();
}

std::vector<LineSegment>
Geometry::line_segments_in_range(const Location& who, double distance) const
{
    if(!std::isfinite(distance) || distance < 0.0) {
        throw InvalidValueError("Search distance must be finite and at least 0, got {}", distance);
    }
    // No wall of the region within reach, and no seam that could open a view onto others.
    if(clearance(who) > distance) {
        return {};
    }
    return _boundary_index->query(who, distance);
}

bool Geometry::no_geometry_between(const Location& who, Vector direction) const
{
    // The step stays within the clear disc around who: it crosses neither a wall nor a seam.
    if(clearance(who) > direction.norm()) {
        return true;
    }
    return region_reached(who, direction).has_value();
}

bool Geometry::no_geometry_between(const Location& who, const Location& other) const
{
    // The way there crosses neither a wall nor a seam, so it never leaves who's region.
    if(clearance(who) > distance(who.xy(), other.xy())) {
        return who.region() == other.region();
    }
    const auto arrival = region_reached(who, other.xy() - who.xy());
    return arrival == other.region();
}

std::optional<std::size_t> Geometry::region_reached(const Location& who, Vector direction) const
{
    const LineSegment chord{who.xy(), who.xy() + direction};
    const auto& graph = *_region_graph;
    const auto crosses_seam = [&] {
        for(const auto e : boost::make_iterator_range(boost::out_edges(who.region(), graph))) {
            if(intersects(chord, graph[e])) {
                return true;
            }
        }
        return false;
    };
    if(!crosses_seam()) {
        // Direct line stays within this region: the region's own walls settle it.
        return graph[who.region()]->intersects_any(chord) ? std::nullopt :
                                                            std::optional{who.region()};
    }
    // Crosses regions: Doing the expensive "move on surface".
    const auto arrival = who.try_move_on_surface(direction);
    return arrival.has_value() ? std::optional{arrival->region()} : std::nullopt;
}

std::vector<Geometry::FaceLocation> Geometry::faces_at(const epick::Point2D& xy) const
{
    const epick::Line3D vertical(epick::Point3D{xy.x(), xy.y(), 0}, epick::Direction3D(0, 0, 1));
    std::vector<epick::AABBTree::Intersection_and_primitive_id<epick::Line3D>::Type> hits{};
    aabb_tree().all_intersections(vertical, std::back_inserter(hits));

    std::vector<FaceLocation> faces{};
    faces.reserve(hits.size());
    for(const auto& [where, face] : hits) {
        const auto* point = std::get_if<epick::Point3D>(&where);
        // Assert against vertical faces - purely defensive.
        assert(point && "FATAL: vertical face hit by the locate line");
        faces.push_back({face, *point});
    }
    // The tree's traversal order is not specified; make it deterministic.
    std::sort(faces.begin(), faces.end(), [this](const auto& a, const auto& b) {
        return std::pair{region_of(a.face), a.face} < std::pair{region_of(b.face), b.face};
    });
    return faces;
}

Location Geometry::location_at(Point xy, const FaceLocation& where) const
{
    return Location{this, xy, region_of(where.face), where.face, where.point.z()};
}

Geometry::FaceLocation
Geometry::locate_in_region(std::size_t region_id, const epick::Point2D& xy) const
{
    for(const auto& where : faces_at(xy)) {
        if(region_of(where.face) == region_id) {
            return where;
        }
    }
    return {epick::Mesh::null_face(), epick::Point3D{}};
}

Location Geometry::get_location(double x, double y, std::size_t region_id) const
{
    if(region_id >= region_count()) {
        throw NotFoundError("Unknown region ID {}", region_id);
    }
    const auto face_location = locate_in_region(region_id, {x, y});
    if(face_location.face == epick::Mesh::null_face()) {
        throw InvalidValueError(
            "Point {} is not in region {}",
            Point{x, y},
            id_and_name(region_id, region_name(region_id)));
    }
    return location_at(Point{x, y}, face_location);
}

std::optional<Location>
Geometry::get_location_near_z(double x, double y, double z, double tol) const
{
    const auto where = locate_near_z(epick::Point2D{x, y}, z, tol);
    if(where.face == epick::Mesh::null_face()) {
        return std::nullopt;
    }
    return location_at(Point{x, y}, where);
}

Geometry::FaceLocation
Geometry::locate_near_z(const epick::Point2D& xy, double z, double tolerance) const
{
    FaceLocation best{epick::Mesh::null_face(), epick::Point3D{}};
    auto best_deviation = tolerance;
    for(const auto& face_location : faces_at(xy)) {
        const auto deviation = std::abs(face_location.point.z() - z);
        if(deviation < best_deviation) {
            best_deviation = deviation;
            best = face_location;
        }
    }
    return best;
}

std::vector<std::size_t> Geometry::region_id_per_face() const
{
    std::vector<std::size_t> ids{};
    ids.reserve(_mesh.number_of_faces());
    for(const auto f : _mesh.faces()) {
        ids.push_back(_region[f]);
    }
    return ids;
}

std::vector<std::array<double, 3>> Geometry::vertices() const
{
    std::vector<std::array<double, 3>> out{};
    out.reserve(_mesh.number_of_vertices());
    for(const auto v : _mesh.vertices()) {
        const auto& p = _mesh.point(v);
        out.push_back({p.x(), p.y(), p.z()});
    }
    return out;
}

std::vector<std::array<std::size_t, 3>> Geometry::triangles() const
{
    std::vector<std::array<std::size_t, 3>> out{};
    out.reserve(_mesh.number_of_faces());
    for(const auto f : _mesh.faces()) {
        std::array<std::size_t, 3> tri{};
        int i = 0;
        for(const auto v : CGAL::vertices_around_face(_mesh.halfedge(f), _mesh)) {
            tri[i++] = static_cast<std::size_t>(v);
        }
        out.push_back(tri);
    }
    return out;
}

namespace
{
// Exact arithmetic for cutting areas. Boolean set operations construct the points where
// edges cross and run predicates on them again; with inexact constructions the two can
// disagree on (nearly) degenerate input the result is a crash or a wrong cut, not a small error.
// With epeck the one rounding step is the conversion of the finished pieces back to doubles.

/// Rounds @p ring to doubles, dropping vertices that round onto their predecessor.
/// Unlike into<epick::Poly>, which converts vertex by vertex: a cut piece may have vertices
/// closer than a double can tell apart.
epick::Poly to_inexact(const epeck::Poly& ring)
{
    const CGAL::Cartesian_converter<epeck::Kernel, epick::Kernel> convert{};
    epick::Poly inexact{};
    for(auto v = ring.vertices_begin(); v != ring.vertices_end(); ++v) {
        const auto p = convert(*v);
        if(inexact.is_empty() || p != inexact.vertex(inexact.size() - 1)) {
            inexact.push_back(p);
        }
    }
    if(inexact.size() > 1 && inexact.vertex(0) == inexact.vertex(inexact.size() - 1)) {
        inexact.erase(std::prev(inexact.vertices_end()));
    }
    return inexact;
}

} // namespace

std::vector<AreaPiece> Geometry::clip_to_region(const epick::Poly& p, size_t region_id) const
{
    std::vector<AreaPiece> pieces{};
    // Only the outer boundary is needed as agents never stand in a hole.
    CGAL::intersection(
        into<epeck::PolyWithHoles>(polygon(region_id)),
        into<epeck::Poly>(p),
        boost::make_function_output_iterator(
            [&pieces, region_id](const epeck::PolyWithHoles& piece) {
                pieces.push_back(AreaPiece{to_inexact(piece.outer_boundary()), region_id});
            }));
    if(pieces.empty()) {
        throw InvalidValueError(
            "Area does not intersect region {}", id_and_name(region_id, region_name(region_id)));
    }
    return pieces;
}
