"""Which Heroic installs are playable games, and the tile that launches one."""

from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlencode

from domain.catalog.app import App
from domain.catalog.game_store import HEROIC, HEROIC_CLIENT
from domain.provisioning.game_library import GameShelf, InstalledGame, game_shelf, safe_in_filename

HEROIC_FULLSCREEN = App(
    name="Heroic",
    command=HEROIC_CLIENT,
    args=("--fullscreen",),
    icon=HEROIC.glyph,
    color=HEROIC.color,
    categories=("Game",),
)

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
        key=f"heroic_{install.runner}_{safe_in_filename(install.app_name)}",
        name=install.title,
        command=command,
        args=(*heroic_args, _WITHOUT_ITS_WINDOW, launch_url),
        artwork=install.artwork,
    )
