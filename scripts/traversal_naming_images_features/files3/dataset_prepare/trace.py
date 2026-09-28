"""
============================================================
trace.py
Dataset Feature Framework — Reverse-Trace Generated Images
============================================================

Given a generated image name (or many), find the ORIGINAL source image it
came from, plus its feature and type.

Supports both naming modes:
  * "coded"     -> L00042_blur_gaussian_000432.webp
                   decoded via the location map (build_location_map.py).
  * "traceable" -> Jewelry_Rings_Item-1_Clear_Iconic_17__blur_gaussian.webp
                   decoded by looking the original stem up in the dataset.

Usage
-----
    python trace.py L00042_blurry_gaussian_000123.webp
    python trace.py <name1> <name2> ...
    python trace.py --file flagged.txt          # one name/path per line (CSV ok)
    python trace.py <name> --root /data/category --json
    python trace.py <name> --mode traceable     # force a mode
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

import config

logger = logging.getLogger("trace")


# ------------------------------------------------------------
# Shared: split feature + variant out of a token string
# ------------------------------------------------------------

def _resolve_feature(feature_part: str) -> tuple[str, str]:
    """Return (feature, variant); matches the longest known feature name."""
    if not feature_part:
        return "", ""
    for known in sorted(config.FEATURES, key=len, reverse=True):
        if feature_part == known or feature_part.startswith(known + config.NAME_SEPARATOR):
            return known, feature_part[len(known):].lstrip(config.NAME_SEPARATOR)
    return feature_part, ""


# ------------------------------------------------------------
# Coded mode
# ------------------------------------------------------------

def trace_coded(name: str, lmap, root: Path) -> dict:
    stem = Path(name).stem
    tokens = stem.split(config.NAME_SEPARATOR)
    code = tokens[0] if tokens else ""
    static_id = tokens[-1] if len(tokens) > 1 else ""
    feature, variant = _resolve_feature(config.NAME_SEPARATOR.join(tokens[1:-1]))

    info = lmap.decode_image(static_id)
    original_rel = info["path"] if info else None
    location_rel = lmap.decode_location(code)

    return {
        "input": Path(name).name,
        "location_code": code,
        "static_id": static_id,
        "feature": feature,
        "variant": variant,
        "location_folder": location_rel,
        "original_path": str(root / original_rel) if original_rel else None,
        "found": original_rel is not None,
    }


# ------------------------------------------------------------
# Traceable mode
# ------------------------------------------------------------

def _build_origin_index(root: Path) -> dict[str, Path]:
    index: dict[str, Path] = {}
    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in config.GENERATED_FOLDERS]
        cur = Path(current)
        if cur.name not in config.LEAF_FOLDERS:
            continue
        for fname in files:
            path = cur / fname
            if path.suffix.lower() in config.IMAGE_EXTENSIONS:
                index[path.stem] = path
    return index


def trace_traceable(name: str, index: dict[str, Path]) -> dict:
    stem = Path(name).stem
    if config.TRACE_SEPARATOR in stem:
        origin, feature_part = stem.split(config.TRACE_SEPARATOR, 1)
    else:
        origin, feature_part = stem, ""
    feature, variant = _resolve_feature(feature_part)
    original = index.get(origin)
    return {
        "input": Path(name).name,
        "origin_stem": origin,
        "feature": feature,
        "variant": variant,
        "original_path": str(original) if original else None,
        "found": original is not None,
    }


# ------------------------------------------------------------
# CLI
# ------------------------------------------------------------

def _read_names_file(path: Path) -> list[str]:
    names: list[str] = []
    for line in path.read_text().splitlines():
        line = line.strip().split(",")[0].strip()
        if line and not line.startswith("#"):
            names.append(line)
    return names


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="trace.py",
        description="Trace generated images back to their originals.",
    )
    parser.add_argument("names", nargs="*", help="generated image name(s) or path(s).")
    parser.add_argument("--file", type=Path, help="file with one name/path per line.")
    parser.add_argument("--root", type=Path, default=None,
                        help="dataset root (default: config.INPUT_ROOT).")
    parser.add_argument("--mode", choices=["coded", "traceable"], default=None,
                        help="override naming mode (default: config.NAMING_MODE).")
    parser.add_argument("--json", action="store_true", help="output JSON.")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging.")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    names = list(args.names)
    if args.file:
        names.extend(_read_names_file(args.file))
    if not names:
        parser.error("provide at least one name, or --file.")

    root = Path(args.root or config.INPUT_ROOT)
    mode = args.mode or config.NAMING_MODE

    if mode == "coded":
        from location_map import LocationMap
        map_path = Path(config.LOCATION_MAP_PATH)
        if not map_path.exists():
            logger.error("Location map not found: %s. Run build_location_map.py.", map_path)
            return 2
        lmap = LocationMap.load(map_path)
        results = [trace_coded(n, lmap, root) for n in names]
    else:
        if not root.exists():
            logger.error("Dataset root does not exist: %s", root)
            return 2
        logger.info("Indexing originals under %s ...", root)
        index = _build_origin_index(root)
        logger.info("Indexed %d original images.", len(index))
        results = [trace_traceable(n, index) for n in names]

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            if r["found"]:
                print(f"[FOUND] {r['input']}")
                print(f"        feature: {r['feature']}   type: {r['variant']}")
                if "location_code" in r:
                    print(f"        location: {r['location_code']} -> {r['location_folder']}")
                    print(f"        static id: {r['static_id']}")
                print(f"        original: {r['original_path']}")
            else:
                print(f"[MISS ] {r['input']} — could not resolve original")

    missed = sum(1 for r in results if not r["found"])
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
