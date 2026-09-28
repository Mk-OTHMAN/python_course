"""
============================================================
run.py
Dataset Feature Framework — Command-Line Entry Point
============================================================

The single entry point for generating dataset features.

Usage
-----
    python run.py --list                     # show available features
    python run.py blurry                     # run one feature in place
    python run.py --all                      # run every registered feature
    python run.py blurry --output /tmp/feat  # mirror output elsewhere
    python run.py blurry --dry-run           # report only, write nothing
    python run.py blurry --overwrite         # regenerate existing outputs

Adding a new feature
--------------------
    1. Write features/<name>.py as a FeatureGenerator subclass.
    2. Add its output folder name to config.GENERATED_FOLDERS (and,
       if it should run by default, config.FEATURES).
    3. Register it in FEATURE_REGISTRY below.
That is the whole checklist — no traversal or naming code to write.
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import sys
from pathlib import Path
from typing import Type

import config
from dataset_processor import DatasetProcessor
from feature_base import FeatureGenerator
from features.blur import BlurFeature
from features.low_resolution import LowResolutionFeature
from features.low_light import LowLightFeature
from features.overexposed import OverexposedFeature
from features.noise import NoiseFeature
from features.compression import CompressionFeature

logger = logging.getLogger("run")


# ============================================================
# Feature registry — map output name -> generator class
# ============================================================

FEATURE_REGISTRY: dict[str, Type[FeatureGenerator]] = {
    "blurry": BlurFeature,
    "low_resolution": LowResolutionFeature,
    "low_light": LowLightFeature,
    "overexposed": OverexposedFeature,
    "noise": NoiseFeature,
    "compression": CompressionFeature,
}


# ============================================================
# CLI
# ============================================================

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run.py",
        description="Generate image features across the dataset.",
    )
    parser.add_argument(
        "feature", nargs="?",
        help="feature to run (see --list). Omit when using --all or --list.",
    )
    parser.add_argument(
        "--all", action="store_true",
        help="run every registered feature.",
    )
    parser.add_argument(
        "--list", action="store_true",
        help="list available features and exit.",
    )
    parser.add_argument(
        "--input", type=Path, default=None,
        help="override INPUT_ROOT for this run.",
    )
    parser.add_argument(
        "--output", type=Path, default=None,
        help="mirror generated files under this root instead of writing "
             "in place.",
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="regenerate outputs even if they already exist.",
    )
    parser.add_argument(
        "--rebuild-map", action="store_true",
        help="rebuild the location map before running (use after originals change).",
    )
    parser.add_argument(
        "--clean", action="store_true",
        help="delete existing output folders for the selected feature(s) first "
             "(use after renaming originals, so old-named outputs are removed).",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="report what would be generated without writing anything.",
    )
    parser.add_argument(
        "--stop-on-error", action="store_true",
        help="abort on the first failed image (default: skip and continue).",
    )
    parser.add_argument(
        "--only", metavar="NAME", action="append", default=[],
        help="only process these categories / subcategories / items "
             "(repeatable, or comma-separated). e.g. --only bags --only Item-5",
    )
    parser.add_argument(
        "--ignore", metavar="NAME", action="append", default=[],
        help="skip these categories / subcategories / items "
             "(repeatable, or comma-separated). e.g. --ignore Jewelry",
    )
    parser.add_argument(
        "--no-multiple", action="store_true",
        help="skip ALL 'Multiple*' cases — any Multiple category, subcategory, "
             "item, or profile (Multiple categories, multiple_jewelry, "
             "Multiple_rings, the Multiple profile, etc.).",
    )
    parser.add_argument(
        "--ignore-contains", metavar="TEXT", action="append", default=[],
        help="skip tasks whose category/subcategory/item/profile CONTAINS this "
             "text (case-insensitive, repeatable). e.g. --ignore-contains multiple",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="enable debug logging.",
    )
    return parser


def _split_names(values: list[str]) -> set[str]:
    """Accept both repeated flags and comma-separated values."""
    names: set[str] = set()
    for chunk in values:
        for part in chunk.split(","):
            part = part.strip()
            if part:
                names.add(part)
    return names


def _resolve_features(args: argparse.Namespace, parser: argparse.ArgumentParser) -> list[str]:
    """Decide which feature names to run based on the parsed arguments."""
    if args.all:
        if not FEATURE_REGISTRY:
            parser.error("no features are registered.")
        return list(FEATURE_REGISTRY)

    if not args.feature:
        parser.error("a feature name is required (or use --all / --list).")

    if args.feature not in FEATURE_REGISTRY:
        available = ", ".join(sorted(FEATURE_REGISTRY)) or "(none)"
        parser.error(
            f"unknown feature {args.feature!r}. Available: {available}."
        )
    return [args.feature]


def _print_dry_run(processor: DatasetProcessor, name: str) -> None:
    tasks, per_output = processor.summarize(name)
    print(f"\n[{name}] dry run — nothing written")
    print(f"  source images : {len(tasks)}")
    print(f"  output folders: {len(per_output)}")
    for path, count in list(per_output.items())[:10]:
        print(f"    {count:5d}  {path}")
    if len(per_output) > 10:
        print(f"    ... and {len(per_output) - 10} more")


def _ensure_location_map(processor: DatasetProcessor, rebuild: bool) -> None:
    """Keep the location map current for coded naming.

    Every run does an INCREMENTAL update: existing codes are preserved and
    only new images/folders get appended — so an added category is coded
    automatically and already-generated categories keep their codes.
    ``--rebuild-map`` forces a full fresh rebuild (reshuffles all codes).
    """
    if config.NAMING_MODE != "coded":
        return
    from location_map import LocationMap

    map_path = Path(config.LOCATION_MAP_PATH)
    existing = None
    if map_path.exists() and not rebuild:
        existing = LocationMap.load(map_path)
        logger.info("Updating location map (adding any new images) ...")
    else:
        logger.info("Building location map (naming mode 'coded') ...")

    location_map = LocationMap.build(
        processor.input_root,
        loc_prefix=config.LOCATION_CODE_PREFIX,
        loc_width=config.LOCATION_CODE_WIDTH,
        id_width=config.STATIC_ID_WIDTH,
        existing=existing,
    )
    location_map.save(map_path)
    logger.info(
        "Location map ready: %d locations, %d images -> %s",
        len(location_map.locations), len(location_map.images), map_path,
    )


def _clean_feature_outputs(root: Path, feature_name: str) -> int:
    """Delete every generated '<feature_name>' folder under root."""
    targets = []
    for dirpath, dirnames, _files in os.walk(root):
        for d in dirnames:
            if d == feature_name:
                targets.append(Path(dirpath) / d)
    for target in targets:
        shutil.rmtree(target, ignore_errors=True)
    return len(targets)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    if args.list:
        print("Available features:")
        for name in sorted(FEATURE_REGISTRY):
            print(f"  - {name}")
        return 0

    names = _resolve_features(args, parser)

    # --overwrite disables the skip-existing short-circuit for this run.
    if args.overwrite:
        config.SKIP_EXISTING = False

    include = _split_names(args.only)
    exclude = _split_names(args.ignore)
    exclude_contains = _split_names(args.ignore_contains)
    if args.no_multiple:
        exclude_contains.add("multiple")
    processor = DatasetProcessor(
        input_root=args.input, output_root=args.output,
        include=include, exclude=exclude, exclude_contains=exclude_contains,
    )
    if include:
        logger.info("Only processing: %s", ", ".join(sorted(include)))
    if exclude:
        logger.info("Ignoring: %s", ", ".join(sorted(exclude)))
    if exclude_contains:
        logger.info("Ignoring anything containing: %s", ", ".join(sorted(exclude_contains)))
    logger.info("Input : %s", processor.input_root)
    logger.info("Output: %s", processor.output_root or "(in place)")

    # Make coded naming "just work" with one command.
    if not args.dry_run:
        _ensure_location_map(processor, rebuild=args.rebuild_map)

    # Optionally wipe old (possibly stale-named) outputs before regenerating.
    if args.clean and not args.dry_run:
        for name in names:
            removed = _clean_feature_outputs(processor.input_root, name)
            logger.info("Cleaned %d existing '%s' output folder(s).", removed, name)

    totals = {"written": 0, "skipped_images": 0, "errors": 0}
    for name in names:
        feature = FEATURE_REGISTRY[name](processor=processor)

        if args.dry_run:
            _print_dry_run(processor, name)
            continue

        stats = feature.generate(continue_on_error=not args.stop_on_error)
        for key in totals:
            totals[key] += stats.get(key, 0)

    if not args.dry_run and len(names) > 1:
        print(
            f"\nAll features done: {totals['written']} variants written, "
            f"{totals['skipped_images']} images skipped, {totals['errors']} errors."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
