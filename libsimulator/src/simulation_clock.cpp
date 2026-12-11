// SPDX-License-Identifier: LGPL-3.0-or-later
#include "simulation_clock.hpp"

#include "simulation_error.hpp"

#include <cmath>
#include <cstdint>

SimulationClock::SimulationClock(double dt) : _dt(dt)
{
    if(!std::isfinite(dt) || dt <= 0.0) {
        throw InvalidValueError("dt must be a finite time step > 0 s, got {}", dt);
    }
}

void SimulationClock::advance()
{
    ++_iteration;
}

double SimulationClock::elapsed_time() const
{
    return _dt * _iteration;
}

uint64_t SimulationClock::iteration() const
{
    return _iteration;
}

double SimulationClock::dt() const
{
    return _dt;
}
