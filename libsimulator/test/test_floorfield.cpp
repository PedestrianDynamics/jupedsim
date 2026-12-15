// SPDX-License-Identifier: LGPL-3.0-or-later
//
// Multi-region floor fields (libfloorfield) over geometries built by GeometryBuilder, driven
// through the cxx bridge the way a routing engine would: translate the region graph, build the
// field, register destinations, follow directions and query travel times.
#include "cfg_cgal.hpp"
#include "floorfield_cxx/lib.h"
#include "geometry/geometry.hpp"
#include "geometry/geometry_builder.hpp"
#include "geometry/location.hpp"
#include "geometry_fixtures.hpp"
#include "kernel.hpp"
#include "rust/cxx.h"
#include "surface_mesh_shortest_path_routing_engine.hpp"

#include <CGAL/squared_distance_3.h>
#include <boost/range/iterator_range.hpp>
#include <gtest/gtest.h>

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <utility>
#include <vector>

namespace ff = jupedsim::floorfield;

namespace
{
ff::Ring to_ring(const epick::Poly& poly)
{
    ff::Ring ring{};
    for(const auto& p : poly.container()) {
        ring.points.push_back({CGAL::to_double(p.x()), CGAL::to_double(p.y())});
    }
    return ring;
}

/// The region graph of @p geo in the bridge's layout, which mirrors RegionGraph2D: regions with
/// their rings, and every directed edge as a seam through ring edge (ring, index) of its source.
/// The floor field checks it; this only copies.
ff::RegionGraph to_floorfield(const Geometry::RegionGraph2D& g)
{
    ff::RegionGraph out{};
    for(const auto r : boost::make_iterator_range(boost::vertices(g))) {
        const epick::PolyWithHoles& poly = g[r];
        ff::Region region{};
        region.outer = to_ring(poly.outer_boundary());
        for(const auto& hole : poly.holes()) {
            region.holes.push_back(to_ring(hole));
        }
        out.regions.push_back(std::move(region));
    }
    for(const auto e : boost::make_iterator_range(boost::edges(g))) {
        out.seams.push_back(
            {boost::source(e, g),
             boost::target(e, g),
             static_cast<std::uint32_t>(g[e].ring),
             static_cast<std::uint32_t>(g[e].index)});
    }
    return out;
}

/// A floor field over the region graph of @p geo, which must be built by GeometryBuilder.
rust::Box<ff::MultiRegionFloorfield> field_over(const Geometry& geo, double cell_size)
{
    return ff::new_multi_region_floorfield(to_floorfield(*geo.region_graph_2d()), cell_size, 0.5);
}

/// Travel time at @p xy in @p region.
double time_at(ff::MultiRegionFloorfield& field, std::size_t region, std::size_t dest, Point xy)
{
    const auto grid = field.region_grid(region);
    const auto col =
        static_cast<std::size_t>(std::floor((xy.x() - grid.origin_x) / grid.cell_size));
    const auto row =
        static_cast<std::size_t>(std::floor((xy.y() - grid.origin_y) / grid.cell_size));
    return field.region_travel_times(region, dest)[row * grid.width + col];
}
/// Follow the field's directions from @p from the way an agent does, in steps of @p step_length:
/// every step moves a Location over the surface mesh, which tracks the region across seams and
/// keeps stacked floors apart. Stops on arrival (a zero direction, or the destination's cell with
/// travel time 0), when a step would leave the walkable surface, or after a step budget.
std::vector<Location>
trace(ff::MultiRegionFloorfield& field, Location from, std::size_t dest, double step_length = 0.1)
{
    std::vector<Location> path{from};
    for(int i = 0; i < 2000; ++i) {
        if(time_at(field, from.region(), dest, from.xy()) == 0.0) {
            break;
        }
        const auto dir =
            field.region_direction(from.region(), {from.xy().x(), from.xy().y()}, dest);
        if(dir.x == 0.0 && dir.y == 0.0) {
            break;
        }
        const auto moved = from.try_move_on_surface(Vector{dir.x, dir.y} * step_length);
        if(!moved) {
            break;
        }
        from = *moved;
        path.push_back(from);
    }
    return path;
}

double length_3d(const std::vector<Location>& path)
{
    double length = 0.0;
    for(std::size_t i = 1; i < path.size(); ++i) {
        length += std::sqrt(
            CGAL::to_double(
                CGAL::squared_distance(path[i - 1].position_3d(), path[i].position_3d())));
    }
    return length;
}

} // namespace

