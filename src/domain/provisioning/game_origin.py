"""Which game library a tile's game comes from, told by the address its launcher opens it with."""

from domain.catalog.app import App
from domain.provisioning.epic_games import EPIC
from domain.provisioning.game_library import Launcher
from domain.provisioning.heroic_games import HEROIC
from domain.provisioning.lutris_games import LUTRIS
from domain.provisioning.steam_games import STEAM

LAUNCHERS = (STEAM, HEROIC, LUTRIS, EPIC)


def launcher_of(app: App) -> Launcher | None:
    return next((launcher for launcher in LAUNCHERS
                 if any(arg.startswith(launcher.game_url) for arg in app.args)), None)
