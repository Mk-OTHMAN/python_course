#!/usr/bin/env python3
"""
Automatic Image ID Renamer (Denomination edition)
===================================================

Extends the "Workbook-Worksheet Image ID Naming Convention" with a
third piece of context taken from a merged "Banknote Denomination"
column: WORKBOOK, then WORKSHEET, then DENOMINATION, then the
expanded condition/number taken from the "Images" column.

USAGE
-----
    python rename_image_ids.py Currencies.xlsx

NO --sheet / --column arguments are required — everything is detected
from the header row automatically.

NAMING RULE
-----------
The final name is ALWAYS:

    WORKBOOK_WORKSHEET_DENOMINATION_CONDITION_NUMBER[.ext]

Example (from Currencies.xlsx, sheet "GBP"):

    Workbook (file)         : Currencies.xlsx
    Worksheet                : GBP
    Banknote Denomination    : 5   (merged down over several rows)
    Images cell               : N_2

    Result -> Currencies_GBP_£5_Natural_2

More examples, same workbook/sheet:

    Currencies_GBP_£5_Natural_2
    Currencies_GBP_£10_Natural_1
    Currencies_GBP_£20_Iconic_6
    Currencies_GBP_£50_Iconic_1

If the "Images" cell already carries a file extension, it is kept:

    N_1.jpg  -> Natural_1.jpg   (combined: ..._Natural_1.jpg)
    I_2.webp -> Iconic_2.webp   (combined: ..._Iconic_2.webp)

MERGED "Banknote Denomination" CELLS
-------------------------------------
Only the FIRST row of a merged block holds the actual value; every
other row in that block is blank on purpose (that's how Excel stores
a merged range). This script forward-fills that value down to every
row belonging to the same block, so every image row under a given
denomination gets the correct number, not just the first one.

CODE MAP
--------
    N -> Natural
    I -> Iconic
(case-insensitive: n_1, N_1, i_2, I_2 all work)

IMPORTANT
---------
- WORKBOOK name is ALWAYS the FIRST part (filename without extension).
- WORKSHEET name is ALWAYS the SECOND part.
- DENOMINATION is ALWAYS the THIRD part, prefixed with a currency
  symbol looked up from the worksheet's name/currency code when
  recognized (GBP -> £, USD -> $, EUR -> €, etc). Unrecognized
  worksheet names fall back to the plain number, no symbol.
- Every worksheet containing both an "Images" (or "Image ID") column
  and a "Banknote Denomination" column is processed.
- The original workbook is never overwritten; output goes to a new
  file (default: <input>_renamed.xlsx) unless -o is given.
- Cells whose "Images" value doesn't match the N_<num> / I_<num>
  pattern (optionally with an extension) are left UNCHANGED and
  counted as invalid, never guessed at.
"""

import argparse
import re
from pathlib import Path

from openpyxl import load_workbook


CODE_MAP = {
    "N": "Natural",
    "I": "Iconic",
}

# Matches: N_1, I_23, n_1.jpg, I_2.webp ... (extension optional, kept as-is)
IMAGE_CODE_PATTERN = re.compile(
    r"^(N|I)_(\d+)(\.[A-Za-z0-9]+)?$",
    re.IGNORECASE,
)

# Recognized currency codes -> symbol. Extend freely; unrecognized
# worksheet names simply fall back to the bare number (no symbol).
CURRENCY_SYMBOLS = {
    "GBP": "£",
    "USD": "$",
    "EUR": "€",
    "JPY": "¥",
    "CNY": "¥",
    "INR": "₹",
    "AUD": "$",
    "CAD": "$",
    "CHF": "CHF",
    "KRW": "₩",
    "RUB": "₽",
    "EGP": "£",
}


def find_column(ws, *candidate_headers):
    """Find a column by header text, case-insensitive, first match wins.
    candidate_headers can include multiple accepted spellings."""
    wanted = {h.strip().casefold() for h in candidate_headers}
    for cell in ws[1]:
        if cell.value is None:
            continue
        if str(cell.value).strip().casefold() in wanted:
            return cell.column
    return None


def get_or_create_output_column(ws, header_name="New_Naming"):
    """Reuse an existing header if present, else create a new column
    right after the last used column."""
    existing = find_column(ws, header_name)
    if existing:
        return existing
    new_col = ws.max_column + 1
    ws.cell(row=1, column=new_col, value=header_name)
    return new_col


def currency_prefix(worksheet_name):
    """Look up a currency symbol from the worksheet name/code. Falls
    back to no symbol if the worksheet name isn't a recognized code."""
    code = worksheet_name.strip().upper()
    return CURRENCY_SYMBOLS.get(code, "")