TEST(Floorfield, ClimbsTheStairsToTheUpperFloor)
{
    const auto floors = test_geometries::floors_joined_by_stairs();
    const auto& geo = floors.geometry;
    auto field = field_over(*geo, 0.1);
    const auto dest = field->add_point_destination(floors.room_2, {14, 2.5});
    const auto path = trace(*field, geo->get_location(1, 2.5, floors.room_1), dest);

    ASSERT_GE(path.size(), 3u);
    EXPECT_DOUBLE_EQ(path.front().z(), 0.0);
    EXPECT_NEAR(path.back().xy().x(), 14.0, 0.1) << "ends at the target";
    EXPECT_EQ(path.back().region(), floors.room_2);
    EXPECT_NEAR(path.back().z(), 3.0, 1e-9);
    // Height never decreases on the way up.
    for(std::size_t i = 1; i < path.size(); ++i) {
        EXPECT_GE(path[i].z(), path[i - 1].z() - 1e-9) << "step " << i;
    }
    // 4 m ground + sqrt(34) m stairs + 4 m upper floor.
    EXPECT_NEAR(length_3d(path), 8.0 + std::sqrt(34.0), 0.3);
}

/// Down again: the way leaves the upper floor and the stairs through the low-x side of their
/// grids, where the halo past each seam needs room of its own.
TEST(Floorfield, DescendsTheStairsToTheGround)
{
    const auto floors = test_geometries::floors_joined_by_stairs();
    const auto& geo = floors.geometry;
    auto field = field_over(*geo, 0.1);
    const auto dest = field->add_point_destination(floors.room_1, {1, 2.5});
    const auto path = trace(*field, geo->get_location(14, 2.5, floors.room_2), dest);

    EXPECT_NEAR(path.back().xy().x(), 1.0, 0.1) << "ends at the target";
    EXPECT_EQ(path.back().region(), floors.room_1);
    EXPECT_NEAR(path.back().z(), 0.0, 1e-9);
    for(std::size_t i = 1; i < path.size(); ++i) {
        EXPECT_LE(path[i].z(), path[i - 1].z() + 1e-9) << "step " << i;
    }
    EXPECT_NEAR(length_3d(path), 8.0 + std::sqrt(34.0), 0.3);
}

TEST(Floorfield, DirectionIsAUnitVectorTowardsTheTarget)
{
    const auto floors = test_geometries::floors_joined_by_stairs();
    auto field = field_over(*floors.geometry, 0.1);
    const auto dest = field->add_point_destination(floors.room_2, {14, 2.5});

    const auto dir = field->region_direction(floors.room_1, {1, 2.5}, dest);
    EXPECT_NEAR(std::hypot(dir.x, dir.y), 1.0, 1e-12);
    EXPECT_GT(dir.x, 0.99);
}

/// A doorway narrower than a cell holds no cell centre: the grid cannot pass it, so the room
/// behind it is unreachable and building the field throws.
TEST(Floorfield, RoomBehindADoorwayNarrowerThanACellThrows)
{
    GeometryBuilder surface{};
    const auto a =
        surface.add_region({{{0, 0}, {10, 0}, {10, 5}, {10, 5.04}, {10, 10}, {0, 10}}, {}}, 0.0);
    const auto b =
        surface.add_region({{{11, 0}, {21, 0}, {21, 10}, {11, 10}, {11, 5.04}, {11, 5}}, {}}, 0.0);
    surface.connect_regions(a, {{10, 5}, {10, 5.04}}, b, {{11, 5}, {11, 5.04}});
    const auto geo = surface.build();
    EXPECT_THROW(field_over(*geo, 0.1), rust::Error);
}

TEST(Floorfield, RoutableLocations)
{
    const auto floors = test_geometries::floors_joined_by_stairs();
    auto field = field_over(*floors.geometry, 0.1);
    EXPECT_TRUE(field->region_can_route_from(floors.room_1, {2.5, 2.5}));
    EXPECT_TRUE(field->region_can_route_from(floors.room_2, {12.5, 2.5}));
    EXPECT_FALSE(field->region_can_route_from(floors.room_1, {12.5, 2.5}))
        << "on the upper floor, not the ground";
    EXPECT_FALSE(field->region_can_route_from(floors.room_1, {20, 2.5})) << "off the surface";
}

