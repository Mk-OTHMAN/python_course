"""
============================================================
build_location_map.py
Dataset Feature Framework — Build The Code Map
============================================================

Scans the dataset and writes the location map (location_map.json). Run
this ONCE before generating in "coded" naming mode, and again whenever
the set of original images changes.

Usage
-----
    python build_location_map.py
    python build_location_map.py --input /data/category --output map.json
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import config
from location_map import LocationMap

logger = logging.getLogger("build_location_map")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="build_location_map.py",
        description="Build the location/id code map for coded naming.",
    )
    parser.add_argument("--input", type=Path, default=None,
                        help="dataset root (default: config.INPUT_ROOT).")
    parser.add_argument("--output", type=Path, default=None,
                        help="map file to write (default: config.LOCATION_MAP_PATH).")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging.")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    root = Path(args.input or config.INPUT_ROOT)
    out = Path(args.output or config.LOCATION_MAP_PATH)

    if not root.exists():
        logger.error("Dataset root does not exist: %s", root)
        return 2

    logger.info("Scanning %s ...", root)
    existing = LocationMap.load(out) if out.exists() else None
    if existing is not None:
        logger.info("Updating existing map (keeping current codes) ...")
    location_map = LocationMap.build(
        root,
        loc_prefix=config.LOCATION_CODE_PREFIX,
        loc_width=config.LOCATION_CODE_WIDTH,
        id_width=config.STATIC_ID_WIDTH,
        existing=existing,
    )
    location_map.save(out)
    logger.info(
        "Wrote %s: %d locations, %d original images.",
        out, len(location_map.locations), len(location_map.images),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
