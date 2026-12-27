"""Restart Kasual Desktop: Windows cannot replace a process in place, so a new one follows the old."""

import logging
import subprocess
import sys
from collections.abc import Callable
from typing import NoReturn

from PyQt6.QtCore import QCoreApplication

from domain.display.relaunch import SessionRestart

logger = logging.getLogger(__name__)


class SuccessorSessionRestart(SessionRestart):
    def __init__(self, app: QCoreApplication,
                 cover_the_screen: Callable[[], None] = lambda: None) -> None:
        self._app = app
        self._cover_the_screen = cover_the_screen
        self._requested = False

    def restart(self) -> None:
        if self._requested:
            return
        self._requested = True
        self._cover_the_screen()
        self._app.quit()

    def hand_over_if_requested(self) -> None:
        if self._requested:
            hand_over_to_a_successor()


def hand_over_to_a_successor() -> NoReturn:
    logger.info("Restarting Kasual Desktop")
    subprocess.Popen([sys.executable, *sys.argv], close_fds=False)
    sys.exit(0)
