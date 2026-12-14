// SPDX-License-Identifier: LGPL-3.0-or-later
#include "mathematics.hpp"

#include "kernel.hpp"

#include <cassert>
#include <cmath>

// thanks to Sean Curtis
double hermite_interp(double t, double x1, double x2, double y1, double y2, double dy1, double dy2)
{
    assert(t >= x1 && t <= x2 && "Can only interpolate values inside the range");
    assert(x2 > x1 && "Intervals must be defined as x1 < x2");

    double scale = x2 - x1;
    t = (t - x1) / scale;
    double t2 = t * t;
    double t3 = t2 * t;
    double h1 = 2 * t3 - 3 * t2 + 1;
    double h2 = -2 * t3 + 3 * t2;
    double h3 = t3 - 2 * t2 + t;
    double h4 = t3 - t2;
    double left = y1 * h1 + dy1 * h3 * scale;
    double right = y2 * h2 + dy2 * h4 * scale;
    return left + right;
}

Vector mollify_e0(
    const Vector& orientation_to_target,
    double delta_t,
    int orientation_delay,
    const Vector& e0)
{
    constexpr double tau = 0.5;
    const Vector new_e0 = orientation_to_target;
    const double t = orientation_delay * delta_t;

    // Handover new target
    return e0 + (new_e0 - e0) * (1 - exp(-t / tau));
}
