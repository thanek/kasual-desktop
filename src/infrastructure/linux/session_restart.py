"""Restart Kasual Desktop in place: the same process, so the same PID — the
launcher keeps waiting on it and launched games keep their parent."""

import logging
import os
import sys
from collections.abc import Callable

from PyQt6.QtCore import QCoreApplication

from domain.display.relaunch import SessionRestart
from infrastructure.linux.restart_curtain import curtain_fd_held_in

logger = logging.getLogger(__name__)


class ExecSessionRestart(SessionRestart):
    def __init__(self, app: QCoreApplication,
                 cover_the_screen: Callable[[], None] = lambda: None) -> None:
        self._app = app
        self._cover_the_screen = cover_the_screen
        self._requested = False

    def restart(self) -> None:
        self._cover_the_screen()
        self._requested = True
        self._app.quit()

    def replace_process_if_requested(self) -> None:
        if not self._requested:
            return
        replace_this_process()


def replace_this_process() -> None:
    logger.info("Restarting Kasual Desktop")
    logging.shutdown()
    _close_everything_but_stdio_and_the_curtain_on_exec(curtain_fd_held_in(os.environ))
    os.execv(sys.executable, [sys.executable, *sys.argv])


def _close_everything_but_stdio_and_the_curtain_on_exec(curtain_fd: int | None) -> None:
    for name in os.listdir("/proc/self/fd"):
        fd = int(name)
        if fd <= 2:
            continue
        try:
            os.set_inheritable(fd, fd == curtain_fd)
        except OSError:
            pass
