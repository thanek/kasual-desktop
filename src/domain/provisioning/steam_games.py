"""Which Steam installs are playable games, and the tile that launches one."""

from collections.abc import Iterable
from dataclasses import dataclass

from domain.catalog.app import App, ORDER_DEFAULT
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.game_library import GameShelf

STEAM_LAUNCHER = "Steam"
STEAM_COLOR = "#1b2838"

_FULLY_INSTALLED = 4
_TOOL_NAME_PREFIXES = ("Proton", "Steam Linux Runtime", "Steamworks")


@dataclass(frozen=True)
class SteamInstall:
    app_id:      str
    name:        str
    state_flags: int
    artwork:     str | None = None

    @property
    def is_playable_game(self) -> bool:
        fully_installed = bool(self.state_flags & _FULLY_INSTALLED)
        return fully_installed and not self.name.startswith(_TOOL_NAME_PREFIXES)


def steam_shelf(installs: Iterable[SteamInstall]) -> GameShelf:
    games = sorted((i for i in installs if i.is_playable_game), key=lambda i: i.name.casefold())
    return GameShelf(STEAM_LAUNCHER, [steam_game(install) for install in games])


def steam_game(install: SteamInstall) -> CandidateApp:
    return CandidateApp(
        key=f"steam_{install.app_id}",
        app=App(
            name=install.name,
            command="steam",
            args=(f"steam://rungameid/{install.app_id}",),
            icon="fa5b.steam",
            icon_theme=install.artwork,
            color=STEAM_COLOR,
            categories=("Game",),
        ),
        order=ORDER_DEFAULT,
        default_selected=False,
    )
