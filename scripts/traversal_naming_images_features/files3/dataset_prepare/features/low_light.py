"""
============================================================
features/low_light.py
Dataset Feature Framework — Low-Light Feature
============================================================

Simulates underexposed / low-light capture by darkening each image with
a gain (multiplier < 1) and a gamma (> 1). Applied through a 256-entry
lookup table, so it is fast and exact.

Variants come from ``config.LOW_LIGHT_TYPES``. The (gain, gamma) pair for
each is a tunable class attribute in ``params``.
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


class LowLightFeature(FeatureGenerator):
    """Darkens images to mimic low-light conditions."""

    name = "low_light"
    variants = tuple(config.LOW_LIGHT_TYPES)

    # (gain, gamma) per severity; gain < 1 and gamma > 1 both darken.
    params: dict[str, tuple[float, float]] = {
        "mild": (0.70, 1.2),
        "moderate": (0.50, 1.5),
        "severe": (0.30, 2.0),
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
    LowLightFeature().generate()
