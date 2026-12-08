"""Which Steam installs are playable games, and the tile that launches one."""

from collections.abc import Iterable
from dataclasses import dataclass

from domain.provisioning.candidate import CandidateApp
from domain.provisioning.game_library import GameShelf, InstalledGame, Launcher, game_shelf, game_tile

STEAM = Launcher("Steam", "fa5b.steam", "#1b2838", "steam://rungameid/")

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
    return game_shelf(STEAM, (_installed_game(i) for i in installs if i.is_playable_game))


def steam_game(install: SteamInstall) -> CandidateApp:
    return game_tile(STEAM, _installed_game(install))


def _installed_game(install: SteamInstall) -> InstalledGame:
    return InstalledGame(
        key=f"steam_{install.app_id}",
        name=install.name,
        command="steam",
        args=(f"{STEAM.game_url}{install.app_id}",),
        artwork=install.artwork,
    )
