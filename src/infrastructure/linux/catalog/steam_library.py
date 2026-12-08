"""The Steam games installed in every library folder of the user's Steam clients."""

import logging
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path

from domain.provisioning.game_library import GameShelf
from domain.provisioning.ports import GameLibrary
from domain.provisioning.steam_games import STEAM, SteamInstall, steam_shelf
from infrastructure.common.catalog.vdf import VdfNode, parse_vdf

logger = logging.getLogger(__name__)

_STEAM_ROOTS = (
    ".local/share/Steam",
    ".steam/steam",
    ".var/app/com.valvesoftware.Steam/.local/share/Steam",
    "snap/steam/common/.local/share/Steam",
)
_COVER_ARTWORK = (
    "{app_id}/library_600x900.jpg", "{app_id}/*/library_600x900.jpg",
    "{app_id}/library_capsule.jpg", "{app_id}/*/library_capsule.jpg",
    "{app_id}_library_600x900.jpg",
)
_HEADER_ARTWORK = ("{app_id}/*header.jpg", "{app_id}/*/*header.jpg", "{app_id}_header.jpg")


class SteamLibrary(GameLibrary):
    launcher = STEAM.name

    def __init__(self, roots: Sequence[Path] | None = None) -> None:
        self._roots = roots if roots is not None else [Path.home() / r for r in _STEAM_ROOTS]

    def shelf(self) -> GameShelf:
        by_app_id: dict[str, SteamInstall] = {}
        for root in _distinct(r for r in self._roots if r.is_dir()):
            for install in _installs(root):
                by_app_id.setdefault(install.app_id, install)
        logger.info("Found %d Steam install(s)", len(by_app_id))
        return steam_shelf(by_app_id.values())


def _installs(root: Path) -> Iterator[SteamInstall]:
    for library in _distinct([root, *_library_folders(root)]):
        for manifest in sorted((library / "steamapps").glob("appmanifest_*.acf")):
            install = _install(manifest, root)
            if install is not None:
                yield install


def _library_folders(root: Path) -> list[Path]:
    folders = _read_vdf(root / "steamapps" / "libraryfolders.vdf").get("libraryfolders")
    if not isinstance(folders, dict):
        return []
    return [Path(folder["path"]) for folder in folders.values()
            if isinstance(folder, dict) and isinstance(folder.get("path"), str)]


def _install(manifest: Path, root: Path) -> SteamInstall | None:
    state = _read_vdf(manifest).get("AppState")
    if not isinstance(state, dict):
        return None
    app_id, name, flags = state.get("appid"), state.get("name"), state.get("StateFlags", "0")
    if not isinstance(app_id, str) or not isinstance(name, str) or not str(flags).isdigit():
        return None
    return SteamInstall(app_id, name, int(flags), _artwork(root, app_id))


def _artwork(root: Path, app_id: str) -> str | None:
    cache = root / "appcache" / "librarycache"
    return _newest(cache, _COVER_ARTWORK, app_id) or _newest(cache, _HEADER_ARTWORK, app_id)


def _newest(cache: Path, patterns: tuple[str, ...], app_id: str) -> str | None:
    found = [path for pattern in patterns for path in cache.glob(pattern.format(app_id=app_id))]
    newest = max(found, key=lambda path: path.stat().st_mtime, default=None)
    return str(newest) if newest is not None else None


def _read_vdf(path: Path) -> VdfNode:
    try:
        return parse_vdf(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError) as exc:
        logger.debug("Cannot read %s: %s", path, exc)
        return {}


def _distinct(paths: Iterable[Path]) -> list[Path]:
    seen: dict[Path, Path] = {}
    for path in paths:
        seen.setdefault(path.resolve(), path)
    return list(seen.values())
