# SPDX-License-Identifier: GPL-3.0-or-later
"""Run Studio3D's independently maintained surface and comparison tools."""

import argparse
import json
from pathlib import Path
import sys

from . import __version__


def main():
    parser = argparse.ArgumentParser(prog="python -m studio3d", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    surface = commands.add_parser("surface", help="Build texture maps for a metric UV chart")
    surface.add_argument("--spec", required=True, type=Path)
    surface.add_argument("--out", required=True, type=Path)
    surface.add_argument("--dry-run", action="store_true")
    commands.add_parser("compare", help="Compare matched PNG frames and protected regions")
    if sys.argv[1:2] == ["compare"]:
        from .compare_frames import main as compare_main
        del sys.argv[1]
        return compare_main()
    args = parser.parse_args()
    from .surface_chart import run
    try:
        receipt = run(args.spec, args.out, dry_run=args.dry_run)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Cannot build surface: {exc}\n")
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
