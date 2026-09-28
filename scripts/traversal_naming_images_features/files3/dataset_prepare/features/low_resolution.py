"""
============================================================
features/low_resolution.py
Dataset Feature Framework — Low-Resolution Feature
============================================================

Produces a copy of each image at a set of fixed target resolutions
(from ``config.LOW_RESOLUTION_TYPES``, e.g. 24x24 ... 2048x2048). Each
output file has exactly the labelled pixel dimensions.

Two modes (class attribute ``preserve_aspect_ratio``):
  * False (default) - resize straight to WxH (may stretch non-square
    images to a square).
  * True            - scale to fit inside WxH keeping the aspect ratio,
    then pad to WxH with ``pad_color``.

Interpolation is chosen automatically: area when shrinking, cubic when
enlarging.
"""

from __future__ import annotations

import os
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from PIL import Image

import config
import image_utils as iu
from feature_base import FeatureGenerator


class LowResolutionFeature(FeatureGenerator):
    """Resizes each image to a set of fixed target resolutions."""

    name = "low_resolution"
    variants = tuple(config.LOW_RESOLUTION_TYPES)

    # -- tunable parameters (edit freely) --
    preserve_aspect_ratio: bool = False           # True -> fit + pad instead of stretch
    pad_color: tuple[int, int, int] = (0, 0, 0)   # used only when padding

    def transform(self, image: Image.Image) -> dict[str, Image.Image]:
        arr = iu.to_array(image)
        return {
            variant: iu.to_image(self._resize(arr, *self._target_size(variant)))
            for variant in self.variants
        }

    def _resize(self, arr: np.ndarray, target_w: int, target_h: int) -> np.ndarray:
        if self.preserve_aspect_ratio:
            return self._resize_pad(arr, target_w, target_h)
        return self._resize_exact(arr, target_w, target_h)

    @staticmethod
    def _interpolation(src_w: int, src_h: int, dst_w: int, dst_h: int) -> int:
        """Area for shrinking, cubic for enlarging."""
        return cv2.INTER_AREA if dst_w * dst_h < src_w * src_h else cv2.INTER_CUBIC

    def _resize_exact(self, arr: np.ndarray, target_w: int, target_h: int) -> np.ndarray:
        h, w = arr.shape[:2]
        interp = self._interpolation(w, h, target_w, target_h)
        return cv2.resize(arr, (target_w, target_h), interpolation=interp)

    def _resize_pad(self, arr: np.ndarray, target_w: int, target_h: int) -> np.ndarray:
        h, w = arr.shape[:2]
        scale = min(target_w / w, target_h / h)
        new_w = max(1, round(w * scale))
        new_h = max(1, round(h * scale))
        interp = self._interpolation(w, h, new_w, new_h)
        resized = cv2.resize(arr, (new_w, new_h), interpolation=interp)

        canvas = np.full((target_h, target_w, arr.shape[2]), self.pad_color, dtype=np.uint8)
        y0 = (target_h - new_h) // 2
        x0 = (target_w - new_w) // 2
        canvas[y0:y0 + new_h, x0:x0 + new_w] = resized
        return canvas

    @staticmethod
    def _target_size(variant: str) -> tuple[int, int]:
        """Parse 'WxH' (or a single N for square) from a variant label."""
        numbers = re.findall(r"\d+", variant)
        if len(numbers) >= 2:
            return int(numbers[0]), int(numbers[1])
        if len(numbers) == 1:
            side = int(numbers[0])
            return side, side
        raise ValueError(f"Cannot parse a target size from variant {variant!r}.")


# ============================================================
# Standalone demo (writes into the real dataset from config)
# ============================================================

if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    LowResolutionFeature().generate()
