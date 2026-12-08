"""The games installed through every store Heroic manages, native or Flatpak."""

import hashlib
import json
import logging
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from domain.provisioning.game_library import GameShelf
from domain.provisioning.heroic_games import HEROIC, HeroicInstall, heroic_shelf
from domain.provisioning.ports import GameLibrary

logger = logging.getLogger(__name__)

Record = Mapping[str, Any]


@dataclass(frozen=True)
class HeroicConfig:
    path:   Path
    heroic: tuple[str, ...]


@dataclass(frozen=True)
class _Store:
    runner:      str
    installed:   Callable[[Path], dict[str, Record]]
    catalog:     str
    catalog_key: str


def _legendary_installed(config: Path) -> dict[str, Record]:
    installed = _read_json(config / "legendaryConfig" / "legendary" / "installed.json")
    return {name: record for name, record in _mapping(installed).items() if isinstance(record, Mapping)}


def _gog_installed(config: Path) -> dict[str, Record]:
    installed = _mapping(_read_json(config / "gog_store" / "installed.json")).get("installed")
    return _by_name(installed, "appName")


def _nile_installed(config: Path) -> dict[str, Record]:
    return _by_name(_read_json(config / "nile_config" / "nile" / "installed.json"), "id")


def _sideloaded_installed(config: Path) -> dict[str, Record]:
    games = _mapping(_read_json(config / "sideload_apps" / "library.json")).get("games")
    return {name: game for name, game in _by_name(games, "app_name").items() if game.get("is_installed")}


_STORES = (
    _Store("legendary", _legendary_installed, "store_cache/legendary_library.json", "library"),
    _Store("gog", _gog_installed, "store_cache/gog_library.json", "games"),
    _Store("nile", _nile_installed, "store_cache/nile_library.json", "library"),
    _Store("sideload", _sideloaded_installed, "sideload_apps/library.json", "games"),
)

_NATIVE = HeroicConfig(Path.home() / ".config" / "heroic", ("heroic",))
_FLATPAK = HeroicConfig(
    Path.home() / ".var" / "app" / "com.heroicgameslauncher.hgl" / "config" / "heroic",
    ("flatpak", "run", "com.heroicgameslauncher.hgl"),
)
_ARTWORK_BY_PREFERENCE = ("art_square", "art_cover")
_AS_HEROIC_GRID_REQUESTS_IT = ("?h=400&resize=1&w=300", "")


class HeroicLibrary(GameLibrary):
    launcher = HEROIC.name

    def __init__(self, configs: Sequence[HeroicConfig] = (_NATIVE, _FLATPAK)) -> None:
        self._configs = configs

    def shelf(self) -> GameShelf:
        by_store_id: dict[tuple[str, str], HeroicInstall] = {}
        for config in (c for c in self._configs if c.path.is_dir()):
            for install in _installs(config):
                by_store_id.setdefault((install.runner, install.app_name), install)
        logger.info("Found %d Heroic install(s)", len(by_store_id))
        return heroic_shelf(by_store_id.values())


def _installs(config: HeroicConfig) -> Iterator[HeroicInstall]:
    for store in _STORES:
        catalog = _by_name(_mapping(_read_json(config.path / store.catalog)).get(store.catalog_key), "app_name")
        for app_name, record in store.installed(config.path).items():
            install = _install(store.runner, app_name, record, catalog.get(app_name, {}), config)
            if install is not None:
                yield install


def _install(runner: str, app_name: str, installed: Record, listed: Record,
             config: HeroicConfig) -> HeroicInstall | None:
    title = listed.get("title") or installed.get("title")
    if not isinstance(title, str) or not title.strip():
        return None
    return HeroicInstall(
        app_name=app_name,
        runner=runner,
        title=title.strip(),
        heroic=config.heroic,
        is_dlc=bool(installed.get("is_dlc")),
        artwork=_artwork(listed, config.path / "images-cache"),
    )


def _artwork(listed: Record, images_cache: Path) -> str | None:
    for field in _ARTWORK_BY_PREFERENCE:
        source = listed.get(field)
        if isinstance(source, str) and source:
            local = _local_copy(source, images_cache)
            if local is not None:
                return str(local)
    return None


def _local_copy(source: str, images_cache: Path) -> Path | None:
    own_file = Path(source.removeprefix("file://"))
    if own_file.is_absolute() and own_file.is_file():
        return own_file
    cached = (images_cache / hashlib.sha256(f"{source}{sizing}".encode()).hexdigest()
              for sizing in _AS_HEROIC_GRID_REQUESTS_IT)
    return next((path for path in cached if path.is_file()), None)


def _by_name(entries: Any, name_field: str) -> dict[str, Record]:
    if not isinstance(entries, list):
        return {}
    return {entry[name_field]: entry for entry in entries
            if isinstance(entry, Mapping) and isinstance(entry.get(name_field), str)}


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.debug("Cannot read %s: %s", path, exc)
        return None
