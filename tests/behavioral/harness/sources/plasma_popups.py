"""PopupSource for Plasma: the notifications its server has not closed, while KWin maps a popup."""

import time

from PyQt6.QtCore import QCoreApplication, QEventLoop, QObject, pyqtSlot
from PyQt6.QtDBus import QDBusConnection, QDBusMessage

from infrastructure.linux.notifications.popups import INTERFACE, OBJECT_PATH, SERVICE
from tests.behavioral.harness.popups import SentNotifications
from tests.behavioral.harness.window_source import WindowSource

_DELIVERY_MS = 50


class PlasmaPopupSource(QObject):
    def __init__(self, sent: SentNotifications, windows: WindowSource) -> None:
        super().__init__()
        self.history: list[dict] = []
        self._sent = sent
        self._windows = windows
        self._closed: set[int] = set()
        QDBusConnection.sessionBus().connect(
            SERVICE, OBJECT_PATH, INTERFACE, 'NotificationClosed', self._on_closed)

    @pyqtSlot(QDBusMessage)
    def _on_closed(self, message: QDBusMessage) -> None:
        self._closed.add(int(message.arguments()[0]))

    def is_available(self) -> bool:
        reply = QDBusConnection.sessionBus().call(QDBusMessage.createMethodCall(
            SERVICE, OBJECT_PATH, INTERFACE, 'GetServerInformation'))
        return (reply.type() == QDBusMessage.MessageType.ReplyMessage
                and reply.arguments()[0] == 'Plasma')

    def on_screen(self) -> list[str]:
        QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, _DELIVERY_MS)
        popup_windows = sum(1 for w in self._windows.last_stack() if w.get('notification'))
        still_open = [summary for sent_id, summary in self._sent.summaries().items()
                      if sent_id not in self._closed]
        shown = still_open if popup_windows else []
        self.history.append({'at': time.time(), 'popup_windows': popup_windows,
                             'not_closed': still_open, 'shown': shown})
        return shown

    def waiting(self) -> list[str]:
        return []

    def keyboard_and_mouse_idle_s(self) -> float | None:
        return None
