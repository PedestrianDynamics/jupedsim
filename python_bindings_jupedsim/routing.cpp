// SPDX-License-Identifier: LGPL-3.0-or-later
#include "conversion.hpp"
#include "floorfield_routing_engine.hpp"
#include "geometry/geometry.hpp"
#include "geometry/location.hpp"
#include "region.hpp"
#include "simulation_error.hpp"
#include "surface_mesh_shortest_path_routing_engine.hpp"
#include "type_casters.hpp" // IWYU pragma: keep

#include <CGAL/Polygon_mesh_processing/IO/polygon_mesh_io.h>
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h> // IWYU pragma: keep

#include <algorithm>
#include <memory>
#include <string>
#include <tuple>
#include <vector>

namespace py = pybind11;

namespace
{
/// Checks that the arrays of @p grid hold one entry per cell: the NumPy copies of its
/// values and directions rely on it.
void check_cell_count(const TravelTimeGrid& grid)
{
    const auto cells = grid.info.cell_count();
    if(grid.values.size() != cells || grid.directions.size() != cells) {
        throw JupedsimInternalError(
            "TravelTimeGrid of {}x{} cells holds {} values and {} directions",
            grid.info.width,
            grid.info.height,
            grid.values.size(),
            grid.directions.size());
    }
}

void check_on_engine_geometry(
    const SurfaceMeshShortestPathRoutingEngine& engine,
    const Location& location,
    const char* what)
{
    if(!location.belongs_to(engine.geometry())) {
        throw InvalidValueError("{} {} belongs to another geometry.", what, location);
    }
}

/// The placement properties every floor field grid has: origin, size and extent.
template <typename Grid>
void def_placement(py::class_<Grid>& grid)
{
    grid.def_property_readonly(
            "origin",
            [](const Grid& g) { return std::tuple{g.info.origin.x(), g.info.origin.y()}; },
            "Lower-left corner of cell (0, 0) in metres.")
        .def_property_readonly(
            "width", [](const Grid& g) { return g.info.width; }, "Number of cells along x.")
        .def_property_readonly(
            "height", [](const Grid& g) { return g.info.height; }, "Number of cells along y.")
        .def_property_readonly(
            "cell_size",
            [](const Grid& g) { return g.info.cell_size; },
            "Edge length of a cell in metres.")
        .def_property_readonly(
            "extent",
            [](const Grid& g) {
                const auto& i = g.info;
                return std::tuple{
                    i.origin.x(),
                    i.origin.x() + i.width * i.cell_size,
                    i.origin.y(),
                    i.origin.y() + i.height * i.cell_size};
            },
            "``(x_min, x_max, y_min, y_max)``")
        .def("__repr__", [](const Grid& g) {
            return py::str("{}(origin=({}, {}), width={}, height={}, cell_size={})")
                .format(
                    py::type::of<Grid>().attr("__name__"),
                    g.info.origin.x(),
                    g.info.origin.y(),
                    g.info.width,
                    g.info.height,
                    g.info.cell_size);
        });
}
} // namespace

