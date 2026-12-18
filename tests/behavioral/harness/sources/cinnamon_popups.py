"""PopupSource for Cinnamon: the banners of its message tray, as the Kasual Helper extension reports them."""

import json
import time

from PyQt6.QtDBus import QDBusConnection, QDBusMessage

_HELPER = ('org.consoledesktop.CinnamonHelper', '/org/consoledesktop/CinnamonHelper',
           'org.consoledesktop.CinnamonHelper')


class CinnamonPopupSource:
    def __init__(self) -> None:
        self.history: list[dict] = []

    def is_available(self) -> bool:
        return self._reply().type() == QDBusMessage.MessageType.ReplyMessage

    def on_screen(self) -> list[str]:
        shown = self._banners()['shown']
        return [shown] if shown else []

    def waiting(self) -> list[str]:
        return self._banners()['queued']

    def keyboard_and_mouse_idle_s(self) -> None:
        return None

    def _reply(self) -> QDBusMessage:
        return QDBusConnection.sessionBus().call(
            QDBusMessage.createMethodCall(*_HELPER, 'Banners'))

    def _banners(self) -> dict:
        reply = self._reply()
        if reply.type() != QDBusMessage.MessageType.ReplyMessage:
            raise RuntimeError(f'Banners: {reply.errorMessage()}')
        banners = json.loads(reply.arguments()[0])
        self.history.append({'at': time.time(), **banners})
        return banners