/// An exit over both rooms and the doorway between them is one destination: inside any
/// piece the travel time is zero, and each room heads for its own side.
TEST(Floorfield, ExitSpanningSeveralRegions)
{
    const auto rooms = test_geometries::two_rooms();
    const auto& geo = rooms.geometry;
    const std::vector<epick::Point2D> corners{{9.5, 4}, {11.5, 4}, {11.5, 6}, {9.5, 6}};
    const epick::Poly exit(corners.begin(), corners.end());

    std::vector<ff::AreaPiece> ff_pieces{};
    for(const std::size_t region : {0, 1, 2}) {
        for(const auto& piece : geo->clip_to_region(exit, region)) {
            ff_pieces.push_back({piece.region_id, to_ring(piece.polygon)});
        }
    }
    ASSERT_EQ(ff_pieces.size(), 3u);

    auto field = field_over(*geo, 0.1);
    const auto dest = field->add_area_destination({ff_pieces.data(), ff_pieces.size()});

    EXPECT_EQ(time_at(*field, rooms.room_1, dest, {9.8, 5}), 0.0) << "piece in room 1";
    EXPECT_EQ(time_at(*field, rooms.connector, dest, {10.5, 5}), 0.0) << "piece in the doorway";
    EXPECT_EQ(time_at(*field, rooms.room_2, dest, {11.2, 5}), 0.0) << "piece in room 2";

    // Inside the exit, in each of its three pieces: there, the zero vector.
    for(const auto& [region, p] : std::vector<std::pair<std::size_t, ff::Point2d>>{
            {rooms.room_1, {9.8, 5}}, {rooms.connector, {10.5, 5}}, {rooms.room_2, {11.2, 5}}}) {
        const auto dir = field->region_direction(region, p, dest);
        EXPECT_EQ(dir.x, 0.0) << "region " << region;
        EXPECT_EQ(dir.y, 0.0) << "region " << region;
    }
    // Just outside it in room 1 (the exit spans x 9.5..11.5): a unit vector towards it.
    const auto outside = field->region_direction(rooms.room_1, {8.5, 5}, dest);
    EXPECT_NEAR(std::hypot(outside.x, outside.y), 1.0, 1e-12);
    EXPECT_GT(outside.x, 0.9);

    const auto path = trace(*field, geo->get_location(2, 5, rooms.room_1), dest);
    EXPECT_EQ(path.back().region(), rooms.room_1) << "room 1 heads for its own piece";
    EXPECT_GT(path.back().xy().x(), 9.4);
}

/// A seam on a hole edge: the ground floor opens through the inner edge of its hole onto a ramp
/// leading up to a platform inside the hole.
TEST(Floorfield, SeamOnAHoleEdge)
{
    GeometryBuilder surface{};
    const auto ground = surface.add_region(
        {{{0, 0}, {20, 0}, {20, 10}, {0, 10}},
         {{{2, 2}, {18, 2}, {18, 8}, {2, 8}, {2, 7}, {2, 3}}}},
        0.0);
    const auto platform = surface.add_region({{{12, 3}, {17, 3}, {17, 7}, {12, 7}}, {}}, 1.0);
    surface.connect_regions(ground, {{2, 3}, {2, 7}}, platform, {{12, 3}, {12, 7}});
    const auto geo = surface.build();

    auto field = field_over(*geo, 0.1);
    const auto dest = field->add_point_destination(platform, {15, 5});
    const auto path = trace(*field, geo->get_location(1, 5, ground), dest);
    EXPECT_EQ(path.back().region(), platform);
    EXPECT_NEAR(path.back().xy().x(), 15.0, 0.15);
    EXPECT_NEAR(path.back().z(), 1.0, 1e-9);
}

