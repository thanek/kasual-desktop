"""Wallpaper resolution for COSMIC, read from cosmic-config on disk.

cosmic-bg publishes nothing queryable, so its configuration is read the way it
reads it: one file per key under ``com.system76.CosmicBackground/v1``, with the
user's config directory layered over the system defaults. Resolved fresh on every
launch, so a wallpaper changed in COSMIC Settings is picked up on restart.

An entry names its image as ``source: Path("…")``, which may be a directory —
COSMIC's slideshow — and then the first image in alphanumeric order stands in for
it. ``source: Color(…)`` has no image at all and falls through to the static file
the other Wayland backends use.
"""

from __future__ import annotations

import os
import re

from collections.abc import Callable, Sequence
from pathlib import Path

from infrastructure.common.xdg import config_home, system_data_dirs
from infrastructure.linux.display.wallpaper import ImageFromSources, image_or_first_in_directory

_COMPONENT = "com.system76.CosmicBackground/v1"

_SOURCE_RE = re.compile(r'source:\s*Path\("([^"]+)"\)')
_OUTPUT_RE = re.compile(r'Output\("([^"]+)"\)')


class CosmicSystemWallpaper(ImageFromSources):
    _DESKTOP = "COSMIC"

    def _sources(self) -> Sequence[Callable[[], str | None]]:
        return (self._configured_image,)

    def _configured_image(self) -> str | None:
        for key in self._entry_keys():
            entry = self._read(key)
            if entry is None:
                continue
            match = _SOURCE_RE.search(entry)
            if match is None:
                continue
            image = image_or_first_in_directory(os.path.expanduser(match.group(1)))
            if image:
                return image
        return None

    def _entry_keys(self) -> list[str]:
        """The entry keys to try, most specific first: an entry per output listed
        in ``backgrounds`` unless ``same-on-all``, then the shared ``all``."""
        if (self._read("same-on-all") or "").strip() != "false":
            return ["all"]
        listed = self._read("backgrounds") or ""
        return [f"output.{name}" for name in _OUTPUT_RE.findall(listed)] + ["all"]

    def _read(self, key: str) -> str | None:
        for base in _config_dirs():
            try:
                return (base / _COMPONENT / key).read_text(encoding="utf-8")
            except OSError:
                continue
        return None


def _config_dirs() -> list[Path]:
    """Where cosmic-config looks: the user's own config, then the system defaults."""
    return [directory / "cosmic" for directory in (config_home(), *system_data_dirs())]
