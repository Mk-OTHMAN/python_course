"""
============================================================
features/overexposed.py
Dataset Feature Framework — Overexposed Feature
============================================================

Simulates overexposure by brightening each image with a gain (> 1) and a
gamma (< 1), clipping the highlights to white. Applied through a 256-entry
lookup table.

Variants come from ``config.OVEREXPOSED_TYPES``. The (gain, gamma) pair
for each is a tunable class attribute in ``params``.
"""

from __future__ import annotations

import os
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from PIL import Image

import config
import image_utils as iu
from feature_base import FeatureGenerator


class OverexposedFeature(FeatureGenerator):
    """Brightens and blows out images to mimic overexposure."""

    name = "overexposed"
    variants = tuple(config.OVEREXPOSED_TYPES)

    # (gain, gamma) per severity; gain > 1 and gamma < 1 both brighten.
    params: dict[str, tuple[float, float]] = {
        "mild": (1.30, 0.90),
        "moderate": (1.70, 0.75),
        "severe": (2.40, 0.60),
    }

    def transform(self, image: Image.Image) -> dict[str, Image.Image]:
        arr = iu.to_array(image)
        out: dict[str, Image.Image] = {}
        for variant in self.variants:
            gain, gamma = self.params.get(variant, (1.0, 1.0))
            out[variant] = iu.to_image(cv2.LUT(arr, self._lut(gain, gamma)))
        return out

    @staticmethod
    def _lut(gain: float, gamma: float) -> np.ndarray:
        x = np.arange(256, dtype=np.float32) / 255.0
        y = np.clip(gain * (x ** gamma), 0.0, 1.0) * 255.0
        return y.astype(np.uint8)


if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    OverexposedFeature().generate()
