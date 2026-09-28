"""
============================================================
rename_map.py
THE ONE FILE YOU EDIT  —  all names live here
============================================================

Single source of truth for every name in the project:
folders, styles, features, and feature types. Both the rename tools AND
config.py read from this file, so you edit here and nowhere else.

Matches the uploaded tree:

    category/                         <- ROOT (not renamed)
    ├── Jewelry                       <- (1) CATEGORY
    │   ├── multiple_ Jewelry         <- (4) MULTI_SUBCATEGORY (holds Iconic/Natural)
    │   └── Rings                     <- (3) SUBCATEGORY
    │       ├── Item-1                <- (5) ITEM
    │       │   ├── Busy / Clear /    <- (6) PROFILE (source)
    │       │   │   Fake / Multiple /
    │       │   │   Similar / Unusual
    │       │   │   └── Iconic/Natural<- (7) STYLE
    │       └── Multiple_rings        <- item-level irregular
    └── Multiple categories           <- (2) MULTI_CATEGORY

HOW TO EDIT
-----------
Folder maps are  "existing name" : "new name"  -> change the RIGHT side.
Lists (STYLE / FEATURES) and FEATURE_TYPES -> edit the entries directly.
After editing:  rename job -> `python rename.py --output ... --apply`
                generate    -> `python run.py ...`
"""

from __future__ import annotations

import os
import re

# ==========================================================
# (1) CATEGORY   — tree level 1 (e.g. "Jewelry")
# ==========================================================
CATEGORY = {
    "Jewelry": "Jewelry",                 # <-- here edit CATEGORY name
    # "Watches": "Watches",
}

# ==========================================================
# (2) MULTI_CATEGORY — irregular top-level folder (holds Iconic/Natural)
# ==========================================================
MULTI_CATEGORY = {
    "Multiple categories": "multiple_categories",  # <-- here edit MULTI-CATEGORY name
}

# ==========================================================
# (3) SUBCATEGORY   — tree level 2 (e.g. "Rings")
# ==========================================================
SUBCATEGORY = {
    "Rings": "Rings",                     # <-- here edit SUBCATEGORY name
}

# ==========================================================
# (4) MULTI_SUBCATEGORY — irregular subcategory-level folders
# ==========================================================
MULTI_SUBCATEGORY = {
    "multiple_ Jewelry": "multiple_jewelry",   # <-- here edit MULTI-SUBCATEGORY name
    "Multiple_rings": "multiple_rings",        # <-- item-level irregular
}

# ==========================================================
# (5) ITEM — AUTO-NUMBERED. Edit the 4 settings below; don't touch ITEM.
#     Existing item folders (Item-1, Item-10, Item-201 ...) are found,
#     sorted, and renumbered from ITEM_START.
#
#     Two common setups:
#       * names with a prefix:  ITEM_PREFIX = "Item-"  ->  Item-1, Item-2, ...
#       * plain numbers only:   ITEM_PREFIX = ""       ->  1, 2, 3, ...
#       * your own name:        ITEM_PREFIX = "ring_"  ->  ring_1, ring_2, ...
# ==========================================================
ITEM_AUTONUMBER   = False      # <-- False = keep item names as-is (old version); True = renumber
ITEM_PREFIX       = "Item-"    # <-- output prefix ("" for numbers only, "ring_" etc.)
ITEM_START        = 1          # <-- first number
ITEM_SORT_KEY     = "natural"  # <-- "natural" (Item-2 before Item-10) or "alpha"
ITEM_MATCH_PREFIX = "Item-"    # <-- how EXISTING item folders are recognized

ITEM: dict[str, str] = {}      # leave empty — auto-filled by autonumber_items()


def _natural_key(name: str):
    """Human sort key so 'Item-2' comes before 'Item-10'."""
    key = []
    for part in re.split(r"(\d+)", name):
        if part.isdigit():
            key.append((1, int(part)))    # numbers sort by value
        else:
            key.append((0, part.lower()))  # text sorts alphabetically
    return key


def build_item_map(item_names) -> dict[str, str]:
    """Return {old_item_name: new_name} numbered ITEM_START..N in sorted order."""
    unique = set(item_names)
    if ITEM_SORT_KEY == "natural":
        ordered = sorted(unique, key=_natural_key)
    else:
        ordered = sorted(unique)
    return {
        old: f"{ITEM_PREFIX}{number}"
        for number, old in enumerate(ordered, start=ITEM_START)
    }


def set_items(item_names) -> dict[str, str]:
    """Fill ITEM from a list of existing item names and refresh the resolver."""
    ITEM.clear()
    ITEM.update(build_item_map(item_names))
    global _MERGED, _MERGED_WS
    _MERGED = _build_merged()      # rebuild so resolve() sees the new item names
    _MERGED_WS = {_collapse_ws(k): v for k, v in _MERGED.items()}
    return ITEM


def autonumber_items(root) -> dict[str, str]:
    """Scan a dataset root for item folders and auto-number them."""
    if not ITEM_AUTONUMBER:
        return ITEM
    names = set()
    prefix = ITEM_MATCH_PREFIX.lower()
    for _dirpath, dirnames, _files in os.walk(root):
        for d in dirnames:
            if d.lower().startswith(prefix) or d.isdigit():
                names.add(d)
    return set_items(names)

