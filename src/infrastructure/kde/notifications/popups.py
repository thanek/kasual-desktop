"""NotificationPopups adapter for Plasma, which expires ordinary popups by its own clock."""

import logging
import shutil
import subprocess
import threading
from collections.abc import Callable

from PyQt6.QtCore import QMetaType, QVariant
from PyQt6.QtDBus import QDBusConnection, QDBusMessage

from domain.notifications.popups import NotificationPopups

logger = logging.getLogger(__name__)

SERVICE = "org.freedesktop.Notifications"
OBJECT_PATH = "/org/freedesktop/Notifications"
INTERFACE = "org.freedesktop.Notifications"

MATCH_RULES = (
    f"type='method_call',interface='{INTERFACE}',member='Notify'",
    f"type='method_return',sender='{SERVICE}'",
    f"type='error',sender='{SERVICE}'",
    f"type='signal',interface='{INTERFACE}',member='NotificationClosed'",
)


def _field(header: str, name: str) -> str:
    for token in header.replace(";", " ").split():
        key, _, value = token.partition("=")
        if key == name:
            return value
    return ""


def _id_in(argument: str) -> int | None:
    kind, _, value = argument.partition(" ")
    return int(value) if kind == "uint32" and value.isdigit() else None


class OpenPopups:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._unanswered_notify_calls: set[tuple[str, str]] = set()
        self._open: set[int] = set()
        self._first_argument_goes_to: Callable[[int], None] | None = None

    def ids(self) -> list[int]:
        with self._lock:
            return sorted(self._open)

    def read(self, line: str) -> None:
        with self._lock:
            if line[:1] in (" ", "\t"):
                self._read_argument(line.strip())
            else:
                self._read_header(line)

    def _read_argument(self, argument: str) -> None:
        handler, self._first_argument_goes_to = self._first_argument_goes_to, None
        notification_id = _id_in(argument)
        if handler is not None and notification_id is not None:
            handler(notification_id)

    def _read_header(self, header: str) -> None:
        self._first_argument_goes_to = None
        if header.startswith("method call") and _field(header, "member") == "Notify":
            self._unanswered_notify_calls.add((_field(header, "sender"), _field(header, "serial")))
        elif header.startswith(("method return", "error")):
            self._read_reply(header)
        elif header.startswith("signal") and _field(header, "member") == "NotificationClosed":
            self._first_argument_goes_to = self._open.discard

    def _read_reply(self, header: str) -> None:
        call = (_field(header, "destination"), _field(header, "reply_serial"))
        if call not in self._unanswered_notify_calls:
            return
        self._unanswered_notify_calls.discard(call)
        if header.startswith("method return"):
            self._first_argument_goes_to = self._open.add


def _uint32(value: int) -> QVariant:
    variant = QVariant(value)
    variant.convert(QMetaType(QMetaType.Type.UInt.value))
    return variant


def _close_notification(notification_id: int) -> None:
    message = QDBusMessage.createMethodCall(SERVICE, OBJECT_PATH, INTERFACE, "CloseNotification")
    message.setArguments([_uint32(notification_id)])
    QDBusConnection.sessionBus().asyncCall(message)


class PlasmaNotificationPopups(NotificationPopups):
    def __init__(self, open_popups: OpenPopups | None = None) -> None:
        self._open_popups = open_popups or OpenPopups()
        self._monitor: subprocess.Popen | None = None

    def start(self) -> None:
        if self._monitor is not None:
            return
        monitor = shutil.which("dbus-monitor")
        if monitor is None:
            logger.warning("dbus-monitor not found: critical notification popups stay on screen")
            return
        self._monitor = subprocess.Popen(
            [monitor, "--session", *MATCH_RULES],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        threading.Thread(
            target=self._follow, args=(self._monitor,), daemon=True, name="plasma-popups",
        ).start()

    def stop(self) -> None:
        if self._monitor is None:
            return
        self._monitor.terminate()
        self._monitor = None

    def expire_without_keyboard_or_mouse(self) -> None:
        pass

    def wait_for_keyboard_or_mouse(self) -> None:
        pass

    def dismiss_all(self) -> None:
        for notification_id in self._open_popups.ids():
            _close_notification(notification_id)

    def _follow(self, monitor: subprocess.Popen) -> None:
        for line in monitor.stdout:
            self._open_popups.read(line.rstrip("\n"))