def format_denomination(value):
    """5.0 -> '5', 5 -> '5', 12.5 -> '12.5', 'Fifty' -> 'Fifty' (left as-is)."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def rename_image_code(image_value, *, workbook_name, worksheet_name, denomination):
    """
    Convert something like:
        N_2   (with denomination=5, worksheet=GBP, workbook=Currencies)
    to:
        Currencies_GBP_£5_Natural_2

    Extension on the original value (if any) is preserved at the end.
    Returns (new_value, was_valid).
    """
    value = str(image_value).strip()
    match = IMAGE_CODE_PATTERN.fullmatch(value)

    if not match:
        return value, False

    code, number, ext = match.groups()
    condition = CODE_MAP[code.upper()]
    ext = ext or ""

    symbol = currency_prefix(worksheet_name)
    denom_str = f"{symbol}{format_denomination(denomination)}" if denomination is not None else "UNKNOWN"

    new_value = (
        f"{workbook_name}_"
        f"{worksheet_name}_"
        f"{denom_str}_"
        f"{condition}_"
        f"{number}"
        f"{ext}"
    )
    return new_value, True


def process_workbook(input_file, output_file):
    workbook = load_workbook(input_file)
    workbook_name = input_file.stem

    total_changed = 0
    total_unchanged = 0
    total_invalid = 0
    total_missing_denom = 0
    processed_sheets = 0
    skipped_sheets = 0

    print()
    print("=" * 75)
    print("AUTOMATIC IMAGE ID RENAMER (with Banknote Denomination)")
    print("=" * 75)
    print(f"Input workbook     : {input_file.name}")
    print(f"Workbook name      : {workbook_name}")
    print()
    print("Naming order:")
    print("  1. Workbook name")
    print("  2. Worksheet name")
    print("  3. Banknote Denomination (currency-symbol prefixed if recognized)")
    print("  4. Condition (Natural/Iconic)")
    print("  5. Image number (+ original extension, if any)")
    print("=" * 75)
    print()

    for ws in workbook.worksheets:
        worksheet_name = ws.title

        images_col = find_column(ws, "Images", "Image ID")
        denom_col = find_column(ws, "Banknote Denomination")

        if images_col is None or denom_col is None:
            skipped_sheets += 1
            missing = []
            if images_col is None:
                missing.append("'Images'/'Image ID'")
            if denom_col is None:
                missing.append("'Banknote Denomination'")
            print(f"[SKIP] Sheet '{worksheet_name}': missing column(s) {', '.join(missing)}")
            continue

        output_col = get_or_create_output_column(ws)

        processed_sheets += 1
        changed = 0
        unchanged = 0
        invalid = 0
        missing_denom = 0

        print(f"[PROCESSING] Sheet: {worksheet_name}")

        current_denomination = None  # forward-filled across merged blocks

        for row in range(2, ws.max_row + 1):
            denom_cell_value = ws.cell(row=row, column=denom_col).value
            if denom_cell_value is not None:
                current_denomination = denom_cell_value

            image_cell = ws.cell(row=row, column=images_col)
            if image_cell.value is None:
                continue

            old_value = str(image_cell.value).strip()
            if not old_value:
                continue

            if current_denomination is None:
                missing_denom += 1

            new_value, valid = rename_image_code(
                old_value,
                workbook_name=workbook_name,
                worksheet_name=worksheet_name,
                denomination=current_denomination,
            )

            out_cell = ws.cell(row=row, column=output_col)

            if not valid:
                unchanged += 1
                invalid += 1
                continue

            if new_value == str(out_cell.value).strip() if out_cell.value else False:
                unchanged += 1
                continue

            out_cell.value = new_value
            changed += 1

        total_changed += changed
        total_unchanged += unchanged
        total_invalid += invalid
        total_missing_denom += missing_denom

        print(
            f"             Changed: {changed} | "
            f"Unchanged: {unchanged} | "
            f"Invalid: {invalid} | "
            f"Missing denomination: {missing_denom}"
        )
        print()

    workbook.save(output_file)

    print("=" * 75)
    print("COMPLETE")
    print("=" * 75)
    print(f"Processed sheets      : {processed_sheets}")
    print(f"Skipped sheets        : {skipped_sheets}")
    print(f"Changed               : {total_changed}")
    print(f"Unchanged              : {total_unchanged}")
    print(f"Invalid Images values : {total_invalid}")
    print(f"Missing denomination  : {total_missing_denom}")
    print(f"Output file           : {output_file}")
    print("=" * 75)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Rename Images codes (N_1/I_2/...) into full names, using "
            "workbook, worksheet, and Banknote Denomination as prefixes."
        )
    )
    parser.add_argument("input_file", help="Input .xlsx workbook")
    parser.add_argument(
        "-o", "--output",
        help="Output workbook. Default: <input>_renamed.xlsx",
    )
    args = parser.parse_args()

    input_file = Path(args.input_file)
    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")
    if input_file.suffix.lower() != ".xlsx":
        raise ValueError("Input must be an .xlsx Excel workbook.")

    output_file = Path(args.output) if args.output else input_file.with_name(
        f"{input_file.stem}_renamed.xlsx"
    )

    process_workbook(input_file=input_file, output_file=output_file)


if __name__ == "__main__":
    main()
