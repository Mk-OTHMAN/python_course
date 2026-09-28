"""
============================================================
location_map.py
Dataset Feature Framework — Location & ID Code Map
============================================================

Backs the "coded" naming mode. It assigns:
  * a short LOCATION CODE (e.g. L00042) to each source/style folder, and
  * a global STATIC ID (e.g. 000432) to each original image — shared by
    every feature generated from that image.

The map is stored as JSON so both the naming (encode) and trace.py
(decode) use the exact same assignments. Codes are assigned in sorted
order, so rebuilding on an unchanged dataset yields identical codes.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Optional

import config

_TRAILING_INT = re.compile(r"(\d+)$")


def _counter(stem: str) -> str:
    match = _TRAILING_INT.search(stem)
    return match.group(1) if match else ""


class LocationMap:
    """Bidirectional map between real paths and short codes / static ids."""

    def __init__(
        self,
        root: Path,
        locations: dict[str, str],
        images: dict[str, dict],
    ) -> None:
        self.root = Path(root)
        self.locations = locations            # code       -> folder relpath
        self.images = images                  # static_id  -> {path, location, counter}
        self._code_by_folder = {v: k for k, v in locations.items()}
        self._id_by_image = {v["path"]: k for k, v in images.items()}

    # --------------------------------------------------------
    # Build
    # --------------------------------------------------------

    @classmethod
    def build(
        cls,
        root: Path,
        *,
        loc_prefix: str = "L",
        loc_width: int = 5,
        id_width: int = 6,
        existing: Optional["LocationMap"] = None,
    ) -> "LocationMap":
        """Build the map. If ``existing`` is given, KEEP its codes/ids and
        only append new ones for folders/images that aren't in it yet — so
        adding a category never reshuffles an already-generated one."""
        root = Path(root)
        folders: set[Path] = set()
        images: list[Path] = []

        for current, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in config.GENERATED_FOLDERS]
            cur = Path(current)
            if cur.name not in config.LEAF_FOLDERS:
                continue
            found = False
            for fname in files:
                path = cur / fname
                if path.suffix.lower() in config.IMAGE_EXTENSIONS:
                    images.append(path)
                    found = True
            if found:
                folders.add(cur)

        # Seed from the existing map (so its assignments are preserved).
        loc_map: dict[str, str] = dict(existing.locations) if existing else {}
        img_map: dict[str, dict] = dict(existing.images) if existing else {}
        code_by_folder = {v: k for k, v in loc_map.items()}
        id_by_image = {v["path"]: k for k, v in img_map.items()}

        def _next(existing_codes, prefix_len):
            nums = [int(c[prefix_len:]) for c in existing_codes if c[prefix_len:].isdigit()]
            return max(nums, default=0) + 1

        # Location codes — keep existing, append new (sorted for determinism).
        next_loc = _next(loc_map.keys(), len(loc_prefix))
        for folder in sorted(folders):
            rel = folder.relative_to(root).as_posix()
            if rel in code_by_folder:
                continue
            code = f"{loc_prefix}{next_loc:0{loc_width}d}"
            next_loc += 1
            loc_map[code] = rel
            code_by_folder[rel] = code

        # Static ids — keep existing, append new.
        next_id = _next(img_map.keys(), 0)
        for image in sorted(images):
            rel = image.relative_to(root).as_posix()
            if rel in id_by_image:
                continue
            folder_rel = image.parent.relative_to(root).as_posix()
            static_id = f"{next_id:0{id_width}d}"
            next_id += 1
            img_map[static_id] = {
                "path": rel,
                "location": code_by_folder.get(folder_rel, ""),
                "counter": _counter(image.stem),
            }

        return cls(root, loc_map, img_map)

    # --------------------------------------------------------
    # Persistence
    # --------------------------------------------------------

    def save(self, path: Path) -> None:
        data = {
            "root": str(self.root),
            "locations": self.locations,
            "images": self.images,
        }
        Path(path).write_text(json.dumps(data, indent=2))

    @classmethod
    def load(cls, path: Path) -> "LocationMap":
        data = json.loads(Path(path).read_text())
        return cls(
            Path(data.get("root", ".")),
            data.get("locations", {}),
            data.get("images", {}),
        )

    # --------------------------------------------------------
    # Encode (used while generating)
    # --------------------------------------------------------

    def _relpath(self, path: Path) -> Optional[str]:
        try:
            return Path(path).resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return None

    def location_code(self, image_path: Path) -> Optional[str]:
        rel = self._relpath(image_path)
        if rel is None:
            return None
        folder_rel = Path(rel).parent.as_posix()
        return self._code_by_folder.get(folder_rel)

    def image_id(self, image_path: Path) -> Optional[str]:
        rel = self._relpath(image_path)
        return self._id_by_image.get(rel) if rel else None

    # --------------------------------------------------------
    # Decode (used by trace.py)
    # --------------------------------------------------------

    def decode_location(self, code: str) -> Optional[str]:
        return self.locations.get(code)

    def decode_image(self, static_id: str) -> Optional[dict]:
        return self.images.get(static_id)