# ==========================================================
# (6) PROFILE / SOURCE — tree level 4 (the 6 profile folders)
# ==========================================================
PROFILE = {
    "Cluttered Scene  Busy Background": "Busy",     # <-- here edit PROFILE name
    "Clear_Object": "Clear",                         # <-- here edit PROFILE name
    "Fake Object  Toy  Replica": "Fake",             # <-- here edit PROFILE name
    "Multiple": "Multiple",                          # <-- here edit PROFILE name
    "Similar Category  Look-alike": "Similar",       # <-- here edit PROFILE name
    "Unusual Angle  Rotated": "Unusual",             # <-- here edit PROFILE name
}

# ==========================================================
# (7) STYLE — the fixed style folders. These are what the framework
#     looks for, so changing them means your folders MUST use the new
#     names. Normally leave as Iconic / Natural.
# ==========================================================
STYLE = [
    "Iconic",                             # <-- here edit STYLE name
    "Natural",                            # <-- here edit STYLE name
]

# Any of these spellings/cases found on disk are RENAMED to the canonical
# style on the right (Icon -> Iconic, natural -> Natural, etc.).
# Add more variants here if your data has them.
STYLE_ALIASES = {
    "icon":    "Iconic",
    "iconic":  "Iconic",
    "n":       "Natural",
    "natural": "Natural",
}

# ==========================================================
# (8) FEATURES — the generated features (up to 12). This is the ONE list;
#     config.py and run.py read it. To add a feature you also add its
#     file in features/ and register it in run.py.
# ==========================================================
FEATURES = [
    "blurry",                             # <-- here edit FEATURE name (1)
    "low_resolution",                     # <-- here edit FEATURE name (2)
    "low_light",                          # <-- here edit FEATURE name (3)
    "overexposed",                        # <-- here edit FEATURE name (4)
    "noise",                              # <-- here edit FEATURE name (5)
    "compression",                        # <-- here edit FEATURE name (6)
    # "sharpen",                          # <-- add feature (7) ... up to 12
]

# ==========================================================
# (9) FEATURE TYPES — the variant names each feature produces.
#     Edit any list to change/add a type; config.py reads these.
# ==========================================================
FEATURE_TYPES = {
    "blurry": [                           # <-- here edit blurry TYPES
        "gaussian", "box", "stack", "motion",
        "radial", "heavy_radial", "soften",
    ],
    "low_resolution": [                   # <-- here edit low_resolution TYPES
         "128x128", "224x224",
        "512x512", "1024x1024", "2048x2048",
    ],
    "low_light": [                        # <-- here edit low_light TYPES
        "mild", "moderate", "severe",
    ],
    "overexposed": [                      # <-- here edit overexposed TYPES
        "mild", "moderate", "severe",
    ],
    "noise": [                            # <-- here edit noise TYPES
        "gaussian", "salt_pepper", "speckle", "poisson",
    ],
    "compression": [                      # <-- here edit compression TYPES
        "q40", "q20", "q10",
    ],
}

# ==========================================================
# PROTECTED — never renamed during folder renaming (auto from above).
# ==========================================================
PROTECTED = set(STYLE) | set(FEATURES)

# ==========================================================
# AUTOMATIC RULES — applied to names not listed in any folder map.
# ==========================================================
REPLACE_WHITESPACE_WITH = "_"   # <-- spaces -> this ("_"); None to disable
LOWERCASE = False               # <-- True to lower-case unmapped names
COLLAPSE_REPEATS = True         # <-- "a__b" -> "a_b"
STRIP_EDGES = True              # <-- trim leading/trailing "_" and spaces

# ==========================================================
# RESOLVER — merges the folder maps; you rarely edit below here.
# ==========================================================
_FOLDER_MAPS = [
    MULTI_CATEGORY, MULTI_SUBCATEGORY,    # specific irregular names first
    CATEGORY, SUBCATEGORY, ITEM, PROFILE,
]


def _build_merged() -> dict[str, str]:
    """Flatten the folder maps into one {old: new} lookup."""
    merged: dict[str, str] = {}
    for level_map in _FOLDER_MAPS:
        for old, new in level_map.items():
            merged.setdefault(old, new)
    return merged


def _collapse_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


_MERGED = _build_merged()
# Same map keyed by single-spaced names, so "A  B" (2 spaces) and "A B"
# (1 space) both resolve — folder names often have inconsistent spacing.
_MERGED_WS = {_collapse_ws(k): v for k, v in _MERGED.items()}


def resolve(name: str) -> str:
    """Return the new name for one folder/segment using the schema above."""
    if name in PROTECTED:                 # 1) never touch style / feature names
        return name
    if name in _MERGED:                   # 2) exact match in a folder map?
        return _MERGED[name]
    ws = _collapse_ws(name)               # 3) whitespace-tolerant match
    if ws in _MERGED_WS:
        return _MERGED_WS[ws]
    alias = STYLE_ALIASES.get(name.lower())  # 4) style spelling -> canonical
    if alias is not None:                    #    (Icon -> Iconic, natural -> Natural)
        return alias
    new = name                            # 5) otherwise apply the rules:
    if REPLACE_WHITESPACE_WITH is not None:
        new = re.sub(r"\s+", REPLACE_WHITESPACE_WITH, new)
    if LOWERCASE:
        new = new.lower()
    if COLLAPSE_REPEATS:
        new = re.sub(r"__+", "_", new)
    if STRIP_EDGES:
        new = new.strip("_ ")
    return new or name


def normalize_name(name: str) -> str:
    """Alias kept so rename_folders / rename_images keep working."""
    return resolve(name)
