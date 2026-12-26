"""Wallpaper resolution for wlroots compositors (Sway, Hyprland, Wayfire).

Resolved fresh on every Kasual launch, so a wallpaper changed in the compositor
is picked up on the next restart. When no wallpaper daemon reports one and no
known convention file holds it, it falls back to the static ``<config>/wallpaper``
file, and on Hyprland then to the compositor's own built-in wallpaper.
"""

from __future__ import annotations

import configparser
import logging
import os
import re
from collections.abc import Callable, Sequence
from pathlib import Path

from domain.shell.wallpaper import Wallpaper
from infrastructure.common.xdg import config_home, data_dirs
from infrastructure.linux import cli
from infrastructure.linux.display.wallpaper import (
    ImageFromSources, image_or_first_in_directory, pcmanfm_image,
)
from infrastructure.wlroots import hyprctl
from infrastructure.wlroots.sway_config import config_lines, read_config, user_config_dir

logger = logging.getLogger(__name__)

_HYDE_CURRENT = "hypr/wallpaper_effects/.wallpaper_current"
_HYPRLAND_BUILTIN_WALLPAPERS = ("wall0.png", "wall1.png", "wall2.png")
_STEADY_STAND_IN_FOR_RANDOM_BUILTIN = "wall0.png"


class HyprlandWallpaper(ImageFromSources):
    _DESKTOP = "Hyprland"

    def current(self) -> Wallpaper | None:
        return super().current() or self._builtin_wallpaper()

    def _sources(self) -> Sequence[Callable[[], str | None]]:
        return (self._swww_path, self._awww_path, self._hyprpaper_path, self._hyde_path)

    def _swww_path(self) -> str | None:
        return _first_file_after("image: ", ["swww", "query"])

    def _awww_path(self) -> str | None:
        return _first_file_after("image: ", ["awww", "query"])

    def _hyprpaper_path(self) -> str | None:
        return _first_file_after("=", ["hyprctl", "hyprpaper", "listactive"])

    def _hyde_path(self) -> str | None:
        current = config_home() / _HYDE_CURRENT
        return str(current) if current.is_file() else None

    def _builtin_wallpaper(self) -> Wallpaper | None:
        if self._option("misc:disable_hyprland_logo", "bool"):
            return None
        path = _hypr_data_file(self._builtin_wallpaper_name())
        if path is None:
            return None
        logger.info("Hyprland built-in wallpaper: %s", path)
        return Wallpaper(image_path=path)

    def _builtin_wallpaper_name(self) -> str:
        forced = self._option("misc:force_default_wallpaper", "int")
        if forced in range(len(_HYPRLAND_BUILTIN_WALLPAPERS)):
            return _HYPRLAND_BUILTIN_WALLPAPERS[forced]
        return _STEADY_STAND_IN_FOR_RANDOM_BUILTIN

    def _option(self, name: str, kind: str) -> int | bool | None:
        return hyprctl.option(name, log_level=logging.DEBUG).get(kind)


def _first_file_after(marker: str, query: list[str]) -> str | None:
    for line in (cli.output(query, log_level=logging.DEBUG) or "").splitlines():
        _, _, path = line.partition(marker)
        if os.path.isfile(path.strip()):
            return path.strip()
    return None


def _hypr_data_file(name: str) -> str | None:
    candidates = (directory / "hypr" / name for directory in data_dirs())
    return next((str(candidate) for candidate in candidates if candidate.is_file()), None)


# output <name> bg <path> <mode> — the mode keyword bounds a path that may hold spaces.
_SWAY_BG_RE = re.compile(
    r"\boutput\b.*?\bbg\s+(?P<path>.+?)\s+"
    r"(?:fill|stretch|fit|center|tile|solid_color)\b"
)


class SwayWallpaper(ImageFromSources):
    """Current wallpaper parsed from the Sway config's ``output ... bg`` line."""

    _DESKTOP = "Sway"

    def _sources(self) -> Sequence[Callable[[], str | None]]:
        return (self._config_bg,)

    def _config_bg(self) -> str | None:
        for config in self._config_paths():
            path = self._scan(config)
            if path:
                return path
        return None

    def _config_paths(self) -> list[Path]:
        return [user_config_dir() / "config", Path("/etc/sway/config")]

    def _scan(self, config: Path) -> str | None:
        found: str | None = None
        for line in config_lines(read_config(str(config)), config.parent):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            match = _SWAY_BG_RE.search(stripped)
            if match:
                candidate = os.path.expanduser(match.group("path").strip("'\""))
                if os.path.isfile(candidate):
                    found = candidate   # a later line overrides an earlier one
        return found


_WF_SHELL_USER_CONFIG = "wf-shell.ini"
_WF_SHELL_SYSTEM_CONFIG = Path("/etc/wayfire/wf-shell-defaults.ini")
# wf-background's own default, from wf-shell's metadata: with no ini at all, this
# is the image on screen.
_WF_BACKGROUND_DEFAULT_IMAGE = "/usr/share/wayfire/wallpaper.jpg"


class WayfireWallpaper(ImageFromSources):
    """Current wallpaper of a Wayfire session.

    Two desktops draw one, and neither knows about the other: Raspberry Pi OS
    hands the desktop to pcmanfm, while a plain Wayfire session has wf-shell's
    wf-background, which takes ``background/image`` from wf-shell.ini. pcmanfm
    goes first — where it runs, wf-background's default image is still on disk
    and would otherwise win over the wallpaper the user actually set.
    """

    _DESKTOP = "Wayfire"

    def _sources(self) -> Sequence[Callable[[], str | None]]:
        return (pcmanfm_image, self._wf_background_image)

    def _wf_background_image(self) -> str | None:
        configured = self._configured_image() or _WF_BACKGROUND_DEFAULT_IMAGE
        return image_or_first_in_directory(configured)

    def _configured_image(self) -> str | None:
        for config in self._configs():
            parser = configparser.ConfigParser(interpolation=None)
            try:
                parser.read(config, encoding="utf-8")
            except (OSError, configparser.Error) as exc:
                logger.debug("Unreadable wf-shell config %s: %s", config, exc)
                continue
            image = parser.get("background", "image", fallback="").strip()
            if image:
                return os.path.expanduser(image)
        return None

    def _configs(self) -> list[Path]:
        return [config_home() / _WF_SHELL_USER_CONFIG, _WF_SHELL_SYSTEM_CONFIG]
