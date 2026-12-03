# SPDX-License-Identifier: LGPL-3.0-or-later
"""Pixel diff of two screenshot directories (smoke.py --shots output).

Compares every top-level ``*.png`` of BASELINE with the file of the same
name in NEW after conversion to RGB; a pixel counts as changed when one
channel differs by more than ``--tolerance`` (default 2: rounded-corner
antialiasing varies by +-1 between runs):

    python jupedsim.org/theme/tests/shotdiff.py BASELINE NEW --out DIFFDIR

Prints ``same <name>``, ``DIFF <name> (<n> px, bbox x0,y0,x1,y1)``,
``SIZE <name> <wxh> vs <wxh>`` or ``MISSING <name>`` per file, writes a diff
image (changed pixels red over the greyed baseline) to DIFFDIR for each DIFF
and ends with ``SHOTDIFF <same> same / <other> differ`` (exit 1 if any file
is not the same). ``--common`` compares only names present in both
directories. Nothing to compare (no baseline ``*.png``, or no shared name
with ``--common``) prints ``SHOTDIFF nothing compared …`` and exits 2.
"""

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageChops

# Full-page shots of long pages exceed Pillow's decompression-bomb limit;
# the inputs are our own screenshots.
Image.MAX_IMAGE_PIXELS = None


def _mask(ia: Image.Image, ib: Image.Image, tolerance: int) -> Image.Image:
    diff = ImageChops.difference(ia, ib)
    r, g, b = diff.split()
    peak = ImageChops.lighter(ImageChops.lighter(r, g), b)
    return peak.point(lambda v: 255 if v > tolerance else 0)


def compare(
    a: Path, b: Path, tolerance: int = 2
) -> tuple[str, int, tuple[int, int, int, int] | None]:
    """Compare two images pixel by pixel.

    Args:
        a: Baseline image.
        b: New image.
        tolerance: Largest per-channel difference that still counts as equal.

    Returns:
        ``(status, changed_pixels, bbox)``: status is ``"same"``, ``"DIFF"``,
        ``"SIZE"`` or ``"MISSING"`` (``b`` does not exist); bbox is the
        changed region (left, upper, right, lower) or ``None``.
    """
    if not b.is_file():
        return "MISSING", 0, None
    with Image.open(a) as ia, Image.open(b) as ib:
        ia, ib = ia.convert("RGB"), ib.convert("RGB")
        if ia.size != ib.size:
            return "SIZE", 0, None
        mask = _mask(ia, ib, tolerance)
        bbox = mask.getbbox()
        if bbox is None:
            return "same", 0, None
        return "DIFF", mask.histogram()[255], bbox


def _diff_image(a: Path, b: Path, out: Path, tolerance: int) -> None:
    with Image.open(a) as ia, Image.open(b) as ib:
        ia, ib = ia.convert("RGB"), ib.convert("RGB")
        mask = _mask(ia, ib, tolerance)
        grey = Image.blend(ia, Image.new("RGB", ia.size, "white"), 0.7)
        grey.paste(Image.new("RGB", ia.size, (255, 0, 0)), mask=mask)
        out.parent.mkdir(parents=True, exist_ok=True)
        grey.save(out)


def _size(path: Path) -> str:
    with Image.open(path) as im:
        return f"{im.size[0]}x{im.size[1]}"


def main(argv: list[str] | None = None) -> int:
    """Run the comparison from the command line.

    Args:
        argv: Command-line arguments (default: ``sys.argv[1:]``).

    Returns:
        0 when every compared file is the same, 1 when one is not, 2 when
        nothing was compared.
    """
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("baseline", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--common",
        action="store_true",
        help="compare only names present in both directories",
    )
    parser.add_argument(
        "--tolerance",
        type=int,
        default=2,
        help="largest per-channel difference counted as equal (default 2)",
    )
    args = parser.parse_args(argv)
    same = other = 0
    for a in sorted(args.baseline.glob("*.png")):
        b = args.new / a.name
        if args.common and not b.is_file():
            continue
        status, n, bbox = compare(a, b, args.tolerance)
        if status == "same":
            same += 1
            print(f"same {a.name}")
            continue
        other += 1
        if status == "DIFF":
            box = ",".join(map(str, bbox))
            print(f"DIFF {a.name} ({n} px, bbox {box})")
            _diff_image(a, b, args.out / a.name, args.tolerance)
        elif status == "SIZE":
            print(f"SIZE {a.name} {_size(a)} vs {_size(b)}")
        else:
            print(f"MISSING {a.name}")
    if same + other == 0:
        print(
            f"SHOTDIFF nothing compared ({args.baseline} has no *.png"
            + (f" also in {args.new})" if args.common else ")")
        )
        return 2
    print(f"SHOTDIFF {same} same / {other} differ")
    return 1 if other else 0


if __name__ == "__main__":
    sys.exit(main())