void init_routing(py::module_& m)
{
    const FloorfieldOptions floorfield_defaults{};
    py::class_<FloorfieldOptions> floorfield_options(m, "FloorfieldOptions");
    floorfield_options.doc() = clean_doc(R"(
        Parameters of the floor fields that route agents to their targets.

        Args:
            cell_size: Edge length of a floor field grid cell [m]. Smaller cells give
                smoother routes at the cost of memory and setup time.
            wall_influence_radius: Distance from walls within which the default speed field
                is reduced, so agents are not routed too close to walls [m]. The speed falls
                linearly from 1 m/s at this distance to 0.01 m/s at the wall.
    )");
    floorfield_options
        .def(
            py::init([](double cell_size, double wall_influence_radius) {
                return FloorfieldOptions{cell_size, wall_influence_radius};
            }),
            py::kw_only(),
            py::arg("cell_size") = floorfield_defaults.cell_size,
            py::arg("wall_influence_radius") = floorfield_defaults.wall_influence_radius)
        .def_readwrite("cell_size", &FloorfieldOptions::cell_size)
        .def_readwrite("wall_influence_radius", &FloorfieldOptions::wall_influence_radius)
        .def("__repr__", [](const FloorfieldOptions& self) {
            return py::str("FloorfieldOptions(cell_size={!r}, wall_influence_radius={!r})")
                .format(self.cell_size, self.wall_influence_radius);
        });

    py::class_<TravelTimeGrid> travel_time_grid(m, "TravelTimeGrid");
    travel_time_grid.doc() = clean_doc(R"(
        Travel times and walking directions to one target on the floor field grid of one
        region.

        Get one from :func:`~jupedsim.Simulation.travel_times`. All regions share one
        lattice, so the grids of neighbouring regions line up cell for cell. Plot one
        with matplotlib:

        .. code:: python

            exit_ = sim.add_target(jps.Exit([(exit_area, room)]))
            grid = sim.travel_times(exit_)[room]
            plt.imshow(
                np.ma.masked_invalid(grid.values),
                origin="lower",
                extent=grid.extent,
            )
    )");
    def_placement(travel_time_grid);
    travel_time_grid
        .def_property_readonly(
            "values",
            [](const TravelTimeGrid& g) {
                check_cell_count(g);
                py::array_t<double> values(
                    {static_cast<py::ssize_t>(g.info.height),
                     static_cast<py::ssize_t>(g.info.width)});
                std::copy(g.values.begin(), g.values.end(), values.mutable_data());
                return values;
            },
            "Travel times in seconds as an array of shape ``(height, width)``; row 0 is the "
            "lowest. Zero inside the target's area, ``inf`` where a cell is not walkable. "
            "Each access returns a new copy.")
        .def_property_readonly(
            "directions",
            [](const TravelTimeGrid& g) {
                check_cell_count(g);
                py::array_t<double> directions(
                    {static_cast<py::ssize_t>(g.info.height),
                     static_cast<py::ssize_t>(g.info.width),
                     py::ssize_t{2}});
                auto* out = directions.mutable_data();
                for(const auto& d : g.directions) {
                    *out++ = d.x();
                    *out++ = d.y();
                }
                return directions;
            },
            "Walking directions as unit vectors ``(x, y)`` in an array of shape "
            "``(height, width, 2)``, laid out like :attr:`values`: the direction an agent at "
            "a cell's centre is sent along. Zero inside the target's area, ``nan`` where a "
            "cell is not walkable. Each access returns a new copy.");

    py::class_<SpeedGrid> speed_grid(m, "SpeedGrid");
    speed_grid.doc() = clean_doc(R"(
        Walking speeds over the floor field grid of one region, the same grid as
        :class:`~jupedsim.TravelTimeGrid`'s.

        Get one from :func:`~jupedsim.Simulation.default_speed_fields` or
        :func:`~jupedsim.Simulation.custom_speed_fields`, change its values and hand them
        back with :func:`~jupedsim.Simulation.set_default_speed_field` or
        :func:`~jupedsim.Simulation.set_custom_speed_field`, for example to route agents
        around smoke:

        .. code:: python

            grid = sim.default_speed_fields()[room]
            x, y = grid.cell_centers
            sim.set_default_speed_field(room, grid.values * visibility(x, y))
    )");
    def_placement(speed_grid);
    speed_grid
        .def_property_readonly(
            "values",
            [](const SpeedGrid& g) {
                const auto cells = g.info.cell_count();
                if(g.values.size() != cells) {
                    throw JupedsimInternalError(
                        "SpeedGrid of {}x{} cells holds {} values",
                        g.info.width,
                        g.info.height,
                        g.values.size());
                }
                py::array_t<double> values(
                    {static_cast<py::ssize_t>(g.info.height),
                     static_cast<py::ssize_t>(g.info.width)});
                std::copy(g.values.begin(), g.values.end(), values.mutable_data());
                return values;
            },
            "Speeds in m/s as an array of shape ``(height, width)``; row 0 is the lowest. "
            "Positive where a cell is walkable, 0 elsewhere. Each access returns a new copy.")
        .def_property_readonly(
            "cell_centers",
            [](const SpeedGrid& g) {
                const auto& i = g.info;
                const std::vector<py::ssize_t> shape{
                    static_cast<py::ssize_t>(i.height), static_cast<py::ssize_t>(i.width)};
                py::array_t<double> x(shape);
                py::array_t<double> y(shape);
                auto xs = x.mutable_unchecked<2>();
                auto ys = y.mutable_unchecked<2>();
                for(py::ssize_t row = 0; row < shape[0]; ++row) {
                    for(py::ssize_t col = 0; col < shape[1]; ++col) {
                        xs(row, col) =
                            i.origin.x() + (static_cast<double>(col) + 0.5) * i.cell_size;
                        ys(row, col) =
                            i.origin.y() + (static_cast<double>(row) + 0.5) * i.cell_size;
                    }
                }
                return std::tuple{x, y};
            },
            "``(x, y)``: the coordinates of every cell's centre in metres, two arrays laid "
            "out like :attr:`values`.");

    py::class_<Location> location(m, "Location");
    location.doc() = clean_doc(R"(
        A point on the walkable surface, together with the region it lies in.

        Locations cannot be created directly, get them from a region or an agent:

        .. code:: python

            upper_floor.at(x, y)
            sim.agent(agent_id).location

        A location is read-only. It does not move with an agent: read
        :attr:`~jupedsim.Agent.location` again to get the agent's current
        location.
    )");
    location
        .def_property_readonly(
            "x",
            [](const Location& l) { return l.xy().x(); },
            clean_doc("x coordinate in metres.").c_str())
        .def_property_readonly(
            "y",
            [](const Location& l) { return l.xy().y(); },
            clean_doc("y coordinate in metres.").c_str())
        .def_property_readonly(
            "xy",
            [](const Location& l) { return into_tuple(l.xy()); },
            clean_doc("``(x, y)`` in metres.").c_str())
        .def_property_readonly(
            "z", &Location::z, clean_doc("Height of the surface here, in metres.").c_str())
        .def_property_readonly(
            "region_id",
            &Location::region,
            clean_doc("Id of the region this location lies in.").c_str())
        .def_property_readonly(
            "region",
            [](const py::object& self) {
                const auto& l = self.cast<const Location&>();
                // Non-owning: the location's own lifetime guarantees keep its geometry
                // alive, and the handle keeps the location alive.
                return KeptAliveBy<RegionHandle>{
                    region_of(
                        std::shared_ptr<const Geometry>(std::shared_ptr<void>{}, &l.geometry()),
                        l.region()),
                    self};
            },
            clean_doc("Region this location lies in.").c_str())
        .def("__repr__", [](const Location& l) {
            // Python float formatting (3.0, not fmt's 3), as the former Python wrapper printed.
            return py::str("Location({!r}, {!r}, {!r})").format(l.xy().x(), l.xy().y(), l.z());
        });

    py::class_<SurfaceMeshShortestPathRoutingEngine> shortest_path(
        m, "SurfaceMeshShortestPathRoutingEngine");
    shortest_path.doc() = clean_doc(R"(
        Shortest paths over the walkable surface of a geometry, across floors.

        Paths keep :meth:`wall_clearance` off the wall corners they turn around.
        Direct steering uses this engine.
    )");
    shortest_path
        // The engine borrows the geometry; keep_alive ties the Python-side
        // Geometry's lifetime to the engine so the borrow can't dangle.
        .def(
            py::init([](const Geometry& geometry) {
                return std::make_unique<SurfaceMeshShortestPathRoutingEngine>(geometry);
            }),
            py::arg("geometry"),
            py::keep_alive<1, 2>())
        .def(
            "get_shortest_path",
            [](SurfaceMeshShortestPathRoutingEngine& self,
               const Location& source,
               const Location& target) {
                check_on_engine_geometry(self, source, "source");
                check_on_engine_geometry(self, target, "target");
                return self.get_shortest_path(source, target);
            },
            py::arg("source"),
            py::arg("target"),
            clean_doc(R"(
                Shortest path from ``source`` to ``target``.

                Returns:
                    The corner points ``(x, y, z)`` of the path, from ``source`` to
                    ``target``.

                Raises:
                    InvalidValueError: If a location belongs to another geometry.
            )")
                .c_str())
        .def(
            "get_orientation",
            [](SurfaceMeshShortestPathRoutingEngine& self,
               const Location& source,
               const Location& target) {
                check_on_engine_geometry(self, source, "source");
                check_on_engine_geometry(self, target, "target");
                return self.get_orientation(source, target);
            },
            py::arg("source"),
            py::arg("target"),
            clean_doc(R"(
                Unit vector from ``source`` along the path to ``target``, in (x, y).

                ``(0, 0)`` once ``target`` is reached.

                Raises:
                    InvalidValueError: If a location belongs to another geometry.
            )")
                .c_str())
        .def(
            "wall_clearance",
            &SurfaceMeshShortestPathRoutingEngine::wall_clearance,
            clean_doc("Distance in metres that paths keep from wall corners.").c_str());
}
