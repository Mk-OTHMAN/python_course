"""
============================================================
dataset_processor.py
Dataset Feature Framework — Traversal Engine
============================================================

The traversal engine walks the dataset and turns it into a stream of
``ImageTask`` objects. It is the one place that understands the folder
layout; features never touch the filesystem structure.

Key properties
--------------
* Read-only. This module NEVER creates, moves, or deletes anything in
  the dataset. It only reads and computes output paths. Writing is the
  job of ``feature_base`` and the features themselves.
* Structure-agnostic above the style folders. It only knows the fixed
  ``Iconic`` / ``Natural`` leaf names and the ``Item-`` prefix. Category,
  subcategory, item, and source names are all discovered.
* Merge-correct. Every source folder that feeds a given
  ``<item>/<style>`` is collapsed into a single output folder, so images
  from ``Clear/Iconic``, ``Busy/Iconic`` ... all land in
  ``<Item>/Iconic/<feature>/``.

Classification rule (Q2)
------------------------
For a style folder ``L`` (named Iconic/Natural) with holder ``H = L.parent``:

  * If ``H``'s parent is an ``Item-`` folder, then ``H`` is a *source*
    and the item unit is ``H.parent``. Output merges up to
    ``<H.parent>/<style>/<feature>``.
  * Otherwise ``H`` *is* the item unit (the irregular ``multiple_*`` /
    ``Multiple*`` folders) and output nests at ``<H>/<style>/<feature>``.

This single test correctly separates a real source named ``Multiple``
(``Item-1/Multiple/`` -> source) from an item unit named ``Multiple_rings``
(``Rings/Multiple_rings/`` -> unit), without inspecting source names.
"""

from __future__ import annotations

import logging
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Optional

import config

logger = logging.getLogger(__name__)

# --- Tolerances for messy real-world folder names --------------------------
# Item folders: "Item-1", "Item_100", "item 3", or a plain number like "100".
# (Does NOT match a wrapper folder called "Items", which has no digit.)
_ITEM_RE = re.compile(r"^item[-_ ]?\d", re.IGNORECASE)

# Style folders: any spelling/case maps to the canonical Iconic / Natural.
_STYLE_ALIASES = {
    "iconic": "Iconic",
    "icon": "Iconic",
    "natural": "Natural",
    "n": "Natural",
}


def canonical_style(name: str) -> Optional[str]:
    """Return 'Iconic'/'Natural' for any style-folder spelling, else None."""
    key = name.strip().lower()
    if key in _STYLE_ALIASES:
        return _STYLE_ALIASES[key]
    for leaf in config.LEAF_FOLDERS:          # honor configured style names too
        if key == leaf.lower():
            return leaf
    return None


# ============================================================
# Task object
# ============================================================

@dataclass(frozen=True)
class ImageTask:
    """A single source image plus everything needed to place its output.

    A feature receives this and only has to produce transformed images;
    it uses these fields (via ``image_utils``) to name and save them.
    """

    image_path: Path      # absolute path to the original image
    category: str         # e.g. "Jewelry"
    subcategory: str      # e.g. "Rings" ("" for category-level units)
    item: str             # item-unit folder name, e.g. "Item-1"
    style: str            # "Iconic" or "Natural"
    source: str           # source folder name, e.g. "Clear" (holder name)
    feature: str          # feature output name, e.g. "blurry"
    output_dir: Path      # <style_dir>/<feature>; variants nest under here


class _LeafContext(NamedTuple):
    """Resolved placement info for one style folder (before mirroring)."""

    style_dir_in_place: Path  # <item_unit>/<style> inside the dataset
    category: str
    subcategory: str
    item: str
    source: str
    style: str


Handler = Callable[[ImageTask], None]


# ============================================================
# Processor
# ============================================================

