# SPDX-License-Identifier: LGPL-3.0-or-later
"""The ``versions`` subcommand: a thin wrapper over ``versions``.

Usage: ``jps-website-tooling versions DIR [--kind {docs,vv}]``. The kind
names the URL prefix in ``versions.json``; without ``--kind`` it is ``vv``
for a directory named ``vv`` and ``docs`` otherwise. Prints nothing on
success; errors are reported through ``out.write_error`` by ``cli.main``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from jps_website_tooling import versions
from jps_website_tooling.subcommand import Subparsers, requirements_epilog

REQUIREMENTS = ("packaging",)


def _run(args: argparse.Namespace) -> int:
    """Handle the ``versions`` subcommand.

    Args:
        args: Parsed arguments with ``docs`` and ``kind`` (None: derived
            from the directory name).

    Returns:
        0 on success; errors propagate to ``cli.main``.
    """
    docs = Path(args.docs)
    kind: versions.Kind = args.kind or (
        "vv" if docs.resolve().name == "vv" else "docs"
    )
    versions.write_versions(docs, kind)
    return 0


def add_subcommand(subparsers: Subparsers) -> None:
    """Register the ``versions`` subcommand.

    Args:
        subparsers: The top-level parser's subparsers action.
    """
    parser = subparsers.add_parser(
        "versions",
        help="rewrite <dir>/versions.json and the <dir>/stable symlink "
        "(docs/ or vv/)",
        description=versions.__doc__,
        epilog=requirements_epilog(REQUIREMENTS),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("docs", help="the docs/ or vv/ directory")
    parser.add_argument(
        "--kind",
        choices=("docs", "vv"),
        default=None,
        help="the project whose URLs versions.json lists (default: vv for "
        "a directory named vv, docs otherwise)",
    )
    parser.set_defaults(func=_run)
