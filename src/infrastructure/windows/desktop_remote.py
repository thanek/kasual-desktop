"""Lets `kasual.ps1 <command>` drive the Kasual Desktop that is already running, over a named pipe."""

import json
import logging
import sys
from collections.abc import Callable

from PyQt6.QtCore import QObject
from PyQt6.QtNetwork import QLocalSocket

from infrastructure.common.remote_commands import REMOTE_COMMANDS, SHOW
from kasual_kit.named_pipe_api import NamedPipeApi

logger = logging.getLogger(__name__)

PIPE_NAME = "kasual-desktop-remote"
_ANSWER_WITHIN_MS = 5000


class DesktopRemotePipe(NamedPipeApi):
    def __init__(
        self,
        show: Callable[[], None],
        hide: Callable[[], None],
        show_menu: Callable[[], None],
        hide_menu: Callable[[], None],
        toggle_menu: Callable[[], None],
        quit: Callable[[], None],
        parent: QObject | None = None,
        name: str = PIPE_NAME,
    ) -> None:
        super().__init__(name, {
            "Show": _logged("show the Desktop", show),
            "Hide": _logged("hide the Desktop", hide),
            "ShowMenu": _logged("show the Home menu", show_menu),
            "HideMenu": _logged("hide the Home menu", hide_menu),
            "ToggleMenu": _logged("toggle the Home menu", toggle_menu),
            "Quit": _logged("quit", quit),
        }, parent, title="Desktop remote")


def _logged(what: str, act: Callable[[], None]) -> Callable[[], None]:
    def asked() -> None:
        logger.info("Asked over the named pipe to %s", what)
        act()
    return asked


def tell_running_desktop(command: str, name: str = PIPE_NAME) -> int:
    pipe = QLocalSocket()
    pipe.connectToServer(name)
    if not pipe.waitForConnected(_ANSWER_WITHIN_MS):
        nobody_listens = pipe.error() is QLocalSocket.LocalSocketError.ServerNotFoundError
        return _failed("it is not running" if nobody_listens else pipe.errorString())
    pipe.write(json.dumps({"method": REMOTE_COMMANDS[command], "arguments": []}).encode() + b"\n")
    while not pipe.canReadLine():
        if not pipe.waitForReadyRead(_ANSWER_WITHIN_MS):
            return _failed(pipe.errorString())
    reply = json.loads(bytes(pipe.readLine()))
    return _failed(reply["error"]) if "error" in reply else 0


def _failed(why: str) -> int:
    print(f"Kasual Desktop did not answer: {why}", file=sys.stderr)
    return 1


def show_running_desktop() -> bool:
    return tell_running_desktop(SHOW) == 0
