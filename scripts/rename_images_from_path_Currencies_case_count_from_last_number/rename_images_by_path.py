#!/usr/bin/env python3
"""
Rename image files based on their folder path.
================================================

For every image file under a chosen ROOT directory, renames it (in the
SAME folder - files are never moved) to:

    <folder1>_<folder2>_..._<lastfolder>_<number><ext>

Where:
  - folder1...lastfolder = every directory from ROOT down to the file's
    parent folder, joined by "_". ROOT itself is NOT included in the
    name - it's just the starting point you choose.
  - number = the LAST number found in the ORIGINAL filename. e.g.
    "N_5.jpg" -> keeps "5" (the "N_" prefix is discarded).
  - ext = the original file extension, unchanged.

Example
-------
    Root:  /path/to/Currencies
    File:  /path/to/Currencies/Item_150/Clear/Iconic/N_5.jpg

    -> renamed to: Item_150_Clear_Iconic_5.jpg
       (still inside .../Item_150/Clear/Iconic/)

USAGE
-----
    # Dry run (default) - shows every rename WITHOUT touching any file
    python rename_images_by_path.py /path/to/root

    # Actually rename the files
    python rename_images_by_path.py /path/to/root --rename

    # Optional: write a log of every rename performed
    python rename_images_by_path.py /path/to/root --rename --log renames.log

WHERE RENAMING STARTS
----------------------
The ROOT you pass as the first argument is the anchor: only folders
BELOW it are used to build the new name. Point it at whichever level
should be "the start" of every generated name - e.g. point it at
Currencies/ to get names like Item_150_Clear_Iconic_5.jpg, or one
level higher to also include the top category folder.
"""

import argparse
import os
import re
import sys

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff",
    ".webp", ".heic", ".heif", ".jfif", ".svg", ".raw", ".cr2",
    ".nef", ".dng", ".ico", ".avif",
}

# Finds the LAST run of digits anywhere in the filename stem.
TRAILING_NUMBER_PATTERN = re.compile(r"(\d+)(?!.*\d)")


def extract_last_number(stem: str):
    """Return the last number found in the filename stem, or None if
    there isn't one."""
    match = TRAILING_NUMBER_PATTERN.search(stem)
    return match.group(1) if match else None


def build_new_name(root: str, dirpath: str, original_filename: str):
    """
    Build the new filename (WITHOUT directory) for a single image file.
    The ROOT folder's own name is ALWAYS included as the first part of
    the generated name - even though scanning starts inside it - so you
    can point --root at the exact folder you want scanned (e.g.
    "Currencies") without losing that name from the output.
    Returns (new_filename, ok, reason_if_not_ok).
    """
    stem, ext = os.path.splitext(original_filename)
    number = extract_last_number(stem)
    if number is None:
        return None, False, "no number found in filename"

    root_name = os.path.basename(os.path.normpath(root))
    rel = os.path.relpath(dirpath, root)
    inner_parts = [] if rel == "." else rel.split(os.sep)

    parts = [root_name] + inner_parts + [number]

    new_filename = "_".join(parts) + ext.lower()
    return new_filename, True, None


def rename_images(root: str, do_rename: bool, log_lines=None):
    if log_lines is None:
        log_lines = []

    renamed = 0
    skipped_no_number = 0
    skipped_collision = 0
    skipped_already_named = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()

        # Track names already used/claimed in THIS folder to avoid collisions.
        existing_names = set(filenames)

        image_files = [
            f for f in filenames
            if os.path.splitext(f)[1].lower() in IMAGE_EXTENSIONS
        ]
        image_files.sort()

        for filename in image_files:
            new_filename, ok, reason = build_new_name(root, dirpath, filename)

            if not ok:
                skipped_no_number += 1
                msg = f"SKIP (no number): {os.path.join(dirpath, filename)}"
                print(msg)
                log_lines.append(msg)
                continue

            if new_filename == filename:
                skipped_already_named += 1
                continue

            if new_filename in existing_names:
                # Avoid silently overwriting a different file that already
                # has this exact target name.
                base, ext = os.path.splitext(new_filename)
                n = 2
                candidate = f"{base}_dup{n}{ext}"
                while candidate in existing_names:
                    n += 1
                    candidate = f"{base}_dup{n}{ext}"
                skipped_collision += 1
                msg = (
                    f"COLLISION: {os.path.join(dirpath, filename)} -> "
                    f"{new_filename} already exists here; using {candidate} instead"
                )
                print(msg)
                log_lines.append(msg)
                new_filename = candidate

            old_path = os.path.join(dirpath, filename)
            new_path = os.path.join(dirpath, new_filename)

            action = "RENAME" if do_rename else "WOULD RENAME"
            msg = f"{action}: {old_path}  ->  {new_filename}"
            print(msg)
            log_lines.append(msg)

            if do_rename:
                os.rename(old_path, new_path)

            existing_names.discard(filename)
            existing_names.add(new_filename)
            renamed += 1

    return {
        "renamed": renamed,
        "skipped_no_number": skipped_no_number,
        "skipped_collision": skipped_collision,
        "skipped_already_named": skipped_already_named,
    }


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", help="Root folder to start renaming from")
    parser.add_argument(
        "--rename", action="store_true",
        help="Actually rename files. Without this flag, it's a dry run."
    )
    parser.add_argument(
        "--log", default=None,
        help="Optional path to write a log file of all actions."
    )
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"Error: {root} is not a directory.")
        sys.exit(1)

    mode = "RENAME MODE" if args.rename else "DRY RUN (no files will be renamed)"
    print(f"=== {mode} ===")
    print(f"Root: {root}\n")

    log_lines = []
    stats = rename_images(root, do_rename=args.rename, log_lines=log_lines)

    print()
    print(f"Renamed (or would rename): {stats['renamed']}")
    print(f"Skipped - no number found: {stats['skipped_no_number']}")
    print(f"Collisions resolved       : {stats['skipped_collision']}")
    print(f"Already correctly named   : {stats['skipped_already_named']}")

    if args.log:
        with open(args.log, "w", encoding="utf-8") as f:
            f.write("\n".join(log_lines))
        print(f"\nLog written to {args.log}")

    if not args.rename:
        print("\nThis was a dry run. Re-run with --rename to actually rename files.")


if __name__ == "__main__":
    main()
