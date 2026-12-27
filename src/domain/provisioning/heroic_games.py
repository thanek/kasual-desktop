"""Which Heroic installs are playable games, and the tile that launches one."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlencode

from domain.catalog.app import HEROIC_CLIENT, App
from domain.input.vocabulary import Trigger
from domain.provisioning.game_library import GameShelf, InstalledGame, Launcher, game_shelf

HEROIC = Launcher("Heroic", "fa5s.gamepad", "#c0392b", "heroic://launch")

HEROIC_FULLSCREEN = App(
    name="Heroic",
    command=HEROIC_CLIENT,
    args=("--fullscreen",),
    icon=HEROIC.glyph,
    color=HEROIC.color,
    recall_menu_trigger=Trigger.CLICK,
    categories=("Game",),
)

_UNSAFE_IN_FILENAME = re.compile(r"[^A-Za-z0-9_.-]")
_WITHOUT_ITS_WINDOW = "--no-gui"


@dataclass(frozen=True)
class HeroicInstall:
    app_name: str
    runner:   str
    title:    str
    heroic:   tuple[str, ...] = (HEROIC_CLIENT,)
    is_dlc:   bool = False
    artwork:  str | None = None


def heroic_shelf(installs: Iterable[HeroicInstall]) -> GameShelf:
    return game_shelf(HEROIC, (_installed_game(i) for i in installs if not i.is_dlc))


def _installed_game(install: HeroicInstall) -> InstalledGame:
    command, *heroic_args = install.heroic
    launch_url = f"{HEROIC.game_url}?" + urlencode({"appName": install.app_name, "runner": install.runner})
    return InstalledGame(
        key=f"heroic_{install.runner}_{_UNSAFE_IN_FILENAME.sub('_', install.app_name)}",
        name=install.title,
        command=command,
        args=(*heroic_args, _WITHOUT_ITS_WINDOW, launch_url),
        artwork=install.artwork,
    )
