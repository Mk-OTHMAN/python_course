from pathlib import Path
import csv
import json


# ============================================================
# CONFIGURATION
# ============================================================

IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".gif",
    ".tiff",
    ".tif",
    ".avif",
}

IGNORED_DIRECTORIES = {
    "blurry",
    "low_light",
    "low_resolution",
    "overexposed",
    "noise",
    "compression",
    "Multiple",
    "Fake"
}


# ============================================================
# CHECK IF FILE IS AN IMAGE
# ============================================================

def is_image(file_path):
    return file_path.is_file() and file_path.suffix.lower() in IMAGE_EXTENSIONS


# ============================================================
# COUNT IMAGES IN A DIRECTORY
# ============================================================

def count_images(directory):
    count = 0

    try:
        for item in directory.iterdir():
            if is_image(item):
                count += 1

    except PermissionError:
        print(f"⚠️ Permission denied: {directory}")

    except OSError as error:
        print(f"⚠️ Could not read: {directory} ({error})")

    return count


# ============================================================
# CHECK IF DIRECTORY IS A LEAF DIRECTORY
# ============================================================

def is_leaf_directory(directory):
    try:
        for item in directory.iterdir():

            if item.is_dir() and item.name not in IGNORED_DIRECTORIES:
                return False

    except PermissionError:
        print(f"⚠️ Permission denied: {directory}")

    except OSError as error:
        print(f"⚠️ Could not read: {directory} ({error})")

    return True


# ============================================================
# RECURSIVE SCAN
# ============================================================

def scan_directory(root_directory):

    total_images = 0
    total_leaf_directories = 0
    total_directories = 0

    results = []

    def recursive_scan(directory):

        nonlocal total_images
        nonlocal total_leaf_directories
        nonlocal total_directories

        # ----------------------------------------------------
        # Ignore feature directories completely
        # ----------------------------------------------------

        if directory.name in IGNORED_DIRECTORIES:
            return

        total_directories += 1

        # ----------------------------------------------------
        # Get child directories
        # ----------------------------------------------------

        try:
            child_directories = [
                item
                for item in directory.iterdir()
                if item.is_dir()
                and item.name not in IGNORED_DIRECTORIES
            ]

        except PermissionError:
            print(f"⚠️ Permission denied: {directory}")
            return

        except OSError as error:
            print(f"⚠️ Could not read: {directory} ({error})")
            return

        # ----------------------------------------------------
        # Leaf directory
        # ----------------------------------------------------

        if not child_directories:

            image_count = count_images(directory)

            total_images += image_count
            total_leaf_directories += 1

            try:
                relative_path = directory.relative_to(root_directory)
            except ValueError:
                relative_path = directory

            print(
                f"📁 {relative_path}  →  "
                f"{image_count:,} images"
            )

            results.append({
                "directory": str(relative_path),
                "image_count": image_count,
            })

            return

        # ----------------------------------------------------
        # Continue recursively
        # ----------------------------------------------------

        for child_directory in sorted(child_directories):
            recursive_scan(child_directory)

    # Start scanning
    recursive_scan(root_directory)

    return (
        total_images,
        total_leaf_directories,
        total_directories,
        results,
    )


# ============================================================
# SAVE CSV REPORT
# ============================================================

def save_csv(results, output_file):

    output_file.parent.mkdir(parents=True, exist_ok=True)

    with output_file.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "Directory",
            "Image Count",
        ])

        for result in results:
            writer.writerow([
                result["directory"],
                result["image_count"],
            ])


# ============================================================
# SAVE JSON REPORT
# ============================================================

def save_json(
    root_directory,
    total_images,
    total_leaf_directories,
    total_directories,
    results,
    output_file,
):

    output_file.parent.mkdir(parents=True, exist_ok=True)

    report = {
        "root_directory": str(root_directory),
        "total_directories": total_directories,
        "total_leaf_directories": total_leaf_directories,
        "total_images": total_images,
        "ignored_directories": sorted(IGNORED_DIRECTORIES),
        "directories": results,
    }

    with output_file.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
        )


# ============================================================
# PRINT FINAL REPORT
# ============================================================

def print_report(
    root_directory,
    total_images,
    total_leaf_directories,
    total_directories,
):

    print()
    print("=" * 70)
    print("LOCAL IMAGE COUNT REPORT")
    print("=" * 70)

    print()
    print(f"Root directory:       {root_directory}")
    print(f"Total directories:    {total_directories:,}")
    print(f"Leaf directories:     {total_leaf_directories:,}")

    print()
    print("Ignored directories:")
    
    for directory in sorted(IGNORED_DIRECTORIES):
        print(f"  🚫 {directory}")

    print()
    print("=" * 70)
    print(f"TOTAL IMAGES IS = {total_images:,}")
    print("=" * 70)


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 70)
    print("LOCAL IMAGE COUNTER")
    print("=" * 70)
    print()

    root_path = input(
        "Enter parent/root directory path: "
    ).strip()

    if not root_path:
        print("❌ No directory provided.")
        return

    root_directory = Path(root_path).expanduser().resolve()

    # --------------------------------------------------------
    # Validate directory
    # --------------------------------------------------------

    if not root_directory.exists():
        print(f"❌ Directory does not exist: {root_directory}")
        return

    if not root_directory.is_dir():
        print(f"❌ Path is not a directory: {root_directory}")
        return

    # --------------------------------------------------------
    # Start scanning
    # --------------------------------------------------------

    print()
    print(f"Root directory: {root_directory}")
    print()
    print("Scanning...")
    print()

    (
        total_images,
        total_leaf_directories,
        total_directories,
        results,
    ) = scan_directory(root_directory)

    # --------------------------------------------------------
    # Create reports directory
    # --------------------------------------------------------

    reports_directory = Path("reports")
    reports_directory.mkdir(exist_ok=True)

    csv_file = reports_directory / "local_image_count.csv"
    json_file = reports_directory / "local_image_count.json"

    # --------------------------------------------------------
    # Save reports
    # --------------------------------------------------------

    save_csv(
        results,
        csv_file,
    )

    save_json(
        root_directory,
        total_images,
        total_leaf_directories,
        total_directories,
        results,
        json_file,
    )

    # --------------------------------------------------------
    # Final output
    # --------------------------------------------------------

    print_report(
        root_directory,
        total_images,
        total_leaf_directories,
        total_directories,
    )

    print()
    print(f"CSV report:   {csv_file}")
    print(f"JSON report:  {json_file}")
    print()


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":
    main()