"""Holds the wallpaper over the screen across a restart: a process of its own draws it before the old Kasual Desktop quits, and the new one tells it over a named pipe to lift."""

import logging
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, MutableMapping
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.curtain_window import StillFrame
from infrastructure.common.qt.ui.first_paint import after_first_paint
from kasual_kit.local_clients import keep_until_disconnected
from kasual_kit.screen import KASUAL_SCREEN_ENV

logger = logging.getLogger(__name__)

_HELD_CURTAIN = "KD_RESTART_CURTAIN"
_PICTURE_FILE = "kasual-desktop-restart-curtain.png"
_LIFT = b"lift"
_ANSWERS_WITHIN_MS = 500
_ASK_AGAIN_AFTER_S = 0.03
_LIFT_AFTER_FIRST_PAINT_MS = 100
_LIFT_AT_THE_LATEST_MS = 3000


class RestartCurtain:
    def __init__(self, entry: Path, *,
                 environment: MutableMapping[str, str] = os.environ,
                 shown_within_s: float = 5.0,
                 picture_folder: Path = Path(tempfile.gettempdir())) -> None:
        self._entry = entry
        self._environment = environment
        self._shown_within_s = shown_within_s
        self._picture_folder = picture_folder
        self._still_frame: Callable[[], StillFrame | None] = lambda: None
        self._held = environment.pop(_HELD_CURTAIN, None)

    def draw_from(self, still_frame: Callable[[], StillFrame | None]) -> None:
        self._still_frame = still_frame

    def draw(self) -> None:
        frame = self._still_frame()
        if frame is None:
            return
        picture = self._picture_folder / _PICTURE_FILE
        if not frame.picture.save(str(picture)):
            logger.warning("Restart curtain not drawn: the wallpaper was not saved to %s", picture)
            return
        pipe = f"kasual-desktop-curtain-{os.getpid()}"
        try:
            curtain = subprocess.Popen(
                [sys.executable, str(self._entry), str(picture), pipe],
                stdin=subprocess.DEVNULL,
                env={**self._environment, KASUAL_SCREEN_ENV: frame.screen_name})
        except OSError as error:
            logger.warning("Restart curtain not drawn: %s", error)
            return
        if not _is_up(pipe, curtain, self._shown_within_s):
            logger.warning("Restart curtain not on the screen in time; restarting without it")
            curtain.kill()
            return
        self._environment[_HELD_CURTAIN] = pipe

    def lift_once_drawn(self, widget: QWidget) -> None:
        if self._held is None:
            return
        if not widget.isVisible():
            self._lift()
            return
        after_first_paint(widget, lambda: QTimer.singleShot(_LIFT_AFTER_FIRST_PAINT_MS, self._lift))
        QTimer.singleShot(_LIFT_AT_THE_LATEST_MS, self._lift)

    def _lift(self) -> None:
        held, self._held = self._held, None
        if held is None:
            return
        socket = _connected_to(held)
        if socket is None:
            return
        socket.write(_LIFT)
        socket.waitForBytesWritten(_ANSWERS_WITHIN_MS)
        socket.disconnectFromServer()


def _connected_to(pipe: str) -> QLocalSocket | None:
    socket = QLocalSocket()
    socket.connectToServer(pipe)
    return socket if socket.waitForConnected(_ANSWERS_WITHIN_MS) else None


def _is_up(pipe: str, curtain: subprocess.Popen, within_s: float) -> bool:
    deadline = time.monotonic() + within_s
    while time.monotonic() < deadline and curtain.poll() is None:
        if _connected_to(pipe) is not None:
            return True
        time.sleep(_ASK_AGAIN_AFTER_S)
    return False


class CurtainPipe(QObject):
    def __init__(self, name: str, lift: Callable[[], None], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._name = name
        self._lift = lift
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._welcome)

    def announce_the_curtain_is_up(self) -> None:
        if not self._server.listen(self._name):
            logger.warning("Restart curtain cannot be told to lift: %s", self._server.errorString())

    def _welcome(self) -> None:
        while (caller := self._server.nextPendingConnection()) is not None:
            keep_until_disconnected(caller)
            caller.readyRead.connect(lambda caller=caller: self._obey(caller))
            self._obey(caller)

    def _obey(self, caller: QLocalSocket) -> None:
        if _LIFT in bytes(caller.readAll()):
            self._lift()
