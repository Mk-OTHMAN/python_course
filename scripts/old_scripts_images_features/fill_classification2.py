"""
fill_classification.py  (v3 — flag list corrected: "natural")
================================================================================
Walks an image dataset, reads each image's filename (the "key"), parses it into
its classification fields, and fills 6 columns in the "Classification" sheet of
an Excel workbook — leaving every other column and any formatting untouched.

FILENAME CONVENTION
--------------------------------------------------------------------------------
    Electronics_smartphone_Overexposed_icon_backlight_bloom_1.jpg
    └────┬────┘ └───┬────┘ └────┬─────┘ └┬─┘ └──────┬──────┘ └┬┘
     category   subcategory   feature   flag    feature_type  number

  - ID            = the FULL filename (with extension), used as the key.
  - G.T Category   = first token (or a known multi-word category, see config).
  - G.T Subcategory = the single token right after the category.
  - Feature        = everything between the subcategory and the flag (multi-word OK).
  - Special Flag    = one of the 4 known flags (the anchor that makes this reliable).
  - Feature_type    = everything between the flag and the trailing number (multi-word OK).

The flag is the ANCHOR — so it MUST list every flag your filenames actually use.
A missing flag (like "natural") causes those rows to be skipped entirely.

DEPENDENCY:  pip install openpyxl
================================================================================
"""

import os
import re
from openpyxl import load_workbook


# =============================================================================
#  1) CONFIG  —  the only things you normally need to touch
# =============================================================================

# Root folder of the dataset. The script walks EVERY subfolder under this.
BASE_PATH = "/home/mk/project/dataset/AI"

# The workbook and the sheet inside it that we fill.
WORKBOOK_PATH = "/home/mk/Desktop/QA_Check_list.xlsx"
SHEET_NAME = "Classification"

# Where to save the result. Keep it separate so the original is never clobbered.
OUTPUT_PATH = "/home/mk/project/classification_filled.xlsx"

# The 6 target column HEADERS, exactly as written in your sheet's header row.
# (Matching is case/space-insensitive, so minor spacing differences are fine.)
COL_ID           = "ID"
COL_CATEGORY     = "G.T Category"
COL_SUBCATEGORY  = "G.T Subcategory"
COL_FEATURE      = "Feature"
COL_FLAG         = "Special Flag"
COL_FEATURE_TYPE = "Feature_type"

# ✏️ FIX — the closed set of Special Flags used as the parsing ANCHOR.
# The real flags are: natural, multiple_object, irrelevant, icon.
# ("natural" replaced the old "clear" — that's why natural images were skipped.)
# Write them in their FILENAME form (spaces become underscores).
SPECIAL_FLAGS = ["natural", "multiple_object", "irrelevant", "icon"]

# OPTIONAL — list any MULTI-WORD categories here so they aren't split.
# Leave empty if every category is a single word (Electronics, Books, ...).
# Example: ["Clothing_Accessories", "Home_Kitchen"]
KNOWN_CATEGORIES = []

# Which file types count as images.
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".web","avif")

# Row number (1-based) that holds the column titles.
HEADER_ROW = 1

# Keep the file extension in the ID cell? Your example ID includes ".jpg".
KEEP_EXTENSION_IN_ID = True

# Skip images whose ID is already present in the sheet (lets you re-run safely).
SKIP_DUPLICATES = True


# =============================================================================
#  2) PARSE ONE FILENAME INTO THE 5 CLASSIFICATION FIELDS
# =============================================================================

def _match_known(tokens, start, known_list):
    """If any entry of `known_list` matches the tokens starting at index `start`,
    return (end_index, value). Longest candidates are tried first so a 2-word
    value like 'multiple_object' wins over a 1-word one. Returns None if no match."""
    candidates = sorted((k.split("_") for k in known_list), key=len, reverse=True)
    for toks in candidates:
        k = len(toks)
        if tokens[start:start + k] == toks:
            return start + k, "_".join(toks)
    return None


def parse_filename(filename):
    """Parse a filename into the 5 fields using the Special Flag as the anchor.
    Returns (fields_dict, None) on success, or (None, reason) on failure."""
    stem, _ext = os.path.splitext(filename)        # drop ".jpg" for parsing
    tokens = stem.split("_")

    # Need at least: category, subcategory, feature, flag, feature_type, number
    if len(tokens) < 2:
        print(f"_ext == {_ext} , length token = {tokens}")
        return None, "fewer than 6 parts"

    # ----- category: a known multi-word one if configured, else the 1st token -----
    cat_match = _match_known(tokens, 0, KNOWN_CATEGORIES)
    if cat_match:
        cat_end, category = cat_match
    else:
        category, cat_end = tokens[0], 1

    # ----- subcategory: the single token right after the category -----
    subcategory = tokens[cat_end]
    sub_end = cat_end + 1

    # ----- find the Special Flag (the anchor). It sits before the number. -----
    flag_info = None
    for i in range(sub_end, len(tokens) - 1):
        m = _match_known(tokens, i, SPECIAL_FLAGS)
        if m:
            flag_end, flag_value = m
            flag_info = (i, flag_end, flag_value)
            break
    if flag_info is None:
        return None, "no known Special Flag found in name"
    flag_start, flag_end, flag = flag_info

    # ----- feature = everything between subcategory and the flag (multi-word OK) -----
    feature = "_".join(tokens[sub_end:flag_start])
    if not feature:
        return None, "no feature between subcategory and flag"

    # ----- feature_type = everything between the flag and the number (multi-word OK) -----
    feature_type = "_".join(tokens[flag_end:-1])

    return {
        "category":     category,
        "subcategory":  subcategory,
        "feature":      feature,
        "flag":         flag,
        "feature_type": feature_type,
    }, None


