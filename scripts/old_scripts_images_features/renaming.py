import os

# =============================================================================
# CONFIG
# =============================================================================

# 🔹 Set your root folder here
ROOT_FOLDER = "/home/mk/project/dataset/AI/v1_classification/Electronics/smartphone/Clear"

# Supported image formats
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", "avif")


# =============================================================================
# BUILD PREFIX FROM PATH
# =============================================================================

def build_prefix(folder_path):
    parts = os.path.abspath(folder_path).split(os.sep)

    if "Electronics" in parts:
        start = parts.index("Electronics")
    elif "ClothingAndAccessories" in parts:
        start = parts.index("ClothingAndAccessories")
    else:
        return None

    return "_".join(parts[start:])


# =============================================================================
# RENAME FUNCTION
# =============================================================================

def rename_images(root_folder):
    print(f"\n🔍 Scanning all folders under:\n{root_folder}\n")

    total_renamed = 0

    for current_dir, dirs, files in os.walk(root_folder):

        # Get only image files
        images = [f for f in files if f.lower().endswith(IMAGE_EXTS)]

        if not images:
            continue

        prefix = build_prefix(current_dir)

        if prefix is None:
            print(f"⚠️ Skipped (no category found): {current_dir}")
            continue

        print(f"\n📂 Folder: {current_dir}")
        print(f"Prefix: {prefix}")
        print(f"Images found: {len(images)}")

        counter = 1

        for filename in sorted(images):
            old_path = os.path.join(current_dir, filename)

            # Skip already renamed files
            if filename.startswith(prefix):
                continue

            ext = os.path.splitext(filename)[1]
            new_name = f"{prefix}_{counter}{ext}"
            new_path = os.path.join(current_dir, new_name)

            try:
                os.rename(old_path, new_path)
                print(f"   ✔ {filename} → {new_name}")
                counter += 1
                total_renamed += 1

            except Exception as e:
                print(f"   ❌ Error renaming {filename}: {e}")

    print(f"\nDONE ✅ Total renamed images: {total_renamed}")


# =============================================================================
# RUN
# =============================================================================

if __name__ == "__main__":
    if not os.path.isdir(ROOT_FOLDER):
        print("❌ Invalid root folder path")
    else:
        rename_images(ROOT_FOLDER)