"""
============================================================
config.py
Dataset Feature Framework — Central Configuration
============================================================

This is the single source of truth for the framework.

No other module hardcodes paths, folder names, or extensions.
Everything imports from here, so scaling to new categories,
subcategories, items, sources, or features means editing THIS
file only — never the traversal or feature code.

Design decisions encoded here (confirmed with the dataset owner):

  Q1  Image counters restart per source folder, so the source
      label MUST be preserved in generated filenames to avoid
      collisions when sources merge. (Naming lives in image_utils.py;
      only the separator is defined here.)

  Q2  A style folder (Iconic/Natural) is fed by a "source" when its
      holder sits directly under an ``Item-`` folder. Otherwise the
      holder IS the item unit (the irregular ``multiple_*`` /
      ``Multiple*`` folders). Only the ``Item-`` prefix is needed to
      tell them apart — source names are never inspected.

  Q3  If OUTPUT_ROOT is None, features are written in place inside the
      dataset. If OUTPUT_ROOT is set, the full
      category/subcategory/item/style path is mirrored under it and the
      source dataset is left untouched.

  Q4  Existing output images are skipped (safe, cheap re-runs).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

# All NAMES (folders, styles, features, feature types) live in rename_map.py,
# the single file you edit. config.py reads them from there.
import rename_map as schema

# ============================================================
# DATASET PATHS
# ============================================================
directory="/home/mk/Asga_projects/dataset/AI/v3"#! Set this to the path of the dataset root folder 👈️
# Root of the original dataset (the folder literally named "category").
INPUT_ROOT: Path = Path(directory)

# Q3 — Output destination.
#   None  -> write features in place, inside the dataset.
#   Path  -> mirror the relative category/.../style path under this
#            root, leaving INPUT_ROOT untouched.
OUTPUT_ROOT: Optional[Path] = None


# ============================================================
# IMAGE EXTENSIONS
# ============================================================

# Only files with these suffixes are treated as images.
# Compared in lowercase, so ".JPG" and ".jpg" both match.
IMAGE_EXTENSIONS: frozenset[str] = frozenset({
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".webp",
    ".tif",
    ".tiff",
    ".avif",
})


# ============================================================
# STYLE (LEAF) FOLDERS
# ============================================================

# The ONLY fixed folder names in the whole dataset (from rename_map.STYLE).
# A folder with one of these names holds image files directly and is
# where generated features are grouped.
LEAF_FOLDERS: frozenset[str] = frozenset(schema.STYLE)


# ============================================================
# ITEM CLASSIFICATION (Q2)
# ============================================================

# A style folder is fed by a real "source" when its holder lives
# directly under an item folder whose name starts with one of these
# prefixes (matched case-insensitively). If the holder's parent does
# NOT match, the holder is treated as its own item unit — which
# automatically and correctly handles the irregular folders
# (multiple_ Jewelry, Multiple_rings, Multiple categories) WITHOUT
# needing to enumerate their exact spellings.
#
# Note: this deliberately does NOT include "Multiple", because
# "Item-*/Multiple/" is a genuine SOURCE folder, not an item unit.
ITEM_PREFIXES: tuple[str, ...] = (
    "Item-",
)


# ============================================================
# FEATURE OUTPUT PLACEMENT
# ============================================================
# Where generated features are written:
#   True (default)  -> MERGED at the item level (all profiles together),
#                      as sibling of the profile folders:
#                      <Item>/<style>/<feature>/<variant>/
#                      e.g. Item-1/Iconic/blurry/box/  <- Clear+Busy+Fake+...
#                           Item-1/Natural/blurry/box/ <- Clear+Busy+Fake+...
#   False           -> inside EACH profile's own style folder (no merge):
#                      <Item>/<Profile>/<style>/<feature>/<variant>/
MERGE_PROFILES: bool = True

# When MERGE_PROFILES is True, should the feature nest inside the style
# folder, or sit directly under the item?
#   True  -> <Item>/<style>/<feature>/<variant>/   (Item-1/Natural/blurry/box/)
#   False -> <Item>/<feature>/<variant>/           (Item-1/blurry/box/)
# With False the style folder is dropped, so the style is added into the
# FILENAME instead (..._Clear_Natural_blurry_box_1.webp) to keep Iconic and
# Natural outputs from colliding.
NEST_UNDER_STYLE: bool = False


# ============================================================
# GENERATED FEATURE FOLDERS (skip set)
# ============================================================

# Folders produced by the framework (from rename_map.FEATURES). Traversal
# never descends into these, so generated data is never re-used as input.
GENERATED_FOLDERS: frozenset[str] = frozenset(schema.FEATURES)


# ============================================================
# ACTIVE FEATURES
# ============================================================

# Features currently available to run (from rename_map.FEATURES).
FEATURES: frozenset[str] = frozenset(schema.FEATURES)


# ============================================================
# BLUR VARIANTS
# ============================================================

# Variant sub-folders per feature come from rename_map.FEATURE_TYPES.
BLUR_TYPES: tuple[str, ...] = tuple(schema.FEATURE_TYPES.get("blurry", ()))


# ============================================================
# LOW-RESOLUTION VARIANTS
# ============================================================

# Absolute target resolutions (WxH). Each image is resized to exactly
# this size, so the output file has these pixel dimensions. Edit freely;
# labels are parsed as "<width>x<height>" (a single number means square).
LOW_RESOLUTION_TYPES: tuple[str, ...] = tuple(schema.FEATURE_TYPES.get("low_resolution", ()))


# ============================================================
# LOW-LIGHT VARIANTS
# ============================================================

LOW_LIGHT_TYPES: tuple[str, ...] = tuple(schema.FEATURE_TYPES.get("low_light", ()))


# ============================================================
# OVEREXPOSED VARIANTS
# ============================================================

OVEREXPOSED_TYPES: tuple[str, ...] = tuple(schema.FEATURE_TYPES.get("overexposed", ()))


# ============================================================
# NOISE VARIANTS
# ============================================================

NOISE_TYPES: tuple[str, ...] = tuple(schema.FEATURE_TYPES.get("noise", ()))


# ============================================================
# COMPRESSION VARIANTS
# ============================================================

# The number in each label is the JPEG quality (lower = more artifacts).
COMPRESSION_TYPES: tuple[str, ...] = tuple(schema.FEATURE_TYPES.get("compression", ()))


# ============================================================
# BEHAVIOUR FLAGS
# ============================================================

# Q4 — Skip an output image if it already exists on disk.
SKIP_EXISTING: bool = True

# Separator used to join name segments in generated filenames (Q1).
NAME_SEPARATOR: str = "_"

# JPEG/WebP save quality for generated images.
SAVE_QUALITY: int = 95


# ============================================================
# GENERATED FILENAME LAYOUT (Q1)  —  EDIT HERE
# ============================================================
#
# This is the ONE place to change how generated images are named.
# ``FEATURE_NAME_KEYS`` is the ordered list of segments that make up the
# name. The image counter and the original file extension are always
# appended last, so you never list them here.
#
# Valid keys:
#   category, subcategory, item, source, style, feature, variant
#
# Rules applied automatically when building the name:
#   * empty segments are dropped (e.g. no subcategory for a
#     category-level unit),
#   * consecutive duplicate segments are collapsed (so irregular units
#     where item == source are not repeated).
#
# Examples with the default layout below (feature="blurry",
# variant="gaussian"):
#   Jewelry_Rings_Item-1_Clear_blurry_gaussian_1.webp
#   Jewelry_Rings_Multiple_rings_blurry_gaussian_23.jpg
#
# Want the style back in the name? Add "style". Want to drop the source?
# Remove "source" (only safe if counters are globally unique per item).
FEATURE_NAME_KEYS: tuple[str, ...] = (
    "category",
    "subcategory",
    "item",
    # "source",
    "feature",
    "variant",
)

# When True (default), the LOCATION part of a generated name (every folder
# from the dataset root down to and including the item) is taken from the
# actual directory path, so the name follows the directory sequence exactly
# and NO level is ever dropped — including extra levels the fixed
# category/subcategory/item fields cannot hold, e.g. a sub-subcategory:
#     category/Bags/Prayer_beads/Item-1  ->  category_Bags_Prayer_beads_Item-1_...
# The source/profile and style folders are trimmed off the path (style is
# still added separately via the "style" key / NEST_UNDER_STYLE), and each
# path segment is passed through the rename schema so names stay canonical.
# Set to False to restore the old behaviour, which builds the location from
# only the category/subcategory/item fields and silently drops any directory
# sitting between the subcategory and the item.
NAME_FROM_PATH: bool = True

# Replace runs of whitespace inside a segment with NAME_SEPARATOR and
# collapse repeated separators, for clean, filesystem-safe names.
# Set to False to preserve original spacing verbatim.
NAME_NORMALIZE_WHITESPACE: bool = True

# Naming mode for generated images:
#   "coded"     -> <location_code>_<feature>_<type>_<static_id>.<ext>, where
#                  location_code (e.g. L00042) and static_id (a global id per
#                  original image) are decoded via the location map.
#   "traceable" -> <original stem>__<feature>_<variant>.<ext>
#   "default" (OLD VERSION) -> readable, e.g.
#                  Jewelry_Rings_Item-1_Clear_blurry_box_1.webp
NAMING_MODE: str = "default"

# Separator between the origin part and the feature part in traceable names.
TRACE_SEPARATOR: str = "__"

# ------------------------------------------------------------
# CODED NAMING — location map
# ------------------------------------------------------------
# The map file that decodes location codes and static ids. Build it with
# `python build_location_map.py` before generating in "coded" mode.
LOCATION_MAP_PATH: Path = Path("location_map.json")

# Code shapes: L00042 (prefix + width) and static id 000432 (width).
LOCATION_CODE_PREFIX: str = "L"
LOCATION_CODE_WIDTH: int = 5
STATIC_ID_WIDTH: int = 6


# ------------------------------------------------------------
# NOTE: all folder/image NAMES (categories, subcategories, items,
# profiles, styles, features) live in rename_map.py — that is the single
# file you edit for renaming. This config.py no longer holds a rename
# schema, so edit rename_map.py (its PROFILE, CATEGORY, ... maps) instead.
# ------------------------------------------------------------
