#!/usr/bin/env python3
"""
Automatic Image ID Renamer
==========================

Implements the "Workbook-Worksheet Image ID Naming Convention":
the WORKBOOK (spreadsheet file) name always comes first, and the
WORKSHEET (sheet/category) name always comes second.

USAGE
-----
    python rename_image_ids_final.py Necklace.xlsx

NO --sheet / --spreadsheet arguments are required.

NAMING RULE
-----------
The final name is ALWAYS:

    WORKBOOK_WORKSHEET_ITEM_CONDITION_NUMBER

Example:

    Excel file (workbook):  Necklace.xlsx
    Sheet (worksheet):      Accessories
    Image ID:               Item_31_CI_1

Result:

    Necklace_Accessories_Item_31_Clear_Iconic_1

More examples for the same workbook/sheet:

    Necklace_Accessories_Item_31_Clear_Iconic_1
    Necklace_Accessories_Item_31_Clear_Iconic_2
    Necklace_Accessories_Item_32_Busy_Iconic_1

NOT this (worksheet-first order — do not produce this):

    Accessories_Necklace_Item_31_Clear_Iconic_1   ❌ wrong order

IMPORTANT
---------
- WORKBOOK/file name is ALWAYS the FIRST part.
- WORKSHEET name is ALWAYS the SECOND part.
- The workbook filename is used WITHOUT .xlsx.
- Every worksheet containing an "Image ID" column is processed.
- The original workbook is never overwritten.
"""

import argparse
import re
from pathlib import Path

from openpyxl import load_workbook


CODE_MAP = {
    "BI": "Busy_Iconic",
    "BN": "Busy_Natural",
    "SI": "Similar_Iconic",
    "SN": "Similar_Natural",
    "CI": "Clear_Iconic",
    "CN": "Clear_Natural",
    "UI": "Unusual_Iconic",
    "UN": "Unusual_Natural",
}

IMAGE_ID_PATTERN = re.compile(
    r"^(Item_\d+)_(BI|BN|SI|SN|CI|CN|UI|UN)_(\d+)$",
    re.IGNORECASE,
)


def find_image_id_column(ws):
    """Find the Image ID column automatically from row 1."""
    for cell in ws[1]:
        if cell.value is None:
            continue

        if str(cell.value).strip().casefold() == "image id":
            return cell.column

    return None


def rename_image_id(image_id, *, worksheet_name, workbook_name):
    """
    Convert:

        Item_31_CI_1

    to:

        Necklace_Accessories_Item_31_Clear_Iconic_1

    Naming convention: Workbook-Worksheet Image ID Naming Convention.
    Order is WORKBOOK first, WORKSHEET second — never the reverse.

    NOTE: worksheet_name and workbook_name are keyword-only on purpose.
    This makes it impossible to accidentally swap the two by passing
    them in the wrong positional order at a call site — Python will
    raise a TypeError instead of silently producing
    "Worksheet_Workbook_..." (the wrong order).
    """

    value = str(image_id).strip()

    match = IMAGE_ID_PATTERN.fullmatch(value)

    # Do not modify unexpected Image IDs.
    if not match:
        return value, False

    item, code, number = match.groups()

    condition = CODE_MAP[code.upper()]

    # ============================================================
    # IMPORTANT ORDER — DO NOT CHANGE
    #
    # 1st: WORKBOOK name    (e.g. "Necklace", the .xlsx filename)
    # 2nd: WORKSHEET name   (e.g. "Accessories")
    # 3rd: Item
    # 4th: Full condition name
    # 5th: Exact image number
    #
    # Necklace + Accessories + Item_31 + Clear_Iconic + 1
    # => "Necklace_Accessories_Item_31_Clear_Iconic_1"
    #
    # WRONG (do not do this): "Accessories_Necklace_Item_31_..."
    # ============================================================

    new_value = (
        f"{workbook_name}_"
        f"{worksheet_name}_"
        f"{item}_"
        f"{condition}_"
        f"{number}"
    )

    return new_value, True


def process_workbook(input_file, output_file):
    workbook = load_workbook(input_file)

    # Workbook name = spreadsheet filename without extension.
    #
    # Necklace.xlsx -> Necklace
    #
    # It is intentionally NOT taken from the worksheet name, and it
    # is always used as the FIRST part of the final name (workbook
    # name always comes first — see IMPORTANT ORDER block below).
    workbook_name = input_file.stem

    total_changed = 0
    total_unchanged = 0
    total_invalid = 0
    processed_sheets = 0
    skipped_sheets = 0

    print()
    print("=" * 75)
    print("AUTOMATIC IMAGE ID RENAMER")
    print("=" * 75)
    print(f"Input workbook     : {input_file.name}")
    print(f"Workbook name      : {workbook_name}")
    print()
    print("Naming order:")
    print("  1. Workbook name")
    print("  2. Worksheet name")
    print("  3. Item")
    print("  4. Condition")
    print("  5. Image number")
    print("=" * 75)
    print()

    for ws in workbook.worksheets:

        worksheet_name = ws.title

        image_id_column = find_image_id_column(ws)

        if image_id_column is None:
            skipped_sheets += 1
            print(
                f"[SKIP] Sheet '{worksheet_name}': "
                f"'Image ID' column not found"
            )
            continue

        processed_sheets += 1

        changed = 0
        unchanged = 0
        invalid = 0

        print(f"[PROCESSING] Sheet: {worksheet_name}")
        print(
            f"             Final prefix: "
            f"{workbook_name}_{worksheet_name}_"
        )

        for row in range(2, ws.max_row + 1):

            cell = ws.cell(
                row=row,
                column=image_id_column,
            )

            if cell.value is None:
                continue

            old_value = str(cell.value).strip()

            if not old_value:
                continue

            new_value, valid = rename_image_id(
                old_value,
                worksheet_name=worksheet_name,
                workbook_name=workbook_name,
            )

            if not valid:
                unchanged += 1
                invalid += 1
                continue

            if new_value == old_value:
                unchanged += 1
                continue

            cell.value = new_value
            changed += 1

        total_changed += changed
        total_unchanged += unchanged
        total_invalid += invalid

        print(
            f"             Changed: {changed} | "
            f"Unchanged: {unchanged} | "
            f"Invalid: {invalid}"
        )
        print()

    workbook.save(output_file)

    print("=" * 75)
    print("COMPLETE")
    print("=" * 75)
    print(f"Processed sheets : {processed_sheets}")
    print(f"Skipped sheets   : {skipped_sheets}")
    print(f"Changed          : {total_changed}")
    print(f"Unchanged        : {total_unchanged}")
    print(f"Invalid IDs      : {total_invalid}")
    print(f"Output file      : {output_file}")
    print("=" * 75)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Rename Image IDs automatically. "
            "Sheet name is first; workbook filename is second."
        )
    )

    parser.add_argument(
        "input_file",
        help="Input .xlsx workbook",
    )

    parser.add_argument(
        "-o",
        "--output",
        help=(
            "Output workbook. "
            "Default: <input>_renamed.xlsx"
        ),
    )

    args = parser.parse_args()

    input_file = Path(args.input_file)

    if not input_file.exists():
        raise FileNotFoundError(
            f"Input file not found: {input_file}"
        )

    if input_file.suffix.lower() != ".xlsx":
        raise ValueError(
            "Input must be an .xlsx Excel workbook."
        )

    if args.output:
        output_file = Path(args.output)
    else:
        output_file = input_file.with_name(
            f"{input_file.stem}_renamed.xlsx"
        )

    process_workbook(
        input_file=input_file,
        output_file=output_file,
    )


if __name__ == "__main__":
    main()
