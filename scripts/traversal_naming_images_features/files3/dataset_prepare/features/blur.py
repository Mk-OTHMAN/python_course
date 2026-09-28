"""
============================================================
features/blur.py
Dataset Feature Framework — Blur Feature
============================================================

The blur feature. It only supplies image-processing logic: it declares
its ``name`` and ``variants`` and implements ``transform``. Traversal,
source merging, output naming, skip-on-existing, and saving all come
from ``FeatureGenerator``.

Seven variants (from ``config.BLUR_TYPES``):
    gaussian      - smooth Gaussian blur
    box           - simple averaging (mean) blur
    stack         - stack blur (fast, Gaussian-like; iterated box fallback)
    motion        - directional (linear) motion blur
    radial        - zoom / radial blur from the image centre
    heavy_radial  - stronger radial blur
    soften        - gentle edge-preserving smoothing (bilateral)

Tuning: every strength/size is a class attribute below, so a subclass or
a quick edit can retune the look without touching the algorithms.
"""

from __future__ import annotations

import os
import sys

# Allow running this file directly (python features/blur.py) by putting
# the framework root on the path. Not needed when launched via run.py.
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from PIL import Image

import config
import image_utils as iu
from feature_base import FeatureGenerator


class BlurFeature(FeatureGenerator):
    """Generates the seven blur variants for every source image."""

    name = "blurry"
    variants = tuple(config.BLUR_TYPES)

    # -- tunable parameters (edit freely) --
    gaussian_sigma: float = 3.0

    box_ksize: int = 7

    stack_ksize: int = 7
    stack_passes: int = 3

    motion_ksize: int = 15
    motion_angle: float = 45.0  # degrees

    radial_iterations: int = 12
    radial_strength: float = 0.12  # max zoom factor added

    heavy_radial_iterations: int = 20
    heavy_radial_strength: float = 0.30

    soften_diameter: int = 9
    soften_sigma_color: float = 60.0
    soften_sigma_space: float = 60.0

    # --------------------------------------------------------
    # The only method the framework requires
    # --------------------------------------------------------

    def transform(self, image: Image.Image) -> dict[str, Image.Image]:
        arr = iu.to_array(image)
        return {
            "gaussian": iu.to_image(self._gaussian(arr)),
            "box": iu.to_image(self._box(arr)),
            "stack": iu.to_image(self._stack(arr)),
            "motion": iu.to_image(self._motion(arr)),
            "radial": iu.to_image(
                self._radial(arr, self.radial_iterations, self.radial_strength)
            ),
            "heavy_radial": iu.to_image(
                self._radial(
                    arr, self.heavy_radial_iterations, self.heavy_radial_strength
                )
            ),
            "soften": iu.to_image(self._soften(arr)),
        }

    # --------------------------------------------------------
    # Algorithms (operate on RGB uint8 arrays)
    # --------------------------------------------------------

    def _gaussian(self, arr: np.ndarray) -> np.ndarray:
        return cv2.GaussianBlur(arr, ksize=(0, 0), sigmaX=self.gaussian_sigma)

    def _box(self, arr: np.ndarray) -> np.ndarray:
        return cv2.blur(arr, (self.box_ksize, self.box_ksize))

    def _stack(self, arr: np.ndarray) -> np.ndarray:
        # Use OpenCV's stackBlur when available (4.7+); otherwise
        # approximate it with several box-blur passes.
        if hasattr(cv2, "stackBlur"):
            k = self.stack_ksize | 1  # stackBlur needs an odd kernel
            return cv2.stackBlur(arr, (k, k))
        out = arr
        for _ in range(self.stack_passes):
            out = cv2.blur(out, (self.stack_ksize, self.stack_ksize))
        return out

    def _motion(self, arr: np.ndarray) -> np.ndarray:
        kernel = self._motion_kernel(self.motion_ksize, self.motion_angle)
        return cv2.filter2D(arr, ddepth=-1, kernel=kernel)

    @staticmethod
    def _motion_kernel(size: int, angle: float) -> np.ndarray:
        """A normalised line kernel rotated to ``angle`` degrees."""
        kernel = np.zeros((size, size), dtype=np.float32)
        kernel[size // 2, :] = 1.0
        centre = ((size - 1) / 2.0, (size - 1) / 2.0)
        rot = cv2.getRotationMatrix2D(centre, angle, 1.0)
        kernel = cv2.warpAffine(kernel, rot, (size, size))
        total = kernel.sum()
        return kernel / total if total else kernel

    @staticmethod
    def _radial(arr: np.ndarray, iterations: int, strength: float) -> np.ndarray:
        """Zoom/radial blur: average progressively scaled copies about the centre."""
        h, w = arr.shape[:2]
        centre = (w / 2.0, h / 2.0)
        acc = np.zeros((h, w, arr.shape[2]), dtype=np.float32)
        for i in range(iterations):
            scale = 1.0 + strength * (i / max(iterations - 1, 1))
            mat = cv2.getRotationMatrix2D(centre, 0.0, scale)
            acc += cv2.warpAffine(
                arr, mat, (w, h),
                flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_REFLECT,
            )
        return acc / iterations

    def _soften(self, arr: np.ndarray) -> np.ndarray:
        return cv2.bilateralFilter(
            arr,
            d=self.soften_diameter,
            sigmaColor=self.soften_sigma_color,
            sigmaSpace=self.soften_sigma_space,
        )


# ============================================================
# Standalone demo (writes into the real dataset from config)
# ============================================================

if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    BlurFeature().generate()
