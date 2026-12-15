"""Lets `kasual-desktop <command>` drive the Kasual Desktop that is already running."""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable

from PyQt6.QtCore import QObject, pyqtClassInfo, pyqtSlot
from PyQt6.QtDBus import QDBus, QDBusConnection, QDBusMessage

from kasual_kit.kasual_bus import SERVICE

logger = logging.getLogger(__name__)

DESKTOP_PATH = "/Desktop"
DESKTOP_INTERFACE = "org.consoledesktop.KasualDesktop.Desktop1"
REMOTE_COMMANDS = {
    "show": "Show",
    "hide": "Hide",
    "show-menu": "ShowMenu",
    "hide-menu": "HideMenu",
    "toggle-menu": "ToggleMenu",
}
_ANSWER_WITHIN_MS = 5000


@pyqtClassInfo("D-Bus Interface", DESKTOP_INTERFACE)
class DesktopRemote(QObject):
    def __init__(
        self,
        show: Callable[[], None],
        hide: Callable[[], None],
        show_menu: Callable[[], None],
        hide_menu: Callable[[], None],
        toggle_menu: Callable[[], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._show = show
        self._hide = hide
        self._show_menu = show_menu
        self._hide_menu = hide_menu
        self._toggle_menu = toggle_menu
        self._publish(QDBusConnection.sessionBus())

    def _publish(self, bus: QDBusConnection) -> None:
        published = (
            bus.registerObject(DESKTOP_PATH, self, QDBusConnection.RegisterOption.ExportAllSlots)
            and bus.registerService(SERVICE)
        )
        if published:
            logger.info("Desktop remote published (%s %s)", SERVICE, DESKTOP_PATH)
        else:
            logger.warning("Desktop remote unavailable: %s", bus.lastError().message())

    @pyqtSlot()
    def Show(self) -> None:
        logger.info("Asked over the session bus to show the Desktop")
        self._show()

    @pyqtSlot()
    def Hide(self) -> None:
        logger.info("Asked over the session bus to hide the Desktop")
        self._hide()

    @pyqtSlot()
    def ShowMenu(self) -> None:
        logger.info("Asked over the session bus to show the Home menu")
        self._show_menu()

    @pyqtSlot()
    def HideMenu(self) -> None:
        logger.info("Asked over the session bus to hide the Home menu")
        self._hide_menu()

    @pyqtSlot()
    def ToggleMenu(self) -> None:
        logger.info("Asked over the session bus to toggle the Home menu")
        self._toggle_menu()


def is_remote_command(arguments: list[str]) -> bool:
    return len(arguments) == 1 and arguments[0] in REMOTE_COMMANDS


def tell_running_desktop(command: str) -> int:
    from PyQt6.QtCore import QCoreApplication

    _app = QCoreApplication(sys.argv)
    call = QDBusMessage.createMethodCall(
        SERVICE, DESKTOP_PATH, DESKTOP_INTERFACE, REMOTE_COMMANDS[command])
    reply = QDBusConnection.sessionBus().call(
        call, QDBus.CallMode.Block, _ANSWER_WITHIN_MS)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage:
        print(f"Kasual Desktop did not answer: {reply.errorMessage()}", file=sys.stderr)
        return 1
    return 0