class DatasetProcessor:
    """Walks the dataset and yields :class:`ImageTask` objects."""

    def __init__(
        self,
        input_root: Optional[Path] = None,
        output_root: Optional[Path] = None,
        include: Optional[set[str]] = None,
        exclude: Optional[set[str]] = None,
        exclude_contains: Optional[set[str]] = None,
    ) -> None:
        self.input_root: Path = Path(input_root or config.INPUT_ROOT)

        # Optional filters: only process (include) / skip (exclude) tasks
        # whose category, subcategory, or item matches one of these names
        # (case-insensitive). None/empty means "no filter".
        self._include = {n.lower() for n in include} if include else set()
        self._exclude = {n.lower() for n in exclude} if exclude else set()
        # Substring skips: skip a task if any of category/subcategory/item/
        # SOURCE contains one of these (e.g. "multiple" -> all Multiple* cases).
        self._exclude_contains = (
            {n.lower() for n in exclude_contains} if exclude_contains else set()
        )

        # ``output_root`` defaults to the config value. ``None`` means
        # "write in place" (Q3).
        if output_root is None:
            output_root = config.OUTPUT_ROOT
        self.output_root: Optional[Path] = (
            Path(output_root) if output_root is not None else None
        )

        # If the output root lives inside the input root, remember it so
        # the walk never descends into previously generated output.
        self._output_guard: Optional[Path] = None
        if self.output_root is not None:
            try:
                self.output_root.relative_to(self.input_root)
                self._output_guard = self.output_root
            except ValueError:
                self._output_guard = None

    # --------------------------------------------------------
    # Public API
    # --------------------------------------------------------

    def iter_tasks(self, feature_name: str) -> Iterator[ImageTask]:
        """Yield one :class:`ImageTask` per source image for ``feature_name``."""
        if feature_name not in config.GENERATED_FOLDERS:
            raise ValueError(
                f"Feature output name {feature_name!r} is not in "
                f"config.GENERATED_FOLDERS. Add it there so re-runs skip "
                f"its own output."
            )
        if not self.input_root.exists():
            raise FileNotFoundError(f"INPUT_ROOT does not exist: {self.input_root}")

        for leaf in self._walk(self.input_root):
            yield from self._leaf_to_tasks(leaf, feature_name)

    def run(
        self,
        feature_name: str,
        handler: Handler,
        *,
        continue_on_error: bool = True,
    ) -> dict[str, int]:
        """Drive ``handler`` over every task, isolating per-image errors."""
        processed = 0
        errors = 0
        for task in self.iter_tasks(feature_name):
            try:
                handler(task)
                processed += 1
            except Exception:  # noqa: BLE001 - one bad image must not stop the run
                errors += 1
                logger.exception("Failed to handle %s", task.image_path)
                if not continue_on_error:
                    raise
        logger.info(
            "Feature %r: %d images handled, %d errors.",
            feature_name, processed, errors,
        )
        return {"processed": processed, "errors": errors}

    def summarize(self, feature_name: str) -> tuple[list[ImageTask], Counter]:
        """Dry-run helper: return all tasks and a per-output-folder count.

        Writes nothing. Useful for verifying traversal before generating.
        """
        tasks = list(self.iter_tasks(feature_name))
        per_output: Counter = Counter(str(t.output_dir) for t in tasks)
        return tasks, per_output

    # --------------------------------------------------------
    # Traversal
    # --------------------------------------------------------

    def _walk(self, folder: Path) -> Iterator[Path]:
        """Yield every style folder (Iconic/Natural) at or below ``folder``."""
        name = folder.name

        # Never descend into generated output.
        if name in config.GENERATED_FOLDERS:
            return
        if self._output_guard is not None and folder == self._output_guard:
            return

        # A style folder is a leaf: yield it and stop; its children are
        # images or generated sub-folders, not more style folders.
        if canonical_style(name) is not None:
            yield folder
            return

        try:
            children = sorted(folder.iterdir())
        except (PermissionError, FileNotFoundError, NotADirectoryError) as exc:
            logger.warning("Skipping unreadable folder %s: %s", folder, exc)
            return

        for child in children:
            if child.is_dir():
                yield from self._walk(child)

    def _passes_filter(self, ctx: "_LeafContext") -> bool:
        """Honor --only / --ignore / --no-multiple against the task's names."""
        names = {ctx.category.lower(), ctx.subcategory.lower(), ctx.item.lower()}
        if self._exclude and (names & self._exclude):
            return False
        if self._include and not (names & self._include):
            return False
        if self._exclude_contains:
            # also check the source/profile so the "Multiple" profile is caught
            haystack = names | {ctx.source.lower()}
            for needle in self._exclude_contains:
                if any(needle in name for name in haystack):
                    return False
        return True

    def _leaf_to_tasks(self, leaf: Path, feature_name: str) -> Iterator[ImageTask]:
        """Turn one style folder into image tasks (direct image files only)."""
        ctx = self._classify(leaf)
        if not self._passes_filter(ctx):
            return
        output_dir = self._mirror(ctx.style_dir_in_place) / feature_name

        for image in sorted(leaf.iterdir()):
            if image.is_file() and image.suffix.lower() in config.IMAGE_EXTENSIONS:
                yield ImageTask(
                    image_path=image,
                    category=ctx.category,
                    subcategory=ctx.subcategory,
                    item=ctx.item,
                    style=ctx.style,
                    source=ctx.source,
                    feature=feature_name,
                    output_dir=output_dir,
                )

    def _classify(self, leaf: Path) -> _LeafContext:
        """Resolve item unit, source, and in-place output style dir (Q2)."""
        holder = leaf.parent
        style = canonical_style(leaf.name) or leaf.name   # Icon/icon -> Iconic

        if self._is_item_folder(holder.parent.name):
            # Normal shape: holder is a source, item unit is one level up.
            item_unit = holder.parent
        else:
            # Irregular shape: holder is itself the item unit.
            item_unit = holder

        source = holder.name

        # Category / subcategory are read from the item unit's position.
        try:
            parts = item_unit.relative_to(self.input_root).parts
        except ValueError:
            parts = ()
        category = parts[0] if len(parts) >= 1 else ""
        subcategory = parts[1] if len(parts) >= 2 else ""

        # Where the feature output goes:
        #   MERGE_PROFILES = False -> inside this profile's style folder
        #                             (e.g. Item-1/Clear/Iconic/<feature>/...)
        #   MERGE_PROFILES = True  -> merged at the item level, canonical style
        #                             (e.g. Item-1/Iconic/<feature>/...)
        if getattr(config, "MERGE_PROFILES", False):
            if getattr(config, "NEST_UNDER_STYLE", True):
                style_dir_in_place = item_unit / style   # Item/<style>/<feature>
            else:
                style_dir_in_place = item_unit           # Item/<feature> (no style dir)
        else:
            style_dir_in_place = leaf

        return _LeafContext(
            style_dir_in_place=style_dir_in_place,
            category=category,
            subcategory=subcategory,
            item=item_unit.name,
            source=source,
            style=style,
        )

    # --------------------------------------------------------
    # Helpers
    # --------------------------------------------------------

    @staticmethod
    def _is_item_folder(name: str) -> bool:
        """True if ``name`` is an item folder.

        Matches 'Item-1', 'Item_100', 'item 3', a plain number like '100',
        or any configured prefix. A wrapper folder like 'Items' (no digit)
        is NOT matched.
        """
        if name.isdigit():
            return True
        if _ITEM_RE.match(name):
            return True
        lowered = name.lower()
        return any(lowered.startswith(p.lower()) for p in config.ITEM_PREFIXES)

    def _mirror(self, path: Path) -> Path:
        """Apply OUTPUT_ROOT (Q3). In-place when OUTPUT_ROOT is None."""
        if self.output_root is None:
            return path
        return self.output_root / path.relative_to(self.input_root)


# ============================================================
# Dry-run entry point (no writes) — verifies traversal
# ============================================================

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    processor = DatasetProcessor()
    feature = "blurry"

    tasks, per_output = processor.summarize(feature)

    print(f"\nImages that would be processed for '{feature}': {len(tasks)}")
    print(f"Distinct output folders: {len(per_output)}\n")

    print("Sample of output folders (image count -> path):")
    for path, count in list(per_output.items())[:15]:
        print(f"  {count:5d}  {path}")

    print("\nSample tasks (source -> merged output):")
    for task in tasks[:8]:
        print(
            f"  {task.item}/{task.style}  "
            f"<- {task.source}/{task.image_path.name}  ->  {task.output_dir}"
        )
