"""
============================================================
features/compression.py
Dataset Feature Framework — Compression Feature
============================================================

Simulates JPEG compression artifacts. Each image is JPEG-encoded at a
low quality and decoded back in memory, so the artifacts are baked into
the pixels. The file is then saved in the dataset's original format
(webp/png/jpg) with the artifacts preserved — no format change needed.

Variants come from ``config.COMPRESSION_TYPES``; the number in each label
(e.g. "q20") is the JPEG quality, parsed automatically.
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


class CompressionFeature(FeatureGenerator):
    """Bakes JPEG compression artifacts into images at set quality levels."""

    name = "compression"
    variants = tuple(config.COMPRESSION_TYPES)

    def transform(self, image: Image.Image) -> dict[str, Image.Image]:
        arr = iu.to_array(image)
        return {
            variant: iu.to_image(self._jpeg_roundtrip(arr, self._quality(variant)))
            for variant in self.variants
        }

    @staticmethod
    def _jpeg_roundtrip(arr: np.ndarray, quality: int) -> np.ndarray:
        # Convert to BGR so OpenCV's JPEG chroma handling is colour-correct.
        bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        ok, encoded = cv2.imencode(
            ".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)]
        )
        if not ok:
            return arr
        decoded = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
        return cv2.cvtColor(decoded, cv2.COLOR_BGR2RGB)

    @staticmethod
    def _quality(variant: str) -> int:
        digits = "".join(ch for ch in variant if ch.isdigit())
        return int(digits) if digits else 75


if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    CompressionFeature().generate()
