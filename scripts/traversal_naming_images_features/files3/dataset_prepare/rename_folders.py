"""
============================================================
rename_folders.py
Dataset Renaming — Copy With Renamed Folders
============================================================

Copies the dataset into a NEW root, applying rename_map to every folder
name. The original dataset is never touched. Files are copied with their
original names; run ``rename_images.py`` on the copy afterwards to sync
image names to the new folder paths.

Usage
-----
    python rename_folders.py --output /path/renamed              # dry-run
    python rename_folders.py --output /path/renamed --apply      # write copy
    python rename_folders.py --output /path/renamed --apply --link  # hardlink files (fast, no extra disk)

Dry-run (default) prints every folder rename and any collisions, and
writes nothing.
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import sys
from pathlib import Path

import config
from rename_map import normalize_name

logger = logging.getLogger("rename_folders")


def run(src_root: Path, dst_root: Path, *, apply: bool, link: bool) -> int:
    if not src_root.exists():
        logger.error("Input root does not exist: %s", src_root)
        return 2

    dst_owner: dict[Path, Path] = {}   # dst dir -> the source dir that created it
    dir_renames = 0
    files_planned = 0
    folder_collisions = 0
    file_collisions = 0

    for current, _dirs, filenames in os.walk(src_root):
        current_path = Path(current)
        rel = current_path.relative_to(src_root)
        new_rel = Path(*[normalize_name(p) for p in rel.parts]) if rel.parts else Path(".")
        dst_dir = dst_root / new_rel

        # Two different source folders mapping to the same destination.
        if dst_dir in dst_owner and dst_owner[dst_dir] != current_path:
            folder_collisions += 1
            logger.warning(
                "Folder collision: '%s' and '%s' both map to '%s'.",
                dst_owner[dst_dir].relative_to(src_root), rel, new_rel,
            )
        dst_owner[dst_dir] = current_path

        if rel.parts and new_rel != rel:
            dir_renames += 1
            logger.info("DIR   %s   ->   %s", rel, new_rel)

        if apply:
            dst_dir.mkdir(parents=True, exist_ok=True)

        for fname in filenames:
            src_file = current_path / fname
            dst_file = dst_dir / fname
            if dst_file.exists():
                file_collisions += 1
                logger.warning("File already at destination, skipping: %s", dst_file)
                continue
            files_planned += 1
            if apply:
                if link:
                    try:
                        os.link(src_file, dst_file)
                    except OSError:
                        shutil.copy2(src_file, dst_file)
                else:
                    shutil.copy2(src_file, dst_file)

    mode = "APPLIED" if apply else "DRY-RUN (nothing written)"
    logger.info(
        "%s: %d folder renames, %d files %s, %d folder collisions, %d file collisions.",
        mode, dir_renames, files_planned,
        ("copied" if apply else "to copy"), folder_collisions, file_collisions,
    )
    return 0


def rename_inplace(root: Path, *, apply: bool) -> int:
    """Rename folders IN PLACE, inside the real dataset (no copy).

    Renames deepest-first so renaming a parent never invalidates a child
    path. Protected/generated names are left alone (via normalize_name).
    If a target name already exists, it is skipped (never overwritten).
    """
    root = Path(root)
    if not root.exists():
        logger.error("Root does not exist: %s", root)
        return 2

    all_dirs = [Path(dp) for dp, _subdirs, _files in os.walk(root)]
    renames = 0
    collisions = 0

    # Deepest paths first.
    for folder in sorted(all_dirs, key=lambda p: len(p.parts), reverse=True):
        if folder == root:
            continue
        new_name = normalize_name(folder.name)
        if new_name == folder.name:
            continue
        target = folder.parent / new_name
        if target.exists():
            collisions += 1
            logger.warning(
                "Collision: '%s' -> '%s' already exists (skipped).",
                folder.relative_to(root), new_name,
            )
            continue
        renames += 1
        logger.info("DIR   %s   ->   %s", folder.relative_to(root), new_name)
        if apply:
            folder.rename(target)

    mode = "APPLIED" if apply else "DRY-RUN (nothing written)"
    logger.info("%s: %d folder renames, %d collisions.", mode, renames, collisions)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="rename_folders.py",
        description="Copy the dataset into a new root with folders renamed.",
    )
    parser.add_argument("--input", type=Path, default=None,
                        help="source dataset root (default: config.INPUT_ROOT).")
    parser.add_argument("--output", type=Path, required=True,
                        help="destination root for the renamed copy.")
    parser.add_argument("--apply", action="store_true",
                        help="actually write the copy (default is dry-run).")
    parser.add_argument("--link", action="store_true",
                        help="hardlink files instead of copying (fast, no extra disk).")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging.")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    src_root = Path(args.input or config.INPUT_ROOT)
    dst_root = args.output.resolve()

    if dst_root == src_root.resolve() or src_root.resolve() in dst_root.parents:
        logger.error("Output must be outside the source dataset. Got %s", dst_root)
        return 2

    return run(src_root, dst_root, apply=args.apply, link=args.link)


if __name__ == "__main__":
    sys.exit(main())
