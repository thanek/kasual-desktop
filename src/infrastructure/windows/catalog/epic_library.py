"""The games installed through the Epic Games Launcher."""

import logging
from pathlib import Path

from domain.catalog.game_store import EPIC
from domain.provisioning.epic_games import epic_shelf
from domain.provisioning.game_library import GameShelf
from domain.provisioning.ports import GameLibrary
from infrastructure.windows.epic import epic_installs, manifests_dir

logger = logging.getLogger(__name__)


class EpicLibrary(GameLibrary):
    launcher = EPIC.name

    def __init__(self, manifests: Path | None = None) -> None:
        self._manifests = manifests if manifests is not None else manifests_dir()

    def shelf(self) -> GameShelf:
        installs = epic_installs(self._manifests)
        logger.debug("Found %d Epic Games install(s)", len(installs))
        return epic_shelf(installed.install for installed in installs)
