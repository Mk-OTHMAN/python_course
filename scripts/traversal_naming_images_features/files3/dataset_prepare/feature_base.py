"""
============================================================
feature_base.py
Dataset Feature Framework — Feature Contract & Orchestration
============================================================

Every feature (blur, low_resolution, low_light, ...) subclasses
``FeatureGenerator``. The subclass only has to:

    1. set ``name``     -> the output folder name (must be in
                           config.GENERATED_FOLDERS),
    2. set ``variants`` -> the sub-folders it produces,
    3. implement ``transform(image)`` -> {variant_name: image}.

Everything else — walking the dataset, merging sources, skipping work
that is already done (Q4), naming, saving, and logging — is handled here
once, for all features.
"""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Sequence

from PIL import Image

import config
import image_utils as iu
from dataset_processor import DatasetProcessor, ImageTask

logger = logging.getLogger(__name__)


def _format_duration(seconds: float) -> str:
    """Human-readable H/M/S, e.g. 3725 -> '1h02m05s'."""
    seconds = int(max(seconds, 0))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h{minutes:02d}m{secs:02d}s"
    if minutes:
        return f"{minutes}m{secs:02d}s"
    return f"{secs}s"


class FeatureGenerator(ABC):
    """Base class for all dataset feature generators."""

    #: Output folder name, e.g. "blurry". Must be set by the subclass and
    #: must appear in ``config.GENERATED_FOLDERS``.
    name: str = ""

    #: Variant sub-folders produced under ``<style>/<name>/``.
    variants: Sequence[str] = ()

    def __init__(self, processor: Optional[DatasetProcessor] = None) -> None:
        if not self.name:
            raise ValueError(f"{type(self).__name__} must set a non-empty 'name'.")
        if self.name not in config.GENERATED_FOLDERS:
            raise ValueError(
                f"Feature name {self.name!r} must be listed in "
                f"config.GENERATED_FOLDERS so re-runs skip its own output."
            )
        if not self.variants:
            raise ValueError(
                f"{type(self).__name__} must declare at least one variant."
            )

        self.processor = processor or DatasetProcessor()
        self._variants_checked = False

    # --------------------------------------------------------
    # The one method a feature must implement
    # --------------------------------------------------------

    @abstractmethod
    def transform(self, image: Image.Image) -> dict[str, Image.Image]:
        """Produce one output image per variant for a single source image.

        Returns a mapping ``{variant_name: PIL.Image}``. Keys should match
        ``self.variants``. This is the only method a new feature writes.
        """
        raise NotImplementedError

    # --------------------------------------------------------
    # Orchestration (shared by every feature)
    # --------------------------------------------------------

    def generate(
        self,
        *,
        continue_on_error: bool = True,
        progress_every: int = 100,
    ) -> dict[str, int]:
        """Run this feature across the whole dataset, with progress logging."""
        stats = {
            "images": 0,
            "written": 0,
            "skipped_images": 0,
            "skipped_variants": 0,
            "errors": 0,
        }

        # Fail fast if coded naming is on but the location map isn't built.
        if config.NAMING_MODE == "coded" and not Path(config.LOCATION_MAP_PATH).exists():
            logger.error(
                "Naming mode is 'coded' but the location map is missing (%s).\n"
                "        Build it first:  python build_location_map.py --input <dataset root>\n"
                "        (or set NAMING_MODE = \"default\" in rename_map.py-driven config.py)",
                config.LOCATION_MAP_PATH,
            )
            return stats

        # Collect the work first so we can show a total and a live count.
        logger.info("Scanning dataset for %r ...", self.name)
        tasks = list(self.processor.iter_tasks(self.name))
        total = len(tasks)
        if total == 0:
            logger.warning(
                "No source images found under %s. Nothing to do.",
                self.processor.input_root,
            )
            return stats
        logger.info("Feature %r: %d source images to process.", self.name, total)

        start = time.time()
        last_log = start
        update_every_seconds = 3.0  # heartbeat cadence

        for i, task in enumerate(tasks, start=1):
            try:
                self._process_one(task, stats)
            except Exception:  # noqa: BLE001 - one bad image must not stop the run
                stats["errors"] += 1
                logger.exception("Failed to handle %s", task.image_path)
                if not continue_on_error:
                    raise

            # Time-based heartbeat with speed and ETA so long runs are legible.
            now = time.time()
            if i == total or (now - last_log) >= update_every_seconds:
                last_log = now
                elapsed = now - start
                rate = i / elapsed if elapsed > 0 else 0.0
                eta = (total - i) / rate if rate > 0 else 0.0
                logger.info(
                    "  %d/%d (%.0f%%) | %.1f img/s | elapsed %s | ETA %s | %d written",
                    i, total, 100.0 * i / total, rate,
                    _format_duration(elapsed), _format_duration(eta), stats["written"],
                )

        logger.info(
            "Feature %r complete: %d images, %d variants written, "
            "%d images skipped (already done), %d errors.",
            self.name,
            stats["images"],
            stats["written"],
            stats["skipped_images"],
            stats["errors"],
        )
        return stats

    def _process_one(self, task: ImageTask, stats: dict) -> None:
        """Generate every variant for one source image."""
        stats["images"] += 1

        # Where each variant will be written.
        targets = {v: iu.output_path_for(task, v) for v in self.variants}

        # Nothing to do if every variant already exists (Q4).
        if config.SKIP_EXISTING and all(p.exists() for p in targets.values()):
            stats["skipped_images"] += 1
            return

        image = iu.load_image(task.image_path)
        results = self.transform(image)
        self._check_variants(results)

        for variant, out_path in targets.items():
            out_image = results.get(variant)
            if out_image is None:
                logger.warning(
                    "Feature %r produced no image for variant %r on %s.",
                    self.name, variant, task.image_path.name,
                )
                continue
            if iu.save_image(out_image, out_path):
                stats["written"] += 1
            else:
                stats["skipped_variants"] += 1

    def _check_variants(self, results: dict[str, Image.Image]) -> None:
        """Warn once if transform output doesn't match declared variants."""
        if self._variants_checked:
            return
        declared, produced = set(self.variants), set(results)
        if declared - produced:
            logger.warning(
                "Feature %r: transform did not produce %s.",
                self.name, sorted(declared - produced),
            )
        if produced - declared:
            logger.warning(
                "Feature %r: transform produced undeclared variants %s (ignored).",
                self.name, sorted(produced - declared),
            )
        self._variants_checked = True
