"""Which Epic Games installs are playable games, and the tile that launches one."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import quote

from domain.catalog.app import EPIC_CLIENT
from domain.provisioning.game_library import GameShelf, InstalledGame, Launcher, game_shelf

EPIC = Launcher("Epic Games", "fa5s.store", "#2a2a2a", "com.epicgames.launcher://apps/")

_UNSAFE_IN_FILENAME = re.compile(r"[^A-Za-z0-9_.-]")
_WITHOUT_ITS_WINDOW = "?action=launch&silent=true"


@dataclass(frozen=True)
class EpicInstall:
    app_name:        str
    namespace:       str
    catalog_item_id: str
    title:           str
    main_app_name:   str = ""
    is_game:         bool = True
    is_complete:     bool = True

    @property
    def is_playable_game(self) -> bool:
        is_add_on = self.main_app_name not in ("", self.app_name)
        return self.is_game and self.is_complete and not is_add_on


def epic_shelf(installs: Iterable[EpicInstall]) -> GameShelf:
    return game_shelf(EPIC, (_installed_game(i) for i in installs if i.is_playable_game))


def _installed_game(install: EpicInstall) -> InstalledGame:
    address = quote(f"{install.namespace}:{install.catalog_item_id}:{install.app_name}", safe="")
    return InstalledGame(
        key=f"epic_{_UNSAFE_IN_FILENAME.sub('_', install.app_name)}",
        name=install.title,
        command=EPIC_CLIENT,
        args=(f"{EPIC.game_url}{address}{_WITHOUT_ITS_WINDOW}",),
    )
