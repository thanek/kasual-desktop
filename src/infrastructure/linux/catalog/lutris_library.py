"""The games installed through Lutris, native or Flatpak, as its own database lists them."""

import logging
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from domain.catalog.game_store import LUTRIS
from domain.provisioning.game_library import GameShelf
from domain.provisioning.lutris_games import LutrisInstall, lutris_shelf
from domain.provisioning.ports import GameLibrary

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LutrisData:
    data:   Path
    cache:  Path
    lutris: tuple[str, ...]


_NATIVE = LutrisData(Path.home() / ".local" / "share" / "lutris", Path.home() / ".cache" / "lutris",
                     ("lutris",))
_FLATPAK_HOME = Path.home() / ".var" / "app" / "net.lutris.Lutris"
_FLATPAK = LutrisData(_FLATPAK_HOME / "data" / "lutris", _FLATPAK_HOME / "cache" / "lutris",
                      ("flatpak", "run", "net.lutris.Lutris"))
_ARTWORK_BY_PREFERENCE = ("coverart", "banners")
_HIDDEN_CATEGORY = ".hidden"
_INSTALLED_GAMES = "SELECT id, slug, name, runner FROM games WHERE installed = 1"
_HIDDEN_GAMES = ("SELECT games_categories.game_id FROM games_categories "
                 "JOIN categories ON categories.id = games_categories.category_id "
                 "WHERE categories.name = ?")


class LutrisLibrary(GameLibrary):
    launcher = LUTRIS.name

    def __init__(self, places: Sequence[LutrisData] = (_NATIVE, _FLATPAK)) -> None:
        self._places = places

    def shelf(self) -> GameShelf:
        by_slug: dict[str, LutrisInstall] = {}
        for place in (p for p in self._places if (p.data / "pga.db").is_file()):
            for install in _installs(place):
                by_slug.setdefault(install.slug, install)
        logger.debug("Found %d Lutris install(s)", len(by_slug))
        return lutris_shelf(by_slug.values())


def _installs(place: LutrisData) -> Iterator[LutrisInstall]:
    try:
        with closing(sqlite3.connect(f"{(place.data / 'pga.db').as_uri()}?mode=ro", uri=True)) as db:
            rows = db.execute(_INSTALLED_GAMES).fetchall()
            hidden = _hidden(db)
    except sqlite3.Error as exc:
        logger.warning("Cannot read the Lutris games in %s: %s", place.data, exc)
        return
    for game_id, slug, name, runner in rows:
        if isinstance(slug, str) and slug and isinstance(name, str) and name.strip():
            yield LutrisInstall(game_id=game_id, slug=slug, name=name.strip(), runner=runner or "",
                                lutris=place.lutris, hidden=game_id in hidden,
                                artwork=_artwork(place, slug))


def _hidden(db: sqlite3.Connection) -> set[int]:
    try:
        return {game_id for (game_id,) in db.execute(_HIDDEN_GAMES, (_HIDDEN_CATEGORY,))}
    except sqlite3.OperationalError:
        return set()


def _artwork(place: LutrisData, slug: str) -> str | None:
    for kind in _ARTWORK_BY_PREFERENCE:
        for folder in (place.data / kind, place.cache / kind):
            found = next(iter(sorted(folder.glob(f"{slug}.*"))), None) if folder.is_dir() else None
            if found is not None:
                return str(found)
    return None
