import os
import re
from openpyxl import load_workbook

# =============================================================================
# CONFIG
# =============================================================================

BASE_PATH = "/home/mk/project/dataset/AI"
WORKBOOK_PATH = "/home/mk/Desktop/QA_Check_list.xlsx"
SHEET_NAME = "Classification"
OUTPUT_PATH = "/home/mk/project/classification_filled.xlsx"

COL_ID = "ID"
COL_CATEGORY = "G.T Category"
COL_SUBCATEGORY = "G.T Subcategory"
COL_FEATURE = "Feature"
COL_FLAG = "Special Flag"
COL_FEATURE_TYPE = "Feature_type"

SPECIAL_FLAGS = ["natural", "multiple_object", "irrelevant", "icon"]

KNOWN_CATEGORIES = []

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".web")
HEADER_ROW = 1

KEEP_EXTENSION_IN_ID = True
SKIP_DUPLICATES = True

# =============================================================================
# HELPER FUNCTIONS (UNCHANGED)
# =============================================================================

def _match_known(tokens, start, known_list):
    candidates = sorted((k.split("_") for k in known_list), key=len, reverse=True)
    for toks in candidates:
        k = len(toks)
        if tokens[start:start + k] == toks:
            return start + k, "_".join(toks)
    return None

def parse_filename(filename):
    stem, _ = os.path.splitext(filename)
    tokens = stem.split("_")

    if len(tokens) < 2:
        return None, "too short"

    cat_match = _match_known(tokens, 0, KNOWN_CATEGORIES)
    if cat_match:
        cat_end, category = cat_match
    else:
        category, cat_end = tokens[0], 1

    subcategory = tokens[cat_end]
    sub_end = cat_end + 1

    flag_info = None
    for i in range(sub_end, len(tokens) - 1):
        m = _match_known(tokens, i, SPECIAL_FLAGS)
        if m:
            flag_end, flag_value = m
            flag_info = (i, flag_end, flag_value)
            break

    if flag_info is None:
        return None, "no flag found"

    flag_start, flag_end, flag = flag_info

    feature = "_".join(tokens[sub_end:flag_start])
    if not feature:
        return None, "no feature"

    feature_type = "_".join(tokens[flag_end:-1])

    return {
        "category": category,
        "subcategory": subcategory,
        "feature": feature,
        "flag": flag,
        "feature_type": feature_type,
    }, None

def _norm(text):
    return re.sub(r"\s+", " ", str(text).strip().lower())

def map_headers(sheet):
    found = {}
    for col in range(1, sheet.max_column + 1):
        value = sheet.cell(row=HEADER_ROW, column=col).value
        if value:
            found[_norm(value)] = col

    mapping = {
        COL_ID: found[_norm(COL_ID)],
        COL_CATEGORY: found[_norm(COL_CATEGORY)],
        COL_SUBCATEGORY: found[_norm(COL_SUBCATEGORY)],
        COL_FEATURE: found[_norm(COL_FEATURE)],
        COL_FLAG: found[_norm(COL_FLAG)],
        COL_FEATURE_TYPE: found[_norm(COL_FEATURE_TYPE)],
    }

    return mapping

# =============================================================================
# 🔥 FIXED PART ONLY (IMPORTANT)
# =============================================================================

def collect_images(base_path):
    images = []
    for root, _, files in os.walk(base_path):
        for name in files:
            if name.lower().endswith(IMAGE_EXTS):
                # ✅ FIX: store FULL PATH (not just filename)
                images.append(os.path.join(root, name))
    return sorted(images)

# =============================================================================
# MAIN
# =============================================================================

def main():

    wb = load_workbook(WORKBOOK_PATH)
    sheet = wb[SHEET_NAME]

    cols = map_headers(sheet)

    existing_ids = set()
    if SKIP_DUPLICATES:
        for row in range(HEADER_ROW + 1, sheet.max_row + 1):
            v = sheet.cell(row=row, column=cols[COL_ID]).value
            if v:
                existing_ids.add(str(v))

    images = collect_images(BASE_PATH)
    print(f"Found {len(images)} image(s) under {BASE_PATH}")

    next_row = sheet.max_row + 1
    written, skipped_dup, skipped_bad = 0, 0, []

    # ✅ FIX: use filepath instead of filename
    for filepath in images:
        filename = os.path.basename(filepath)

        image_id = filename if KEEP_EXTENSION_IN_ID else os.path.splitext(filename)[0]

        if SKIP_DUPLICATES and image_id in existing_ids:
            skipped_dup += 1
            continue

        fields, reason = parse_filename(filename)
        if fields is None:
            skipped_bad.append((filename, reason))
            continue

        sheet.cell(row=next_row, column=cols[COL_ID]).value = image_id
        sheet.cell(row=next_row, column=cols[COL_CATEGORY]).value = fields["category"]
        sheet.cell(row=next_row, column=cols[COL_SUBCATEGORY]).value = fields["subcategory"]
        sheet.cell(row=next_row, column=cols[COL_FEATURE]).value = fields["feature"]
        sheet.cell(row=next_row, column=cols[COL_FLAG]).value = fields["flag"]
        sheet.cell(row=next_row, column=cols[COL_FEATURE_TYPE]).value = fields["feature_type"]

        existing_ids.add(image_id)
        next_row += 1
        written += 1

    wb.save(OUTPUT_PATH)

    print("\n--- Summary ---")
    print(f"Rows written : {written}")
    print(f"Skipped (already in sheet) : {skipped_dup}")
    print(f"Skipped (bad format) : {len(skipped_bad)}")
    print(f"\nDONE ✅ Saved to: {OUTPUT_PATH}")

# =============================================================================
# RUN
# =============================================================================

if __name__ == "__main__":
    main()