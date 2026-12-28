"""Which Steam installs are playable games, and the tile that launches one."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import PureWindowsPath

from domain.catalog.app import App
from domain.input.vocabulary import GlobalTrigger
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.game_library import GameShelf, InstalledGame, Launcher, game_shelf, game_tile

STEAM = Launcher("Steam", "fa5b.steam", "#1b2838", "steam://rungameid/")

STEAM_IN_BIG_PICTURE = App(
    name="Steam",
    command="steam",
    args=("steam://open/bigpicture",),
    icon=STEAM.glyph,
    color=STEAM.color,
    recall_menu_trigger=GlobalTrigger.LEAVING_HOME,
    launch_hide_grace_ms=500,
    categories=("Game",),
)

_START_MENU_SHORTCUT = "steam.lnk"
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


def opening_big_picture(app: App) -> App:
    if PureWindowsPath(app.command).name.lower() != _START_MENU_SHORTCUT or app.args:
        return app
    client = STEAM_IN_BIG_PICTURE
    return replace(
        app,
        command=client.command,
        args=client.args,
        icon=app.icon or client.icon,
        color=client.color if app.color == App.color else app.color,
        launch_hide_grace_ms=app.launch_hide_grace_ms or client.launch_hide_grace_ms,
        categories=app.categories or client.categories,
    )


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
