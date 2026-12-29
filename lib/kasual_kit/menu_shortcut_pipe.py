import json
import logging
from collections.abc import Callable

from PyQt6.QtCore import QEvent, QObject
from PyQt6.QtNetwork import QLocalSocket
from PyQt6.QtWidgets import QWidget

from kasual_kit.menu_shortcut import MenuShortcut

logger = logging.getLogger(__name__)

APPS_PIPE_NAME = "kasual-desktop-apps"
MENU_SHORTCUT_METHOD = "MenuShortcut"


def ask_for_the_menu_shortcut(take: Callable[[MenuShortcut], None], parent: QObject,
                              name: str = APPS_PIPE_NAME) -> None:
    pipe = QLocalSocket(parent)

    def ask() -> None:
        pipe.write(json.dumps({"method": MENU_SHORTCUT_METHOD, "arguments": []}).encode() + b"\n")

    def hear() -> None:
        if not pipe.canReadLine():
            return
        try:
            shortcut = MenuShortcut.from_json(json.loads(bytes(pipe.readLine()))["answer"])
        except (ValueError, KeyError, TypeError) as error:
            logger.warning("Kasual Desktop gave no menu shortcut: %r", error)
            return
        take(shortcut)

    pipe.connected.connect(ask)
    pipe.readyRead.connect(hear)
    pipe.disconnected.connect(pipe.deleteLater)
    pipe.errorOccurred.connect(lambda _error: pipe.deleteLater())
    pipe.connectToServer(name)


class MenuShortcutOfAnActiveWindow(QObject):
    def __init__(self, window: QWidget, take: Callable[[MenuShortcut], None],
                 name: str = APPS_PIPE_NAME) -> None:
        super().__init__(window)
        self._take = take
        self._name = name
        window.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.WindowActivate:
            ask_for_the_menu_shortcut(self._take, self, self._name)
        return False
