"""PopupSource for the notification daemons of wlroots sessions: a popup is on screen until the daemon closes it."""

import atexit
import shutil
import subprocess
import threading
import time

from PyQt6.QtDBus import QDBusConnection, QDBusMessage

from infrastructure.linux.notifications.popups import INTERFACE, OBJECT_PATH, SERVICE
from tests.behavioral.harness.popups import SentNotifications

DAEMONS = frozenset({'mako', 'dunst', 'SwayNotificationCenter'})

_CLOSED_EVEN_WHEN_SENT_ONLY_TO_THE_NOTIFIER = (
    f"type='signal',interface='{INTERFACE}',member='NotificationClosed'")


class DaemonPopupSource:
    def __init__(self, sent: SentNotifications) -> None:
        self.history: list[dict] = []
        self._sent = sent
        self._lock = threading.Lock()
        self._closed: set[int] = set()
        self._monitor: subprocess.Popen | None = None

    def is_available(self) -> bool:
        reply = QDBusConnection.sessionBus().call(QDBusMessage.createMethodCall(
            SERVICE, OBJECT_PATH, INTERFACE, 'GetServerInformation'))
        return (reply.type() == QDBusMessage.MessageType.ReplyMessage
                and reply.arguments()[0] in DAEMONS
                and shutil.which('dbus-monitor') is not None)

    def on_screen(self) -> list[str]:
        self._watch_closures()
        with self._lock:
            shown = [summary for sent_id, summary in self._sent.summaries().items()
                     if sent_id not in self._closed]
        self.history.append({'at': time.time(), 'shown': shown})
        return shown

    def waiting(self) -> list[str]:
        return []

    def keyboard_and_mouse_idle_s(self) -> float | None:
        return None

    def _watch_closures(self) -> None:
        if self._monitor is not None:
            return
        self._monitor = subprocess.Popen(
            ['dbus-monitor', '--session', _CLOSED_EVEN_WHEN_SENT_ONLY_TO_THE_NOTIFIER],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        atexit.register(self._monitor.terminate)
        threading.Thread(target=self._follow, args=(self._monitor,), daemon=True,
                         name='closed-popups').start()

    def _follow(self, monitor: subprocess.Popen) -> None:
        id_follows = False
        for line in monitor.stdout:
            if not line[:1].isspace():
                id_follows = 'member=NotificationClosed' in line
                continue
            kind, _, value = line.strip().partition(' ')
            if id_follows and kind == 'uint32' and value.isdigit():
                with self._lock:
                    self._closed.add(int(value))
            id_follows = False
