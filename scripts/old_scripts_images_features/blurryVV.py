from PIL import Image, ImageFilter
import numpy as np
import os
import cv2

# =============================================================================
#  HOW TO READ THIS FILE
#  Every line we changed in this round is marked with ✏️ and an explanation.
#  Search the file for "✏️" to jump straight to each edit.
# =============================================================================

# ---- Paths ----
# input_folder  = where the CLEAN source images are read FROM.
# output_folder = where the BLURRED copies are written TO (one subfolder/variant).
input_folder = "/home/mk/project/dataset/AI/v2_item_profile/category/Jewelry & Precious Metals/Rings/Items/Item-1/Clear Object/Iconic"
output_folder = "/home/mk/project/dataset/AI/v2_item_profile/category/Jewelry & Precious Metals/Rings/Items/Item-1"

# =============================================================================
#  BUILD THE FILENAME PREFIX
#  -----------------------------------------------------------------------------
#  The prefix is built from the OUTPUT folder, NOT the input folder, so the
#  filename describes WHERE THE IMAGE IS SAVED (the "Blurry" branch).
# =============================================================================
output_abs = os.path.abspath(output_folder)
parts = output_abs.split(os.sep)

# Find the dataset-category anchor and keep everything from it onward.
if "Electronics" in parts:
    start_index = parts.index("Electronics")
    prefix_parts = parts[start_index:]
elif "Jewelry" in parts:
    start_index = parts.index("Jewelry")
    prefix_parts = parts[start_index:]
else:
    print("❌ No known category anchor found in path!")
    exit()

prefix = "_".join(prefix_parts)               # join segments with underscores
print("Prefix:", prefix)


# =============================================================================
#  Fail early with a HELPFUL message if the input folder is missing.
# =============================================================================
if not os.path.isdir(input_folder):
    print(f"❌ Input folder not found:\n   {input_folder}")
    parent = os.path.dirname(input_folder)
    if os.path.isdir(parent):
        print(f"   Folders that DO exist inside {parent}:")
        for entry in sorted(os.listdir(parent)):
            print(f"     - {entry}")
    else:
        print(f"   Its parent doesn't exist either:\n   {parent}")
    exit()


# ---- Blur Functions ---- #

def motion_blur(img, size=15):
    kernel = np.zeros((size, size))
    kernel[int((size - 1) / 2), :] = np.ones(size)
    kernel = kernel / size
    return cv2.filter2D(img, -1, kernel)


def radial_blur(img, strength=5):
    h, w = img.shape[:2]
    center = (w // 2, h // 2)

    # Accumulate in float to avoid uint8 overflow/wraparound
    result = np.zeros_like(img, dtype=np.float64)
    for i in range(strength):
        matrix = cv2.getRotationMatrix2D(center, i, 1.0)
        rotated = cv2.warpAffine(img, matrix, (w, h))
        result += rotated

    result = result / strength
    return np.uint8(result)


def soften(img):
    return cv2.GaussianBlur(img, (9, 9), 2)


# ---- SINGLE SOURCE OF TRUTH ---- #
# name -> (engine, operation)
#   "pil" operations receive a PIL image
#   "cv"  operations receive a cv2 (numpy) image
# Change a name HERE and it updates the folder name and the filename.
blur_ops = {
    "gaussian":     ("pil", lambda im: im.filter(ImageFilter.GaussianBlur(5))),
    "box":          ("pil", lambda im: im.filter(ImageFilter.BoxBlur(5))),
    "stack":        ("pil", lambda im: im.filter(ImageFilter.BoxBlur(3)).filter(ImageFilter.BoxBlur(3))),
    "motion":       ("cv",  lambda im: motion_blur(im, 15)),
    "radial":       ("cv",  lambda im: radial_blur(im, 5)),
    "heavy_radial": ("cv",  lambda im: radial_blur(im, 12)),
    "soften":       ("cv",  lambda im: soften(im)),
}

# Create output folders (derived from the dict, not a separate list).
# These variant subfolders are created INSIDE output_folder (the Blurry branch).
for name in blur_ops:
    os.makedirs(os.path.join(output_folder, name), exist_ok=True)

# ✏️ EDIT: the per-variant `counters` dict was REMOVED. We no longer generate a
# new number — the trailing number now comes from the ORIGINAL image filename.

print("Processing images from:", input_folder)

# ---- Processing ---- #

for filename in os.listdir(input_folder):
    input_path = os.path.join(input_folder, filename)

    if not os.path.isfile(input_path):
        continue

    if filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        try:
            img_cv = cv2.imread(input_path)
            img_pil = Image.open(input_path).convert("RGB")

            # ✏️ EDIT: take the ORIGINAL image number from its filename.
            # Input images are named 1.jpg, 2.jpg, ... so the stem IS the number.
            image_number = os.path.splitext(filename)[0]

            for name, (engine, op) in blur_ops.items():
                # ✏️ EDIT: filename now ends with the original image_number
                # instead of a freshly-generated per-variant counter.
                out_path = os.path.join(
                    output_folder, name, f"{prefix}_{name}_{image_number}.jpg"
                )

                if engine == "pil":
                    op(img_pil).save(out_path)
                else:  # "cv"
                    cv2.imwrite(out_path, op(img_cv))

            print("Processed:", filename)

        except Exception as e:
            print("Error:", filename, e)

print("DONE ✅ Blur dataset created.")