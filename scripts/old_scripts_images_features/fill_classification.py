"""
fill_classification.py
================================================================================
Walks an image dataset, reads each image's filename (the "key"), parses it into
its classification fields, and fills 6 columns in the "classification" sheet of
an Excel workbook — leaving every other column and any formatting untouched.

FILENAME CONVENTION (from your example)
--------------------------------------------------------------------------------
    Electronics_smartphone_Overexposed_icon_backlight_bloom_1.jpg
    └────┬────┘ └───┬────┘ └────┬─────┘ └┬─┘ └──────┬──────┘ └┬┘
     category   subcategory   feature   flag    feature_type  number

    token[0]            -> G.T Category      = Electronics
    token[1]            -> G.T Subcategory   = smartphone
    token[2]            -> Feature           = Overexposed
    token[3]            -> Special Flag       = icon
    token[4 : -1]       -> Feature_type      = backlight_bloom   (handles multi-word)
    token[-1]           -> image number       = 1  (NOT stored, only used for ordering)

    ID column           = the FULL filename (with extension), used as the key.

NOTE: this assumes category and subcategory are each ONE underscore-free word.
Filenames that don't have at least 6 tokens are reported as "skipped" instead of
being mis-parsed.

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
BASE_PATH = "/home/mk/project/dataset/AI/Electronics"

# The workbook and the sheet inside it that we fill.
WORKBOOK_PATH = "/home/mk/Desktop/QA_Check_list.xlsx"
SHEET_NAME = "Classification"

# Where to save the result. Keep it separate so the original is never clobbered.
OUTPUT_PATH = "/home/mk/project/classification_filled.xlsx"

# The 6 target column HEADERS, exactly as written in your sheet's header row.
# (Matching is case/space-insensitive, so minor spacing differences are fine.)
COL_ID          = "ID"
COL_CATEGORY    = "G.T Category"
COL_SUBCATEGORY = "G.T Subcategory"
COL_FEATURE     = "Feature"
COL_FLAG        = "Special Flag"
COL_FEATURE_TYPE = "Feature_type"

# Which file types count as images.
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp")

# Row number (1-based) that holds the column titles.
HEADER_ROW = 1

# Keep the file extension in the ID cell? Your example ID includes ".jpg".
KEEP_EXTENSION_IN_ID = True

# Skip images whose ID is already present in the sheet (lets you re-run safely).
SKIP_DUPLICATES = True


# =============================================================================
#  2) PARSE ONE FILENAME INTO THE 5 CLASSIFICATION FIELDS
# =============================================================================

def parse_filename(filename):
    """Return a dict of the 5 fields, or None if the name doesn't fit the
    convention (fewer than 6 underscore-separated tokens before the number)."""
    stem, _ext = os.path.splitext(filename)   # drop ".jpg" for parsing
    tokens = stem.split("_")

    # Need at least: category, subcategory, feature, flag, feature_type, number
    if len(tokens) < 6:
        return None

    return {
        "category":     tokens[0],
        "subcategory":  tokens[1],
        "feature":      tokens[2],
        "flag":         tokens[3],
        "feature_type": "_".join(tokens[4:-1]),  # everything between flag and number
        # tokens[-1] is the image number — used only for ordering, not stored
    }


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

    mapping = {}
    missing = []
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
        image_id = filename if KEEP_EXTENSION_IN_ID else os.path.splitext(filename)[0]

        if SKIP_DUPLICATES and image_id in existing_ids:
            skipped_dup += 1
            continue

        fields = parse_filename(filename)
        if fields is None:
            skipped_bad.append(filename)    # doesn't fit the 6-field convention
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
    for bad in skipped_bad[:20]:
        print(f"     - {bad}")
    if len(skipped_bad) > 20:
        print(f"     ... and {len(skipped_bad) - 20} more")
    print(f"\nDONE ✅ Saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
