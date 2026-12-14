// SPDX-License-Identifier: LGPL-3.0-or-later
#pragma once

#include "kernel.hpp"

double hermite_interp(double x, double x1, double x2, double y1, double y2, double dy1, double dy2);

Vector mollify_e0(
    const Vector& orientation_to_target,
    double delta_t,
    int orientation_delay,
    const Vector& e0);
