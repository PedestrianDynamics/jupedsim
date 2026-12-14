// SPDX-License-Identifier: LGPL-3.0-or-later
#include "geometry/segment_grid.hpp"

#include "kernel.hpp"
#include "line_segment.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <set>
#include <vector>

Cell make_cell(Point p)
{
    return {floor(p.x() / cell_extend) * cell_extend, floor(p.y() / cell_extend) * cell_extend};
}

bool is_n4_adjacent(const Cell& a, const Cell& b)
{
    const auto dx = static_cast<int>(abs(a.x() - b.x()) / cell_extend);
    const auto dy = static_cast<int>(abs(a.y() - b.y()) / cell_extend);
    return dx + dy == 1;
}

std::set<Cell> cells_from_line_segment(LineSegment ls)
{
    const auto first_cell = make_cell(ls.p1);
    const auto last_cell = make_cell(ls.p2);
    if(first_cell == last_cell) {
        return {first_cell};
    }

    if(is_n4_adjacent(first_cell, last_cell)) {
        return {first_cell, last_cell};
    }

    std::set<Cell> cells{first_cell, last_cell};

    const auto to_multiple = [](double x) { return ceil(x / cell_extend) * cell_extend; };
    const auto [xmin, xmax] = std::minmax({ls.p1.x(), ls.p2.x()});
    const auto [ymin, ymax] = std::minmax({ls.p1.y(), ls.p2.y()});
    const auto vec_p1p2 = ls.p2 - ls.p1;
    std::vector<Point> intersections{};
    // Skip the grid lines parallel to the segment: if it lies on one, 'fact' is 0/0. std::sort may
    // then move the NaN between two intersections, and the cell between them is missed.
    if(vec_p1p2.x() != 0) {
        for(double x_intersect = to_multiple(xmin); x_intersect <= xmax;
            x_intersect += cell_extend) {
            const double fact = (x_intersect - ls.p1.x()) / vec_p1p2.x();
            intersections.emplace_back(x_intersect, ls.p1.y() + fact * vec_p1p2.y());
        }
    }
    if(vec_p1p2.y() != 0) {
        for(double y_intersect = to_multiple(ymin); y_intersect <= ymax;
            y_intersect += cell_extend) {
            const double fact = (y_intersect - ls.p1.y()) / vec_p1p2.y();
            intersections.emplace_back(ls.p1.x() + fact * vec_p1p2.x(), y_intersect);
        }
    }
    std::sort(std::begin(intersections), std::end(intersections));
    for(size_t index = 1; index < intersections.size(); ++index) {
        cells.insert(make_cell(midpoint(intersections[index - 1], intersections[index])));
    }
    return cells;
}
