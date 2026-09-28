from PIL import Image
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
# output_folder = where the LOW-LIGHT copies are written TO (one subfolder/variant).
input_folder = "/home/mk/project/dataset/AI/ClothingAndAccessories/Watches/Clear/natural"
output_folder = "/home/mk/project/dataset/AI/ClothingAndAccessories/Watches/low_resolution/natural"
 # ✏️ EDIT: now a SEPARATE output path (was input_folder)

# =============================================================================
#  BUILD THE FILENAME PREFIX
#  -----------------------------------------------------------------------------
#  ✏️ EDIT: the prefix is now built from the OUTPUT folder, NOT the input folder.
#  Why: the filename should describe WHERE THE IMAGE IS SAVED (the "Low_Light"
#  branch), not where the clean source came from ("Clear").
#
#  output_folder = ".../Pants/Low_Light/natural"
#     -> prefix    = "Clothing_Accessories_Clothing_Pants_Low_Light_natural"
#     -> filename  = "..._Low_Light_natural_mild_1.jpg"   (says "Low_Light" ✔)
# =============================================================================
output_abs = os.path.abspath(output_folder)   # ✏️ EDIT: was os.path.abspath(input_folder)
parts = output_abs.split(os.sep)              # ✏️ EDIT: split the OUTPUT path into segments

# Find the dataset-category anchor and keep everything from it onward.
if "Electronics" in parts:
    start_index = parts.index("Electronics")
    prefix_parts = parts[start_index:]
elif "ClothingAndAccessories" in parts:         # ✏️ EDIT: added this category anchor
    start_index = parts.index("ClothingAndAccessories")
    prefix_parts = parts[start_index:]
else:
    print("❌ No known category anchor found in path!")
    exit()

prefix = "_".join(prefix_parts)
print("Prefix:", prefix)


# =============================================================================
#  ✏️ EDIT: fail early with a HELPFUL message if the input folder is missing.
#  -----------------------------------------------------------------------------
#  os.listdir() crashes with a raw traceback when a path doesn't exist (often a
#  casing typo — Linux treats "Natural" and "natural" as different folders).
#  Instead, we check up front and, if it's missing, print the folders that DO
#  exist in the parent so you can see the correct name immediately.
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


# ---- Low-Light Function ---- #

def low_light(img, factor, noise_sigma):
    """Darken an image and add sensor-style noise.
    factor < 1 reduces brightness; noise_sigma adds Gaussian noise
    (low light => darker + noisier). Work in float, then clip to 0..255."""
    out = img.astype(np.float32) * factor
    if noise_sigma > 0:
        noise = np.random.normal(0, noise_sigma, img.shape).astype(np.float32)
        out += noise
    return np.clip(out, 0, 255).astype(np.uint8)


# ---- SINGLE SOURCE OF TRUTH ---- #
# name -> operation on a cv2 (numpy) image.
# Change a name HERE and it updates the folder name, the filename, and the counter.
# 'extreme' and 'very_heavy' intentionally excluded — only these 3 remain.
low_light_ops = {
    "mild":     lambda im: low_light(im, factor=0.60, noise_sigma=3),
    "moderate": lambda im: low_light(im, factor=0.40, noise_sigma=6),
    "heavy":    lambda im: low_light(im, factor=0.25, noise_sigma=10),
}

# Create output folders (derived from the dict, not a separate list).
# ✏️ NOTE: these variant subfolders are created INSIDE output_folder (the Low_Light branch).
for name in low_light_ops:
    os.makedirs(os.path.join(output_folder, name), exist_ok=True)

# Counters (derived from the dict too)
counters = {name: 1 for name in low_light_ops}

print("Processing images from:", input_folder)

# ---- Processing ---- #

for filename in os.listdir(input_folder):
    input_path = os.path.join(input_folder, filename)

    if not os.path.isfile(input_path):
        continue

    if filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        try:
            img_cv = cv2.imread(input_path)

            for name, op in low_light_ops.items():
                count = counters[name]
                out_path = os.path.join(
                    output_folder, name, f"{prefix}_{name}_{count}.jpg"
                )
                cv2.imwrite(out_path, op(img_cv))
                counters[name] += 1

            print("Processed:", filename)

        except Exception as e:
            print("Error:", filename, e)

print("DONE ✅ Low-light dataset created.")