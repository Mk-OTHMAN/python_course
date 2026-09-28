"""
============================================================
image_utils.py
Dataset Feature Framework — Shared Image Helpers
============================================================

Small, pure, reusable helpers used by every feature:

  * counter extraction from the original filename,
  * output-name construction (the flexible, config-driven part),
  * image loading,
  * skip-aware saving (Q4).

Naming is intentionally centralised here and controlled by
``config.FEATURE_NAME_KEYS``. To change how generated files are named,
edit that tuple in config.py — you should not need to touch this file.
For deeper changes, ``build_output_name`` is the single function to edit.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image

import config
from dataset_processor import ImageTask

logger = logging.getLogger(__name__)

# Extensions where PIL's ``quality`` argument is meaningful.
_LOSSY_EXTENSIONS = {".jpg", ".jpeg", ".webp"}

# Trailing integer in a filename stem, e.g. "..._gaussian_17" -> "17".
_TRAILING_INT = re.compile(r"(\d+)$")


# ============================================================
# Filename helpers
# ============================================================

def _sanitize_segment(segment: str) -> str:
    """Trim a name segment and, if configured, normalise whitespace."""
    segment = segment.strip()
    if config.NAME_NORMALIZE_WHITESPACE and segment:
        sep = config.NAME_SEPARATOR
        segment = re.sub(r"\s+", sep, segment)
        segment = re.sub(re.escape(sep) + r"{2,}", sep, segment)
    return segment


def extract_counter(image_path: Path) -> str:
    """Return the trailing image counter from the filename.

    Falls back to the sanitised full stem if no trailing number exists,
    so generated names stay unique even for oddly named inputs.
    """
    stem = image_path.stem
    match = _TRAILING_INT.search(stem)
    if match:
        return match.group(1)
    logger.warning(
        "No trailing counter in %r; using full stem to stay unique.",
        image_path.name,
    )
    return _sanitize_segment(stem)


# Location keys that the path walk replaces (everything from the dataset
# root down to the item). "source" is included because the profile/source
# folder is trimmed off the path along with the style folder.
_LOCATION_KEYS = ("category", "subcategory", "item", "source")


def location_segments_from_path(task: ImageTask) -> Optional[list[str]]:
    """Directory chain from the dataset root down to the item folder, in order.

    Walks ``task.image_path`` relative to the dataset root and trims the
    trailing source/style folders — identified structurally (config Q2 /
    ``ITEM_PREFIXES``), never by hard-coded names — so EVERY location level
    is preserved, including extra levels such as a sub-subcategory
    (``Bags/Prayer_beads/Item-1``) that the fixed category/subcategory/item
    fields cannot represent.

    Each raw folder name is passed through the rename schema so path-derived
    segments match the canonical names used everywhere else.

    Returns ``None`` if the path cannot be made relative to the root, so the
    caller can fall back to the field-based name.
    """
    root = (
        getattr(task, "input_root", None)
        or getattr(task, "root", None)
        or config.INPUT_ROOT
    )
    try:
        rel = task.image_path.resolve().relative_to(Path(root).resolve())
    except (ValueError, TypeError, OSError):
        return None

    dir_parts = list(rel.parts[:-1])   # drop the filename itself
    if not dir_parts:
        return None

    # The image lives directly inside its style (leaf) folder, so the last
    # directory is the style — added to the name separately. Below the item
    # there may also be a source/profile folder (Q2): it exists only when the
    # folder two levels above the image starts with an item prefix. Trim the
    # style (and the source when present) so the chain ends at the item.
    prefixes = tuple(p.lower() for p in config.ITEM_PREFIXES)
    if len(dir_parts) >= 3 and dir_parts[-3].lower().startswith(prefixes):
        location = dir_parts[:-2]      # drop source + style
    else:
        location = dir_parts[:-1]      # irregular unit: drop style only

    try:                               # canonicalise names via the schema
        import rename_map as schema
        location = [schema.resolve(p) for p in location]
    except Exception:
        pass
    return location


def build_output_name(
    task: ImageTask,
    variant: str,
    *,
    counter: Optional[str] = None,
    keys: Optional[tuple[str, ...]] = None,
    separator: Optional[str] = None,
) -> str:
    """Build a generated image filename from structured fields.

    Layout is driven by ``config.FEATURE_NAME_KEYS`` (overridable via
    ``keys``). Empty segments and consecutive duplicates are dropped; the
    counter and original extension are always appended last.

    When ``config.NAMING_MODE == "traceable"`` this instead returns
    ``<original stem>__<feature>_<variant>.<ext>`` (see build_traceable_name).
    """
    if config.NAMING_MODE == "coded":
        return build_coded_name(task, variant, counter=counter, separator=separator)
    if config.NAMING_MODE == "traceable":
        return build_traceable_name(task, variant, counter=counter, separator=separator)

    keys = keys if keys is not None else config.FEATURE_NAME_KEYS
    separator = separator if separator is not None else config.NAME_SEPARATOR
    if counter is None:
        counter = extract_counter(task.image_path)

    # If the style folder is dropped from the output path (NEST_UNDER_STYLE
    # False), put the style into the NAME so Iconic/Natural don't collide.
    if not getattr(config, "NEST_UNDER_STYLE", True) and "style" not in keys:
        keys = list(keys)
        keys.insert(keys.index("feature") if "feature" in keys else len(keys), "style")

    values = {
        "category": task.category,
        "subcategory": task.subcategory,
        "item": task.item,
        "source": task.source,
        "style": task.style,
        "feature": task.feature,
        "variant": variant,
    }

    # Build the ordered raw segments. With NAME_FROM_PATH the location part
    # (root -> item) comes from the actual directory path so no level is
    # dropped; the remaining keys (style, feature, variant, ...) are appended
    # from their fields. Otherwise use the fixed fields for every key.
    location = (
        location_segments_from_path(task)
        if getattr(config, "NAME_FROM_PATH", False)
        else None
    )
    if location is not None:
        tail = [values.get(k, "") for k in keys if k not in _LOCATION_KEYS]
        raw_segments = list(location) + tail
    else:
        raw_segments = [values.get(k, "") for k in keys]

    segments: list[str] = []
    for raw in raw_segments:
        segment = _sanitize_segment(raw)
        # Drop empties and collapse consecutive duplicates.
        if segment and (not segments or segments[-1] != segment):
            segments.append(segment)
    segments.append(str(counter))

    return separator.join(segments) + task.image_path.suffix.lower()


def build_traceable_name(
    task: ImageTask,
    variant: str,
    *,
    counter: Optional[str] = None,
    separator: Optional[str] = None,
) -> str:
    """Readable, traceable name: ``<original stem>__<feature>_<variant>.<ext>``.

    The part before TRACE_SEPARATOR reproduces the original image's stem
    (category_subcategory_item_source_style_counter), so a generated image
    points straight back to its source — including which source folder it
    came from, even after the feature merged many sources together.
    """
    separator = separator if separator is not None else config.NAME_SEPARATOR
    trace_sep = config.TRACE_SEPARATOR
    if counter is None:
        counter = extract_counter(task.image_path)

    origin_fields = [task.category, task.subcategory, task.item, task.source, task.style]
    origin: list[str] = []
    for field in origin_fields:
        segment = _sanitize_segment(field)
        if segment and (not origin or origin[-1] != segment):
            origin.append(segment)
    origin.append(str(counter))

    feature_part = separator.join(
        s for s in (_sanitize_segment(task.feature), _sanitize_segment(variant)) if s
    )
    return (
        separator.join(origin)
        + trace_sep
        + feature_part
        + task.image_path.suffix.lower()
    )


# Cached location map for coded naming (loaded once).
_LOCATION_MAP = None


def _location_map():
    """Load the location map once, or fail with a helpful message."""
    global _LOCATION_MAP
    if _LOCATION_MAP is None:
        from location_map import LocationMap
        path = Path(config.LOCATION_MAP_PATH)
        if not path.exists():
            raise RuntimeError(
                f"Coded naming needs the location map at '{path}'. "
                f"Build it first:  python build_location_map.py"
            )
        _LOCATION_MAP = LocationMap.load(path)
    return _LOCATION_MAP


def build_coded_name(
    task: ImageTask,
    variant: str,
    *,
    counter: Optional[str] = None,
    separator: Optional[str] = None,
) -> str:
    """Coded name: ``<location_code>_<feature>_<variant>_<static_id>.<ext>``.

    The location code and static id are looked up in the location map, so a
    generated image decodes back to its source folder and original image via
    trace.py. The static id is shared by every feature of the same original.
    """
    separator = separator if separator is not None else config.NAME_SEPARATOR
    location_map = _location_map()
    code = location_map.location_code(task.image_path)
    static_id = location_map.image_id(task.image_path)
    if code is None or static_id is None:
        raise RuntimeError(
            f"'{task.image_path}' is not in the location map. Rebuild it:  "
            f"python build_location_map.py"
        )

    parts = [code, _sanitize_segment(task.feature), _sanitize_segment(variant), static_id]
    return separator.join(p for p in parts if p) + task.image_path.suffix.lower()


def output_path_for(
    task: ImageTask,
    variant: str,
    *,
    counter: Optional[str] = None,
) -> Path:
    """Full path for one generated variant: ``<output_dir>/<variant>/<name>``."""
    name = build_output_name(task, variant, counter=counter)
    return task.output_dir / variant / name


# ============================================================
# Image I/O
# ============================================================

def load_image(image_path: Path, mode: Optional[str] = "RGB") -> Image.Image:
    """Open an image, converting to ``mode`` (default RGB). Pass mode=None to keep original."""
    image = Image.open(image_path)
    return image.convert(mode) if mode else image


def to_array(image: Image.Image) -> np.ndarray:
    """PIL image -> contiguous RGB uint8 array (H, W, 3), for OpenCV/NumPy features."""
    return np.ascontiguousarray(np.asarray(image.convert("RGB"), dtype=np.uint8))


def to_image(array: np.ndarray) -> Image.Image:
    """RGB array -> PIL image, clamping and casting back to uint8."""
    return Image.fromarray(np.clip(array, 0, 255).astype(np.uint8), mode="RGB")


def ensure_dir(folder: Path) -> None:
    """Create ``folder`` (and parents) if it does not already exist."""
    folder.mkdir(parents=True, exist_ok=True)


def save_image(
    image: Image.Image,
    output_path: Path,
    *,
    quality: Optional[int] = None,
    skip_existing: Optional[bool] = None,
) -> bool:
    """Save ``image`` to ``output_path``.

    Returns True if written, False if skipped because the file already
    existed and skip-existing is on (Q4).
    """
    skip_existing = config.SKIP_EXISTING if skip_existing is None else skip_existing
    if skip_existing and output_path.exists():
        return False

    ensure_dir(output_path.parent)

    save_kwargs: dict = {}
    if output_path.suffix.lower() in _LOSSY_EXTENSIONS:
        save_kwargs["quality"] = config.SAVE_QUALITY if quality is None else quality

    image.save(output_path, **save_kwargs)
    return True