# =============================================================================
#  3) MATCH THE 6 TARGET HEADERS TO THEIR COLUMN NUMBERS
# =============================================================================

def _norm(text):
    """Normalise a header for tolerant comparison (trim + lower + single spaces)."""
    return re.sub(r"\s+", " ", str(text).strip().lower())

def map_headers(sheet, header_row, wanted_headers):
    """Return {wanted_header: column_index} by scanning the header row.
    Raises a clear error listing what was found if any header is missing."""
    found = {}
    for col in range(1, sheet.max_column + 1):
        value = sheet.cell(row=header_row, column=col).value
        if value is not None:
            found[_norm(value)] = col

    mapping, missing = {}, []
    for header in wanted_headers:
        col = found.get(_norm(header))
        if col is None:
            missing.append(header)
        else:
            mapping[header] = col

    if missing:
        print("❌ These expected headers were not found in the sheet:")
        for h in missing:
            print(f"     - {h}")
        print("   Headers that DO exist on row", header_row, ":")
        for col in range(1, sheet.max_column + 1):
            v = sheet.cell(row=header_row, column=col).value
            if v is not None:
                print(f"     - {v!r}")
        raise SystemExit(1)

    return mapping


# =============================================================================
#  4) COLLECT EVERY IMAGE UNDER BASE_PATH (recursively)
# =============================================================================

def collect_images(base_path):
    """Walk base_path and return a sorted list of image filenames found
    anywhere in its subtree. Sorting keeps the output order stable."""
    if not os.path.isdir(base_path):
        print(f"❌ BASE_PATH does not exist:\n   {base_path}")
        raise SystemExit(1)

    images = []
    for root, _dirs, files in os.walk(base_path):
        for name in files:
            if name.lower().endswith(IMAGE_EXTS):
                images.append(name)
    return sorted(images)


# =============================================================================
#  5) MAIN
# =============================================================================

def main():
    # --- open workbook + sheet ---
    wb = load_workbook(WORKBOOK_PATH)
    if SHEET_NAME not in wb.sheetnames:
        print(f"❌ Sheet '{SHEET_NAME}' not found. Available sheets:")
        for s in wb.sheetnames:
            print(f"     - {s}")
        raise SystemExit(1)
    sheet = wb[SHEET_NAME]

    # --- find the 6 columns by header name ---
    cols = map_headers(
        sheet, HEADER_ROW,
        [COL_ID, COL_CATEGORY, COL_SUBCATEGORY, COL_FEATURE, COL_FLAG, COL_FEATURE_TYPE],
    )

    # --- remember IDs already in the sheet, so re-runs don't duplicate rows ---
    existing_ids = set()
    if SKIP_DUPLICATES:
        for row in range(HEADER_ROW + 1, sheet.max_row + 1):
            v = sheet.cell(row=row, column=cols[COL_ID]).value
            if v is not None:
                existing_ids.add(str(v))

    # --- gather images ---
    images = collect_images(BASE_PATH)
    print(f"Found {len(images)} image(s) under {BASE_PATH}")

    # --- write one row per image ---
    next_row = sheet.max_row + 1          # append after whatever is already there
    written, skipped_dup, skipped_bad = 0, 0, []

    for filename in images:
        # print(f"filename ============ {filename}")
        
        image_id = filename if KEEP_EXTENSION_IN_ID else os.path.splitext(filename)[0]

        if SKIP_DUPLICATES and image_id in existing_ids:
            print(f"SKIP_DUPLICATES = {image_id}")
            skipped_dup += 1
            continue

        fields, reason = parse_filename(filename)
        if fields is None:
            print(f"image ============ {filename}")
            skipped_bad.append((filename, reason))   # doesn't fit the convention
            continue

        sheet.cell(row=next_row, column=cols[COL_ID]).value           = image_id
        sheet.cell(row=next_row, column=cols[COL_CATEGORY]).value     = fields["category"]
        sheet.cell(row=next_row, column=cols[COL_SUBCATEGORY]).value  = fields["subcategory"]
        sheet.cell(row=next_row, column=cols[COL_FEATURE]).value      = fields["feature"]
        sheet.cell(row=next_row, column=cols[COL_FLAG]).value         = fields["flag"]
        sheet.cell(row=next_row, column=cols[COL_FEATURE_TYPE]).value = fields["feature_type"]

        existing_ids.add(image_id)
        next_row += 1
        written += 1

    # --- save ---
    wb.save(OUTPUT_PATH)

    # --- report ---
    print("\n--- Summary ---")
    print(f"  Rows written : {written}")
    print(f"  Skipped (already in sheet) : {skipped_dup}")
    print(f"  Skipped (name didn't fit convention) : {len(skipped_bad)}")
    print(f"  image id : {image_id}")
    for name, reason in skipped_bad[:20]:
        print(f"     - {name}   ->  {reason}")
    if len(skipped_bad) > 20:
        print(f"     ... and {len(skipped_bad) - 20} more")
    print(f"\nDONE ✅ Saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()