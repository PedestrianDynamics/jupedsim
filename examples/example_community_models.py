# SPDX-License-Identifier: LGPL-3.0-or-later

"""Example: the community models in ``jupedsim.models``.

Two groups cross a 20 m x 8 m corridor in opposite directions, simulated with
one of the Python models contributed to ``jupedsim.models``:

- ``rvo``: Reciprocal Velocity Obstacles (van den Berg et al. 2008)
- ``orca``: Optimal Reciprocal Collision Avoidance (van den Berg et al. 2011)
- ``pledestrians``: least-effort velocity choice (Guy et al. 2010)
- ``sph_crowds``: SPH crowds (van Toll et al. 2021)
- ``universal_power_law``: anticipatory power law (Karamouzas et al. 2014)
- ``nomad``: NOMAD (Hoogendoorn and Bovy 2003)

Every agent is steered to a point on the far side. The models run in Python,
so the simulation takes from seconds to a minute depending on the model.

Extra dependency for ``pledestrians`` (beyond JuPedSim itself):

    pip install scipy

Usage:

    python example_community_models.py --model orca

The script writes ``community_<model>.sqlite`` to the current working directory.
"""

import argparse
import pathlib

import jupedsim as jps
import numpy as np
import shapely


def make_model(name, rng):
    """Model, time step in s and a factory ``(start, goal) -> state``."""
    if name == "rvo":
        from jupedsim.models.rvo import (
            ReciprocalVelocityObstacleModel,
            RVOState,
        )

        return (
            ReciprocalVelocityObstacleModel(),
            0.025,
            lambda start, goal: RVOState(velocity=(0.0, 0.0)),
        )
    if name == "orca":
        from jupedsim.models.orca import ORCAModel, ORCAState

        return (
            ORCAModel(pref_noise=1e-4),
            0.05,
            lambda start, goal: ORCAState(),
        )
    if name == "pledestrians":
        from jupedsim.models.pledestrians import PLEdestriansModel, PLEState

        return (
            PLEdestriansModel(pref_noise=1e-4),
            0.05,
            lambda start, goal: PLEState(position=start, goal=goal),
        )
    if name == "sph_crowds":
        from jupedsim.models.sph_crowds import SPHCrowdModel, make_state

        counter = iter(range(1_000_000))
        return (
            SPHCrowdModel(),
            0.02,
            lambda start, goal: make_state(rng, "SF->SPH", next(counter)),
        )
    if name == "universal_power_law":
        from jupedsim.models.universal_power_law import (
            PowerLawState,
            UniversalPowerLawModel,
        )

        return (
            UniversalPowerLawModel(),
            0.01,
            lambda start, goal: PowerLawState(velocity=(0.0, 0.0)),
        )
    if name == "nomad":
        from jupedsim.models.nomad import NomadModel, NomadState

        return (
            NomadModel(),
            0.01,
            lambda start, goal: NomadState(),
        )
    raise ValueError(f"unknown model {name!r}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--model",
        default="orca",
        choices=[
            "rvo",
            "orca",
            "pledestrians",
            "sph_crowds",
            "universal_power_law",
            "nomad",
        ],
    )
    parser.add_argument("--agents-per-group", type=int, default=15)
    parser.add_argument("--duration", type=float, default=20.0)
    args = parser.parse_args()

    rng = np.random.default_rng(1)
    model, dt, make_state = make_model(args.model, rng)

    builder = jps.GeometryBuilder()
    corridor = builder.add_region(polygon=shapely.box(0, 0, 20, 8), height=0.0)
    out = pathlib.Path(f"community_{args.model}.sqlite")
    with jps.SqliteTrajectoryWriter(
        output_file=out, every_nth_frame=max(1, round(0.1 / dt))
    ) as writer:
        sim = jps.Simulation(
            model=model,
            geometry=builder.build(),
            dt=dt,
            trajectory_writer=writer,
        )
        # Each group on a grid of 5 rows, 0.9 m apart, with a small jitter
        # so that the two groups do not meet exactly head-on.
        for x_start, x_goal, step in [(1.0, 19.0, 0.9), (19.0, 1.0, -0.9)]:
            for k in range(args.agents_per_group):
                x = x_start + step * (k // 5)
                y = 2.0 + (k % 5) + rng.uniform(-0.15, 0.15)
                start = (float(x), float(y))
                goal = (x_goal, float(y))
                sim.add_agent(
                    corridor.at(*start),
                    steer_to=corridor.at(*goal),
                    state=make_state(start, goal),
                )
        sim.iterate(round(args.duration / dt))
    print(
        f"{args.model}: simulated {sim.elapsed_time():.1f} s, "
        f"wrote {out.resolve()}"
    )


if __name__ == "__main__":
    main()
