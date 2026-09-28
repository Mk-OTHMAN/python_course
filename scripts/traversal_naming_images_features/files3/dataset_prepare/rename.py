"""
============================================================
rename.py
Dataset Renaming — One Command (folders + images)
============================================================

Runs the whole rename job in one step, using only the rules in
rename_map.py. Two modes:

  --in-place        rename the REAL dataset where it lives (no copy).
  --output PATH     write a renamed COPY to PATH (original untouched).

You edit ONE file (rename_map.py) and run ONE command.

Usage
-----
  # A) rename in the same location (overwrites names on the real data)
  python rename.py --in-place                       # dry-run preview
  python rename.py --in-place --apply               # do it

  # B) write a renamed copy to a new location
  python rename.py --output /home/mk/Desktop/renamed          # dry-run
  python rename.py --output /home/mk/Desktop/renamed --apply  # do it
  python rename.py --output /home/mk/Desktop/renamed --apply --link  # hardlink

Both modes default to a dry-run; nothing changes until you add --apply.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import config
import rename_map
import rename_folders
import rename_images

logger = logging.getLogger("rename")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="rename.py",
        description="Rename dataset folders and images in one step (rename_map.py).",
    )
    parser.add_argument("--input", type=Path, default=None,
                        help="source dataset root (default: config.INPUT_ROOT).")

    # Exactly one destination mode is required.
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--in-place", dest="in_place", action="store_true",
                      help="rename the real dataset where it lives (no copy).")
    mode.add_argument("--output", type=Path, default=None,
                      help="write a renamed COPY to this new location.")

    parser.add_argument("--apply", action="store_true",
                        help="actually write (default: dry-run preview).")
    parser.add_argument("--link", action="store_true",
                        help="[copy mode] hardlink files instead of copying.")
    parser.add_argument("--skip-generated", action="store_true",
                        help="do NOT update already-generated feature images "
                             "(by default they are updated to match).")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging.")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    src = Path(args.input or config.INPUT_ROOT)

    # Auto-number item folders (Item-1, Item-10, ... -> Item-1, Item-2, ...)
    # based on the ITEM_* settings in rename_map.py. Tolerant of older
    # rename_map.py files that don't define these yet.
    if getattr(rename_map, "ITEM_AUTONUMBER", False) and hasattr(rename_map, "autonumber_items"):
        item_map = rename_map.autonumber_items(src)
        if item_map:
            logger.info(
                "Auto-numbering %d item folders -> prefix '%s' starting at %d.",
                len(item_map),
                getattr(rename_map, "ITEM_PREFIX", ""),
                getattr(rename_map, "ITEM_START", 1),
            )

    # ----------------------------------------------------------
    # MODE A: in place — rename the real dataset
    # ----------------------------------------------------------
    if args.in_place:
        if args.apply:
            logger.warning("IN-PLACE mode: this renames your REAL dataset at %s.", src)
            logger.warning("Make sure you have a backup. Ctrl-C now to abort.")
        logger.info("=== STEP 1/2: renaming folders (in place) ===")
        code = rename_folders.rename_inplace(src, apply=args.apply)
        if code != 0:
            return code
        logger.info("=== STEP 2/2: renaming images (in place) ===")
        code = rename_images.run(src, apply=args.apply)
        if code != 0:
            return code
        if not args.skip_generated:
            logger.info("=== STEP 3: updating generated feature images ===")
            rename_images.rename_generated(src, apply=args.apply)
        logger.info("Done." if args.apply else "Dry-run complete. Add --apply to write.")
        return 0

    # ----------------------------------------------------------
    # MODE B: copy — write a renamed copy to a new location
    # ----------------------------------------------------------
    dst = args.output.resolve()
    if dst == src.resolve() or src.resolve() in dst.parents:
        logger.error("Output must be OUTSIDE the source dataset. Got: %s", dst)
        return 2

    logger.info("=== STEP 1/2: renaming folders (copy) ===")
    code = rename_folders.run(src, dst, apply=args.apply, link=args.link)
    if code != 0:
        return code

    logger.info("=== STEP 2/2: renaming images (copy) ===")
    # On a dry-run the copy doesn't exist yet, so preview against the source
    # (the result is identical because names are rebuilt through rename_map).
    image_root = dst if args.apply else src
    code = rename_images.run(image_root, apply=args.apply)
    if code != 0:
        return code

    if not args.skip_generated:
        logger.info("=== STEP 3: updating generated feature images ===")
        rename_images.rename_generated(image_root, apply=args.apply)

    if args.apply:
        logger.info("Done. Renamed dataset is at: %s", dst)
    else:
        logger.info("Dry-run complete. Re-run with --apply to write to: %s", dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
