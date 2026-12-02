# SPDX-License-Identifier: LGPL-3.0-or-later
"""Command line of the V+V notebook runner.

``python -m jupedsim.validation_verification --out DIR [options]``; see
``--help``. Exit codes: 0 ok (or mismatches other than Error with
``--skip-comparison-with-expected``), 1 an Error row or (without the
flag) a mismatch, 2 runner failure.
"""

import argparse
import sys
from pathlib import Path

from jupedsim.validation_verification import _runner


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m jupedsim.validation_verification",
        description=(
            "Execute the V+V notebooks, collect their results and compare "
            "the outcomes with the expected outcomes. Without --standard "
            "and --notebook every notebook runs."
        ),
    )
    parser.add_argument(
        "--standard",
        action="append",
        metavar="STD",
        help="run the rows of this standard (imo, rimea, nist, iso); "
        "repeatable",
    )
    parser.add_argument(
        "--notebook",
        action="append",
        metavar="SLUG",
        help="run the notebook of this row, e.g. rimea-1; repeatable",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=2,
        metavar="N",
        help="notebooks executed in parallel (default: 2)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=3600,
        metavar="S",
        help="seconds per notebook (default: 3600)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        metavar="DIR",
        help="output directory: results.json, manifest.json, notebooks/",
    )
    parser.add_argument(
        "--skip-comparison-with-expected",
        action="store_true",
        help="report mismatches with the expected outcomes without failing "
        "the run; Error rows still fail it (exit 1)",
    )
    parser.add_argument(
        "--source-sha",
        metavar="SHA",
        help="commit recorded in results.json (with --merge: the runs "
        "must carry the same one or none)",
    )
    parser.add_argument(
        "--version",
        metavar="V",
        help="version label recorded in results.json (with --merge: the "
        "runs must carry the same one or none)",
    )
    parser.add_argument(
        "--merge",
        nargs="+",
        type=Path,
        metavar="DIR",
        help="combine the output directories of earlier runs into --out "
        "instead of running notebooks, then compare",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: Arguments without the program name; defaults to
            ``sys.argv[1:]``.

    Returns:
        The exit code.
    """
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.merge:
            if args.standard or args.notebook:
                parser.error(
                    "--merge cannot be combined with --standard/--notebook"
                )
            return _runner.merge(
                args.merge,
                args.out,
                skip_comparison=args.skip_comparison_with_expected,
                source_sha=args.source_sha,
                version=args.version,
            )
        return _runner.run(
            standards=args.standard,
            notebooks=args.notebook,
            out=args.out,
            jobs=args.jobs,
            timeout=args.timeout,
            skip_comparison=args.skip_comparison_with_expected,
            source_sha=args.source_sha,
            version=args.version,
        )
    except ImportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
