# =============================================================================
#  low_resolution.py
#  -----------------------------------------------------------------------------
#  Takes every image in an input folder and saves a resized copy at each of
#  several target resolutions. Output files are named after the folder path the
#  images came from, so the dataset stays traceable to its source.
#
#  Example output filename:
#     Electronics_smartphone_Blurry_natural_Motion_224_1.jpg
#     └──────────── path prefix ──────────────┘ └─┘ └┘
#                                              size  counter
# =============================================================================

from PIL import Image          # (kept for parity with the other scripts; not strictly needed here)
import numpy as np
import os
import cv2


# =============================================================================
#  1) CONFIG  —  the only things you normally need to touch
# =============================================================================

# Folder that actually CONTAINS the source images.
# Point this at the real image folder, e.g. "natural" or "natural/Motion".
# Every path segment after "Electronics" is included in the filename prefix,
# so the deeper/more accurate this path is, the richer the naming.
input_folder = "/home/mk/project/dataset/AI/ClothingAndAccessories/Pants/Clear/natural"
# Where the resized copies are written. By default we write the size-named
# subfolders INSIDE the input folder (one subfolder per target size).
output_folder = "/home/mk/project/dataset/AI/ClothingAndAccessories/Pants/low_resolution/natural"

# The 7 target resolutions. This list is the SINGLE SOURCE OF TRUTH:
# it drives the folder names, the filename tags, and the per-size counters.
# Add/remove a size here and everything else updates automatically.
target_sizes = [24, 64, 128, 224, 512, 1024, 2084]   # 2084 as specified (2048 is the usual power-of-two)


# =============================================================================
#  2) BUILD THE FILENAME PREFIX FROM THE INPUT FOLDER PATH
#  -----------------------------------------------------------------------------
#  We derive the prefix from the INPUT FOLDER's absolute path — NOT from the
#  script file's location. Building it from the script location would stop at
#  whatever folder the .py file sits in and miss the image subfolders
#  (e.g. "natural" / "Motion"). Using the input folder guarantees every segment
#  from "Electronics" down to the actual images ends up in the name.
# =============================================================================

input_abs = os.path.abspath(input_folder)     # full absolute path to the images
parts = input_abs.split(os.sep)               # split into individual path segments

if "Electronics" in parts:
    start_index = parts.index("Electronics")  # find where "Electronics" begins
    prefix_parts = parts[start_index:]    
elif "ClothingAndAccessories" in parts:
    start_index = parts.index("ClothingAndAccessories")  # find where "Electronics" begins
    prefix_parts = parts[start_index:]    
       # keep everything from there to the end
else:
    print("❌ 'Electronics' not found in path!")
    exit()

prefix = "_".join(prefix_parts)               # join segments with underscores
print("Prefix:", prefix)


# =============================================================================
#  3) RESIZE HELPER
#  -----------------------------------------------------------------------------
#  Resizes an image to a square (size x size). The interpolation method is
#  chosen based on direction: INTER_AREA gives the cleanest result when
#  SHRINKING, while INTER_CUBIC is better when ENLARGING a small image.
# =============================================================================

def resize_to(img, size):
    h, w = img.shape[:2]
    shrinking = (size < w) or (size < h)
    interp = cv2.INTER_AREA if shrinking else cv2.INTER_CUBIC
    return cv2.resize(img, (size, size), interpolation=interp)


# =============================================================================
#  4) PREPARE OUTPUT FOLDERS AND COUNTERS
#  -----------------------------------------------------------------------------
#  One subfolder per target size, plus a counter per size so each resized file
#  gets a unique sequential number. Both are derived from `target_sizes`.
# =============================================================================

for size in target_sizes:
    os.makedirs(os.path.join(output_folder,  f"{size}x{size}"), exist_ok=True)

counters = {size: 1 for size in target_sizes}

print("Processing images from:", input_folder)


# =============================================================================
#  5) MAIN PROCESSING LOOP
#  -----------------------------------------------------------------------------
#  Walk every file in the input folder, skip non-images, and for each valid
#  image write one resized copy per target size into the matching subfolder.
# =============================================================================

for filename in os.listdir(input_folder):
    input_path = os.path.join(input_folder, filename)

    # Skip anything that isn't a regular file (e.g. the subfolders we just made).
    if not os.path.isfile(input_path):
        continue

    # Only process supported image extensions.
    if filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        try:
            img_cv = cv2.imread(input_path)   # load the source image once

            # Produce one resized copy for every target size.
            for size in target_sizes:
                count = counters[size]
                out_path = os.path.join(
                    output_folder, str(size), f"{prefix}_{size}_{count}.jpg"
                )
                cv2.imwrite(out_path, resize_to(img_cv, size))
                counters[size] += 1

            print("Processed:", filename)

        except Exception as e:
            # One bad file won't stop the whole batch — log it and keep going.
            print("Error:", filename, e)


# =============================================================================
#  6) DONE
# =============================================================================
print("DONE ✅ Low-resolution dataset created.")