/// Two floors over the same footprint: a destination on the upper floor is reached by the ramp,
/// never straight through the floor above or below.
TEST(Floorfield, StackedFloorsAreKeptApart)
{
    const auto floors = test_geometries::stacked_floors_with_ramp();
    const auto& geo = floors.geometry;
    auto field = field_over(*geo, 0.1);
    const auto dest = field->add_point_destination(floors.room_2, {2, 2});

    // Right below the target: 4.5 m to the ramp, ~8.5 m up it, ~12.4 m back on the upper floor.
    EXPECT_GT(time_at(*field, floors.room_1, dest, {2, 2}), 20.0);

    const auto path = trace(*field, geo->get_location(2, 2, floors.room_1), dest);
    bool on_ramp = false;
    for(const auto& p : path) {
        on_ramp = on_ramp || p.region() == floors.connector;
    }
    EXPECT_TRUE(on_ramp);
    EXPECT_EQ(path.back().region(), floors.room_2);
    EXPECT_NEAR(path.back().xy().x(), 2.0, 0.15);
}

/// The length walked along the field's directions, against the exact geodesic.
TEST(Floorfield, ComparedWithTheExactGeodesic)
{
    struct Case {
        const char* name;
        std::unique_ptr<Geometry> geo;
        std::size_t from_region;
        epick::Point3D from;
        std::size_t to_region;
        epick::Point3D to;
    };
    std::vector<Case> cases{};
    auto floors = test_geometries::floors_joined_by_stairs();
    cases.push_back(
        {"two floors + stairs",
         std::move(floors.geometry),
         floors.room_1,
         {1, 2.5, 0},
         floors.room_2,
         {14, 4, 3}});
    auto rooms = test_geometries::two_rooms();
    cases.push_back(
        {"doorway", std::move(rooms.geometry), rooms.room_1, {5, 1, 0}, rooms.room_2, {20, 9, 0}});

    for(auto& c : cases) {
        const auto from = c.geo->get_location(c.from.x(), c.from.y(), c.from_region);
        SurfaceMeshShortestPathRoutingEngine geodesic{*c.geo};
        const auto geodesic_path =
            geodesic.get_shortest_path(from, c.geo->get_location(c.to.x(), c.to.y(), c.to_region));
        double g = 0.0;
        for(std::size_t i = 1; i < geodesic_path.size(); ++i) {
            g += std::sqrt(CGAL::squared_distance(geodesic_path[i - 1], geodesic_path[i]));
        }
        auto field = field_over(*c.geo, 0.1);
        const auto dest = field->add_point_destination(c.to_region, {c.to.x(), c.to.y()});
        const double walked = length_3d(trace(*field, from, dest));

        EXPECT_LT(std::abs(walked / g - 1), 0.03) << c.name << ": walked " << walked << " vs " << g;
    }
}

TEST(Floorfield, ErrorsBecomeExceptions)
{
    const auto floors = test_geometries::floors_joined_by_stairs();
    const auto& geo = floors.geometry;
    const auto ground = floors.room_1;
    auto field = field_over(*geo, 0.1);
    EXPECT_THROW(field->add_point_destination(ground, {50, 50}), rust::Error) << "not walkable";
    EXPECT_THROW(field->add_point_destination(7, {1, 1}), rust::Error) << "unknown region";
    EXPECT_THROW(field->region_direction(ground, {1, 1}, 42), rust::Error) << "unknown destination";
    const auto dest = field->add_point_destination(ground, {1, 2.5});
    EXPECT_THROW(field->add_point_destination(ground, {std::nan(""), 1}), rust::Error) << "NaN";
    EXPECT_THROW(field->region_direction(ground, {INFINITY, 1}, dest), rust::Error) << "infinity";
    EXPECT_THROW(field->region_direction(ground, {1e300, 1}, dest), rust::Error)
        << "far off the grid";
    EXPECT_THROW(field_over(*geo, 0.0), rust::Error) << "cell size";
    EXPECT_THROW(field_over(*geo, 1e-5), rust::Error) << "grid too large";

    auto graph = to_floorfield(*geo->region_graph_2d());
    graph.seams[0].index = 99;
    EXPECT_THROW(ff::new_multi_region_floorfield(graph, 0.1, 0.5), rust::Error) << "no such edge";
    graph = to_floorfield(*geo->region_graph_2d());
    graph.seams.truncate(graph.seams.size() - 1);
    EXPECT_THROW(ff::new_multi_region_floorfield(graph, 0.1, 0.5), rust::Error)
        << "one direction only";
}
