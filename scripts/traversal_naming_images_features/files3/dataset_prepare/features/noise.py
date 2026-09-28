"""
============================================================
features/noise.py
Dataset Feature Framework — Noise Feature
============================================================

Adds several kinds of image noise. Variants come from
``config.NOISE_TYPES``; each maps to one noise generator below.

Tunable strengths are class attributes. Pass ``seed`` to the constructor
for reproducible noise; by default each run is random.
"""

from __future__ import annotations

import logging
import os
import sys
from typing import Optional

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from PIL import Image

import config
import image_utils as iu
from dataset_processor import DatasetProcessor
from feature_base import FeatureGenerator

logger = logging.getLogger(__name__)


class NoiseFeature(FeatureGenerator):
    """Adds gaussian, salt-and-pepper, speckle, or poisson noise."""

    name = "noise"
    variants = tuple(config.NOISE_TYPES)

    # -- tunable parameters (edit freely) --
    gaussian_sigma: float = 25.0        # std-dev in 0-255 units
    salt_pepper_amount: float = 0.02    # fraction of pixels per side (salt & pepper)
    speckle_sigma: float = 0.15         # multiplicative noise std-dev

    def __init__(self, processor: Optional[DatasetProcessor] = None, seed: Optional[int] = None) -> None:
        super().__init__(processor)
        self._rng = np.random.default_rng(seed)

    def transform(self, image: Image.Image) -> dict[str, Image.Image]:
        arr = iu.to_array(image).astype(np.float32)
        makers = {
            "gaussian": self._gaussian,
            "salt_pepper": self._salt_pepper,
            "speckle": self._speckle,
            "poisson": self._poisson,
        }
        out: dict[str, Image.Image] = {}
        for variant in self.variants:
            maker = makers.get(variant)
            if maker is None:
                logger.warning("NoiseFeature has no generator for variant %r.", variant)
                continue
            out[variant] = iu.to_image(maker(arr))
        return out

    def _gaussian(self, arr: np.ndarray) -> np.ndarray:
        return arr + self._rng.normal(0.0, self.gaussian_sigma, arr.shape)

    def _speckle(self, arr: np.ndarray) -> np.ndarray:
        return arr + arr * self._rng.normal(0.0, self.speckle_sigma, arr.shape)

    def _poisson(self, arr: np.ndarray) -> np.ndarray:
        return self._rng.poisson(np.clip(arr, 0, None)).astype(np.float32)

    def _salt_pepper(self, arr: np.ndarray) -> np.ndarray:
        out = arr.copy()
        selector = self._rng.random(arr.shape[:2])
        out[selector < self.salt_pepper_amount] = 0.0
        out[selector > 1.0 - self.salt_pepper_amount] = 255.0
        return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    NoiseFeature().generate()
