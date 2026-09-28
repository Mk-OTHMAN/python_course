from PIL import Image
import numpy as np
import os
import cv2


# =============================================================================
# CONFIG
# =============================================================================

input_folder = "/home/mk/project/dataset/AI/ClothingAndAccessories/Watches/Clear/icon"
output_folder = "/home/mk/project/dataset/AI/ClothingAndAccessories/Watches/low_resolution/icon"

target_sizes = [24, 64, 128, 224, 512, 1024, 2048]


# =============================================================================
# PREFIX
# =============================================================================

input_abs = os.path.abspath(output_folder)
parts = input_abs.split(os.sep)

if "Electronics" in parts:
    start_index = parts.index("Electronics")
    prefix_parts = parts[start_index:]
elif "ClothingAndAccessories" in parts:
    start_index = parts.index("ClothingAndAccessories")
    prefix_parts = parts[start_index:]
else:
    print("❌ 'Electronics' not found in path!")
    exit()

prefix = "_".join(prefix_parts)
print("Prefix:", prefix)


# =============================================================================
# RESIZE FUNCTION
# =============================================================================

def resize_to(img, size):
    h, w = img.shape[:2]
    shrinking = (size < w) or (size < h)
    interp = cv2.INTER_AREA if shrinking else cv2.INTER_CUBIC
    return cv2.resize(img, (size, size), interpolation=interp)


# =============================================================================
# CREATE FOLDERS
# =============================================================================

for size in target_sizes:
    os.makedirs(os.path.join(output_folder, f"{size}x{size}"), exist_ok=True)

counters = {size: 1 for size in target_sizes}

print("Processing images from:", input_folder)


# =============================================================================
# PROCESS
# =============================================================================

for filename in os.listdir(input_folder):
    input_path = os.path.join(input_folder, filename)

    if not os.path.isfile(input_path):
        continue

    if filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        try:
            img_cv = cv2.imread(input_path)

            for size in target_sizes:
                count = counters[size]

                # ✅ FIX: add size*size in filename
                out_path = os.path.join(
                    output_folder,
                    f"{size}x{size}",
                    f"{prefix}_{size}*{size}_{count}.jpg"
                )

                cv2.imwrite(out_path, resize_to(img_cv, size))
                counters[size] += 1

            print("Processed:", filename)

        except Exception as e:
            print("Error:", filename, e)


print("DONE ✅ Low-resolution dataset created.")