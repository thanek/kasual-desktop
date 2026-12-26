"""SystemWallpaper for sessions with no wallpaper daemon to query.

Off Plasma the background is whatever ``<config>/wallpaper`` resolves to — a
copied image or a symlink into the user's own collection. When it is absent the
Desktop renders its own background.

The pcmanfm family is the exception: Raspberry Pi OS draws its labwc and wayfire
desktops with pcmanfm, LXQt draws its own with pcmanfm-qt, and both name the
image in a profile config, so Kasual Desktop can inherit the wallpaper the user
already set.
"""

import configparser
import logging
import os
import urllib.parse
from collections.abc import Callable, Sequence
from pathlib import Path

from domain.shell.wallpaper import SystemWallpaper, Wallpaper
from infrastructure.common.catalog.app_config import config_root
from infrastructure.common.xdg import config_dirs

logger = logging.getLogger(__name__)

_FILE_SCHEME = "file://"
_IMAGE_SUFFIXES = frozenset({
    ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".jxl", ".tif", ".tiff",
})

_PCMANFM_CONFIGS = (
    "pcmanfm/*/desktop-items-*.conf",   # pcmanfm, one config per monitor
    "pcmanfm-qt/*/settings.conf",       # pcmanfm-qt, everything in one
)
_MODE_KEYS = ("wallpaper_mode", "wallpapermode")   # pcmanfm's, then pcmanfm-qt's


class StaticFileWallpaper(SystemWallpaper):
    def current(self) -> Wallpaper | None:
        path = config_root() / "wallpaper"
        if not path.is_file():
            logger.debug("No wallpaper configured at %s", path)
            return None
        logger.info("Static wallpaper: %s", path)
        return Wallpaper(image_path=str(path))


class ImageFromSources(SystemWallpaper):
    """The first image a session's own sources name, else the static file."""

    _DESKTOP: str

    def _sources(self) -> Sequence[Callable[[], str | None]]:
        raise NotImplementedError

    def current(self) -> Wallpaper | None:
        for source in self._sources():
            path = source()
            if path:
                logger.info("%s wallpaper: %s", self._DESKTOP, path)
                return Wallpaper(image_path=path)
        return StaticFileWallpaper().current()


def path_from(image: str) -> str:
    if not image.startswith(_FILE_SCHEME):
        return image
    path = image.removeprefix(_FILE_SCHEME)
    return path if os.path.exists(path) else urllib.parse.unquote(path)


def image_or_first_in_directory(path: str) -> str | None:
    if os.path.isfile(path):
        return path
    try:
        return next((str(entry) for entry in sorted(Path(path).iterdir())
                     if entry.suffix.lower() in _IMAGE_SUFFIXES and entry.is_file()), None)
    except OSError:
        logger.debug("No wallpaper at %s", path)
        return None


def pcmanfm_image() -> str | None:
    """The image the pcmanfm desktop draws, or None where it draws none.

    Profiles are globbed rather than named: Raspberry Pi OS ships ``LXDE-pi`` and
    a per-compositor variant of it, LXQt ships ``lxqt``, and pcmanfm gives each
    monitor its own ``desktop-items-<n>.conf`` — the first config that names a
    readable image wins.
    """
    for config in _pcmanfm_configs():
        path = _image_in(config)
        if path:
            return path
    return None


def _pcmanfm_configs() -> list[Path]:
    return [config
            for directory in config_dirs()
            for pattern in _PCMANFM_CONFIGS
            for config in sorted(directory.glob(pattern))]


def _image_in(config: Path) -> str | None:
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read(config, encoding="utf-8")
    except (OSError, configparser.Error) as exc:
        logger.debug("Unreadable pcmanfm config %s: %s", config, exc)
        return None
    for section in parser.sections():
        if any(parser.get(section, key, fallback="") == "color" for key in _MODE_KEYS):
            continue
        path = os.path.expanduser(parser.get(section, "wallpaper", fallback=""))
        if path and os.path.isfile(path):
            return path
    return None


class PcmanfmWallpaper(ImageFromSources):
    _DESKTOP = "pcmanfm"

    def _sources(self) -> Sequence[Callable[[], str | None]]:
        return (pcmanfm_image,)
