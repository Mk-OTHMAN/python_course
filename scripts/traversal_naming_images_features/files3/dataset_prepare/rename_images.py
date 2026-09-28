"""
============================================================
rename_images.py
Dataset Renaming — Sequential Image Renumbering
============================================================

Renames the images inside each style folder (Iconic/Natural) to a clean,
sequential form built from the folder path + a fresh counter 1..N:

    Jewelry_Rings_Item-1_Clear_Iconic_1.webp
    Jewelry_Rings_Item-1_Clear_Iconic_2.webp
    ...
    Jewelry_Rings_Item-1_Clear_Iconic_N.webp

Any junk in the original name (e.g. "..._RRING382666_1_enlarged") is
discarded. Each folder is numbered independently, in sorted order. Folder
names come through rename_map, so image names match the (renamed) folders.

Run this AFTER folders are renamed (rename.py does that for you). It
operates in place within the given root; generated feature folders are
skipped and only original source images are touched.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

import config
from rename_map import normalize_name

logger = logging.getLogger("rename_images")

SEPARATOR = "_"
_TEMP_SUFFIX = ".__renaming_tmp__"


def _prefix_for(folder: Path, root: Path) -> str:
    """Build the clean name prefix from the folder path (each part resolved)."""
    parts = folder.relative_to(root).parts
    return SEPARATOR.join(normalize_name(p) for p in parts)


def run(root: Path, *, apply: bool, start: int = 1) -> int:
    """Renumber images 1..N inside each Iconic/Natural folder."""
    root = Path(root)
    if not root.exists():
        logger.error("Root does not exist: %s", root)
        return 2

    renamed = 0
    folders = 0

    for current, dirs, files in os.walk(root):
        # Never descend into generated output.
        dirs[:] = [d for d in dirs if d not in config.GENERATED_FOLDERS]

        folder = Path(current)
        if folder.name not in config.LEAF_FOLDERS:
            continue  # images live directly inside Iconic / Natural

        # Collect image files, sorted for a deterministic 1..N order.
        images = sorted(
            f for f in files
            if Path(f).suffix.lower() in config.IMAGE_EXTENSIONS
        )
        if not images:
            continue

        prefix = _prefix_for(folder, root)

        # Plan the new names: prefix + running number + original extension.
        plan: list[tuple[str, str]] = []
        for i, old_name in enumerate(images, start=start):
            ext = Path(old_name).suffix.lower()
            new_name = f"{prefix}{SEPARATOR}{i}{ext}"
            plan.append((old_name, new_name))

        # Skip folders that are already correct.
        if all(old == new for old, new in plan):
            continue

        folders += 1
        rel = folder.relative_to(root)
        for old_name, new_name in plan:
            if old_name != new_name:
                logger.info("IMG   %s/%s   ->   %s", rel, old_name, new_name)
                renamed += 1

        if apply:
            # Two-pass rename (via temp names) so numbering can't collide
            # with an existing file mid-way.
            temps: list[tuple[Path, str]] = []
            for old_name, new_name in plan:
                src = folder / old_name
                tmp = folder / (old_name + _TEMP_SUFFIX)
                src.rename(tmp)
                temps.append((tmp, new_name))
            for tmp, new_name in temps:
                tmp.rename(folder / new_name)

    mode = "APPLIED" if apply else "DRY-RUN (nothing written)"
    logger.info("%s: %d images renumbered across %d folders.", mode, renamed, folders)
    return 0


def rename_generated(root: Path, *, apply: bool) -> int:
    """Update GENERATED image names by applying rename_map to each token.

    Generated images live inside feature folders (blurry/…) and lost their
    source in the merge, so they can't be rebuilt from the folder path.
    Instead each filename token is passed through rename_map.resolve, so
    folder renames (category / item / profile) propagate into the names.
    Feature, variant, and counter tokens pass through unchanged.

    NOTE: this only fixes NAME tokens. If you renumbered originals, the
    generated counters won't match — regenerate with `run.py --clean` for
    guaranteed consistency.
    """
    root = Path(root)
    if not root.exists():
        logger.error("Root does not exist: %s", root)
        return 2

    renamed = 0
    for current, _dirs, files in os.walk(root):
        cur = Path(current)
        rel_parts = cur.relative_to(root).parts
        # Only touch files that live under a generated feature folder.
        if not any(p in config.GENERATED_FOLDERS for p in rel_parts):
            continue
        for fname in files:
            path = Path(fname)
            if path.suffix.lower() not in config.IMAGE_EXTENSIONS:
                continue
            new_stem = SEPARATOR.join(
                normalize_name(tok) for tok in path.stem.split(SEPARATOR)
            )
            new_name = new_stem + path.suffix.lower()
            if new_name == fname:
                continue
            target = cur / new_name
            if target.exists():
                logger.warning("Generated collision, skipped: %s", target)
                continue
            logger.info("GEN   %s/%s   ->   %s", cur.relative_to(root), fname, new_name)
            renamed += 1
            if apply:
                (cur / fname).rename(target)

    mode = "APPLIED" if apply else "DRY-RUN (nothing written)"
    logger.info("%s: %d generated images updated.", mode, renamed)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="rename_images.py",
        description="Renumber images 1..N inside each Iconic/Natural folder.",
    )
    parser.add_argument("--root", type=Path, required=True,
                        help="dataset root to renumber images within.")
    parser.add_argument("--apply", action="store_true",
                        help="actually rename (default is dry-run).")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging.")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )
    return run(args.root.resolve(), apply=args.apply)


if __name__ == "__main__":
    sys.exit(main())
