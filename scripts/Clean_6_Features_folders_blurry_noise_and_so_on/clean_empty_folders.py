#!/usr/bin/env python3
"""clean_empty_folders.py — two independent subcommands: `clean` and `manifest`."""

import os
import re
import shutil
import argparse

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp",
    ".heic", ".heif", ".jfif", ".svg", ".raw", ".cr2", ".nef", ".dng",
    ".ico", ".avif",
}

MANIFEST_EXCLUDED_FOLDERS = {
    "multiple", "fake",
    "blurry", "compression", "low_light",
    "low_resolution", "noise", "overexposed",
}

# Folders that `clean` deletes ENTIRELY (folder + all contents), regardless
# of whether they still have images. This is intentionally NARROWER than
# MANIFEST_EXCLUDED_FOLDERS above: "multiple" and "fake" are excluded from
# the manifest text but are NOT deleted from disk by `clean` - only these
# six quality-defect categories get physically removed.
CLEAN_DELETE_FOLDERS = {
    "blurry", "compression", "low_light",
    "low_resolution", "noise", "overexposed",
}


def is_image(filename):
    """True if the file's extension (case-insensitive) is an image extension."""
    return os.path.splitext(filename)[1].lower() in IMAGE_EXTENSIONS


def natural_key(name):
    """Sort key giving natural ascending order (img2 before img10)."""
    return [int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", name)]


def item_sort_key(entry):
    """Sort ascending by the Item_<number> in the entry.

    Entries with no Item_<number> sort first; entries that share an item
    number keep a natural order so their variants stay grouped together.
    """
    match = re.search(r"Item_(\d+)", entry)
    item_number = int(match.group(1)) if match else -1
    return (item_number, natural_key(entry))


def cmd_clean(root, delete, log_path):
    """
    Bottom-up cleanup with two removal rules:

    1. Any folder whose OWN NAME matches CLEAN_DELETE_FOLDERS (blurry,
       compression, low_light, low_resolution, noise, overexposed -
       case-insensitive) is deleted ENTIRELY, folder and all its
       contents, regardless of whether it has images. Its subtree is
       never descended into individually - it's removed as a whole
       unit. "multiple" and "fake" are NOT in this set and are NEVER
       deleted by this command.

    2. Any other folder is deleted only if it has no images directly
       inside it AND no surviving subfolder (i.e. every subfolder was
       itself deleted by rule 1 or rule 2).

    Returns True if `path` itself ended up deleted (or would be, in a
    dry run), False if it survives.
    """
    recorded = []

    def clean_dir(path):
        name = os.path.basename(path)
        if name.lower() in CLEAN_DELETE_FOLDERS:
            action = "DELETE (excluded folder + contents)" if delete else \
                      "WOULD DELETE (excluded folder + contents)"
            print(f"{action}: {path}")
            recorded.append(path)
            if delete:
                shutil.rmtree(path)
            return True

        try:
            entries = list(os.scandir(path))
        except FileNotFoundError:
            return False

        subdirs = [e.path for e in entries if e.is_dir(follow_symlinks=False)]
        surviving = 0
        for sub in subdirs:
            if not clean_dir(sub):
                surviving += 1

        has_image = any(is_image(e.name) for e in entries if e.is_file())
        if has_image or surviving > 0:
            return False

        action = "Deleted" if delete else "Would delete"
        print(f"{action}: {path}")
        recorded.append(path)
        if delete:
            os.rmdir(path)
        return True

    clean_dir(root)

    if log_path is not None:
        with open(log_path, "w", encoding="utf-8") as handle:
            for path in recorded:
                handle.write(path + "\n")


def cmd_manifest(root, output_path):
    entries = []
    for dirpath, dirnames, filenames in os.walk(root):
        # Skip folders matching MANIFEST_EXCLUDED_FOLDERS (and their subtrees).
        dirnames[:] = [d for d in dirnames if d.lower() not in MANIFEST_EXCLUDED_FOLDERS]
        images = [f for f in filenames if is_image(f)]
        if not images:
            continue
        for image in images:
            entries.append(os.path.splitext(image)[0])
    entries.sort(key=item_sort_key)
    with open(output_path, "w", encoding="utf-8") as handle:
        for entry in entries:
            handle.write(entry + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Clean empty folders or build an image manifest."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    clean_parser = subparsers.add_parser(
        "clean",
        help="Bottom-up: remove empty folders, and always fully remove any "
             "folder named blurry/compression/low_light/low_resolution/"
             "noise/overexposed (with all its contents). 'multiple' and "
             "'fake' are left untouched by this command.",
    )
    clean_parser.add_argument("root", help="Root folder to scan.")
    clean_parser.add_argument(
        "--delete",
        action="store_true",
        help="Actually delete folders (default is a dry run).",
    )
    clean_parser.add_argument(
        "--log",
        default=None,
        help="Write every deleted/would-delete folder path to this file.",
    )

    manifest_parser = subparsers.add_parser(
        "manifest",
        help="List image names (extension stripped), excluding Multiple/Fake "
             "folders, sorted ascending by item number.",
    )
    manifest_parser.add_argument("root", help="Root folder to scan.")
    manifest_parser.add_argument(
        "--output",
        default="images_list.txt",
        help="Destination text file (default: images_list.txt).",
    )

    args = parser.parse_args()
    if args.command == "clean":
        cmd_clean(args.root, args.delete, args.log)
    elif args.command == "manifest":
        cmd_manifest(args.root, args.output)


if __name__ == "__main__":
    main()
