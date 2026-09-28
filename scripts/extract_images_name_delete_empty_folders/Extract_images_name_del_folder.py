#!/usr/bin/env python3
"""clean_empty_folders.py — two independent subcommands: `clean` and `manifest`."""

import os
import re
import argparse

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp",
    ".heic", ".heif", ".jfif", ".svg", ".raw", ".cr2", ".nef", ".dng",
    ".ico", ".avif",
}

EXCLUDED_FOLDERS = {
    "multiple", "fake",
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
    deleted = set()
    recorded = []
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        has_image = any(is_image(f) for f in filenames)
        has_surviving_subfolder = any(
            os.path.join(dirpath, d) not in deleted for d in dirnames
        )
        if has_image or has_surviving_subfolder:
            continue
        deleted.add(dirpath)
        recorded.append(dirpath)
        if delete:
            os.rmdir(dirpath)
            print("Deleted: " + dirpath)
        else:
            print("Would delete: " + dirpath)
    if log_path is not None:
        with open(log_path, "w", encoding="utf-8") as handle:
            for path in recorded:
                handle.write(path + "\n")


def cmd_manifest(root, output_path):
    entries = []
    for dirpath, dirnames, filenames in os.walk(root):
        # Skip folders named "Multiple" or "Fake" (and their entire subtrees).
        dirnames[:] = [d for d in dirnames if d.lower() not in EXCLUDED_FOLDERS]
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
        help="Bottom-up: remove folders with no images and no surviving subfolders.",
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
