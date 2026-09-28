# =============================================================================
#  overexposed.py
#  -----------------------------------------------------------------------------
#  Converts clean images into OVEREXPOSED versions that mimic the real situations
#  a user's camera runs into: slightly-too-bright shots, blown-out highlights,
#  backlight glare, direct flash hot-spots, side glare, and full white-outs.
#
#  Physics note: real overexposure is about CLIPPING — when light pushes a pixel
#  channel past 255 it sticks at 255 and detail is permanently lost. As channels
#  clip they also wash toward white on their own, so we never add a colour cast;
#  every effect here only scales / adds LUMINANCE, keeping hues neutral.
#
#  Example output filename:
#     Electronics_smartphone_Blurry_natural_Motion_highlight_clip_1.jpg
#     └──────────────── path prefix ───────────────┘ └── variant ──┘ └┘counter
# =============================================================================

import numpy as np
import os
import cv2


# =============================================================================
#  1) CONFIG  —  the only things you normally need to touch
# =============================================================================

# Folder that actually CONTAINS the source images (e.g. "natural" or
# "natural/Motion"). Every path segment after "Electronics" goes into the
# filename prefix, so point this at the real image folder.
input_folder = "/home/mk/project/dataset/AI/v1_classification/ClothingAndAccessories/Pants/Clear/icon"


# Where the output is written. By default we drop one subfolder per variant
# INSIDE the input folder.
output_folder = "/home/mk/project/dataset/AI/v1_classification/ClothingAndAccessories/Pants/Overexposed/icon"



# =============================================================================
#  2) BUILD THE FILENAME PREFIX FROM THE INPUT FOLDER PATH
#  -----------------------------------------------------------------------------
#  Derived from the INPUT FOLDER's absolute path — NOT from the script's
#  location — so every folder from "Electronics" down to the images (natural,
#  Motion, ...) ends up in the name.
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
#  3) SMALL SHARED HELPERS
# =============================================================================

def _clip8(arr):
    """Clamp a float array to the valid 0..255 range and cast back to uint8.
    This clamp is what actually models highlight CLIPPING / blow-out."""
    return np.clip(arr, 0, 255).astype(np.uint8)


def radial_glow(img, center_frac, intensity, radius_frac):
    """Add a soft neutral-white radial light blob to the image.
    Used for flash hot-spots and side glare. `center_frac` is (y, x) as a
    fraction of height/width, `intensity` is peak brightness added at the
    centre, `radius_frac` controls how far the glow spreads."""
    h, w = img.shape[:2]
    cy, cx = h * center_frac[0], w * center_frac[1]

    # Distance of every pixel from the glow centre.
    yy, xx = np.ogrid[:h, :w]
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)

    # Falloff: 1 at the centre, fading to 0; squared for a softer edge.
    radius = radius_frac * np.sqrt(w ** 2 + h ** 2)
    gradient = np.clip(1.0 - dist / radius, 0, 1) ** 2

    add = (gradient * intensity)[..., None]          # (h, w, 1) -> broadcasts to 3 channels
    return _clip8(img.astype(np.float32) + add)       # same amount on B,G,R => stays neutral


# =============================================================================
#  4) THE OVEREXPOSURE EFFECTS  (each = one real-life case)
# =============================================================================

def mild_washout(img):
    """Slightly-too-bright, hazy shot. Gentle gain plus a raised black point,
    which lowers contrast — the typical 'washed out' phone photo."""
    out = img.astype(np.float32) * 1.35     # gentle overall gain
    out = out * (1 - 25 / 255) + 25         # lift blacks -> flat, hazy look
    return _clip8(out)


def strong_overexpose(img):
    """Heavy global overexposure: large gain that pushes broad areas to white
    while midtones survive — clearly too bright across the whole frame."""
    out = img.astype(np.float32) * 1.9 + 15
    return _clip8(out)


def highlight_clip(img, knee=120, boost=2.2):
    """Classic blown highlights: tones below `knee` are left alone (shadows and
    midtones stay readable) while everything above is amplified hard so bright
    regions clip to pure white. Mimics a correctly-lit subject with blown
    bright spots (sky, lamp, reflections)."""
    x = img.astype(np.float32)
    below = np.minimum(x, knee)             # untouched shadows/midtones
    above = np.maximum(x - knee, 0) * boost  # highlights pushed toward 255
    return _clip8(below + above)


def backlight_bloom(img, thresh=200, strength=1.2, sigma=15):
    """Backlight / window glare: bright regions bleed (bloom) into their
    surroundings. We isolate the bright pixels, blur them, and add that glow
    back — the halo you get shooting toward a window or the sun."""
    x = img.astype(np.float32)

    # How bright each pixel is (0..1 above the threshold).
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    mask = np.clip((gray - thresh) / (255 - thresh), 0, 1)
    mask3 = cv2.merge([mask, mask, mask])

    bright = x * mask3                          # keep only the bright stuff
    bloom = cv2.GaussianBlur(bright, (0, 0), sigmaX=sigma)  # spread it out
    return _clip8(x + strength * bloom)


def extreme_whiteout(img):
    """Worst case: near-total blow-out. Most of the frame goes white with only
    faint detail left — heavy direct light or badly wrong exposure."""
    out = img.astype(np.float32) * 2.6 + 60
    return _clip8(out)


# =============================================================================
#  5) SINGLE SOURCE OF TRUTH  —  variant name -> effect
#  -----------------------------------------------------------------------------
#  These keys drive the folder names, the filename tags, and the counters.
#  Together they cover the real-life overexposure cases:
#    mild_washout      slightly-too-bright / hazy
#    strong_overexpose whole frame too bright
#    highlight_clip    blown bright spots, shadows intact
#    backlight_bloom   window/sun behind subject (glow/halo)
#    flash_hotspot     close direct flash, hot centre
#    corner_glare      sun/light coming from the side
#    extreme_whiteout  near-total white-out
# =============================================================================

overexpose_ops = {
    "strong_overexpose": strong_overexpose,
    "backlight_bloom":   backlight_bloom,
    "flash_hotspot":     lambda im: radial_glow(im, (0.50, 0.50), 210, 0.45),
    "corner_glare":      lambda im: radial_glow(im, (0.15, 0.85), 230, 0.70),
    "extreme_whiteout":  extreme_whiteout,
}


# =============================================================================
#  6) PREPARE OUTPUT FOLDERS AND COUNTERS  (derived from the dict above)
# =============================================================================

for name in overexpose_ops:
    os.makedirs(os.path.join(output_folder, name), exist_ok=True)

counters = {name: 1 for name in overexpose_ops}

print("Processing images from:", input_folder)


# =============================================================================
#  7) MAIN PROCESSING LOOP
#  -----------------------------------------------------------------------------
#  For every image: load once, apply each effect, save into its variant folder.
# =============================================================================

for filename in os.listdir(input_folder):
    input_path = os.path.join(input_folder, filename)

    # Skip non-files (e.g. the variant subfolders we just created).
    if not os.path.isfile(input_path):
        continue

    # Only handle supported image types.
    if filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        try:
            img_cv = cv2.imread(input_path)   # load source once

            for name, op in overexpose_ops.items():
                count = counters[name]
                out_path = os.path.join(
                    output_folder, name, f"{prefix}_{name}_{count}.jpg"
                )
                cv2.imwrite(out_path, op(img_cv))
                counters[name] += 1

            print("Processed:", filename)

        except Exception as e:
            # One bad image won't stop the batch — log and continue.
            print("Error:", filename, e)


# =============================================================================
#  8) DONE
# =============================================================================
print("DONE ✅ Overexposed dataset created.")
