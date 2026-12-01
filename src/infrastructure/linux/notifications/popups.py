"""NotificationPopups closed over the freedesktop protocol, whichever daemon shows them."""

import logging
import shutil
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from PyQt6.QtCore import QMetaType, QTimer, QVariant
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

_URGENCY_HINT = 'string "urgency"'
_CRITICAL_URGENCY = 2
_EXPIRY_CHECK_MS = 500


def _field(header: str, name: str) -> str:
    for token in header.replace(";", " ").split():
        key, _, value = token.partition("=")
        if key == name:
            return value
    return ""


def _id_in(argument: str) -> int | None:
    kind, _, value = argument.partition(" ")
    return int(value) if kind == "uint32" and value.isdigit() else None


def _urgency_in(argument: str) -> int | None:
    tokens = argument.split()
    if tokens[:2] == ["variant", "byte"] and len(tokens) == 3 and tokens[2].isdigit():
        return int(tokens[2])
    return None


@dataclass(frozen=True)
class _Popup:
    critical: bool
    opened_at: float


class OpenPopups:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._unanswered_notify_calls: dict[tuple[str, str], bool] = {}
        self._open: dict[int, _Popup] = {}
        self._first_argument_goes_to: Callable[[int], None] | None = None
        self._notify_call: tuple[str, str] | None = None
        self._urgency_follows = False

    def ids(self) -> list[int]:
        with self._lock:
            return sorted(self._open)

    def ordinary_open_for(self, seconds: float) -> list[int]:
        opened_before = self._clock() - seconds
        with self._lock:
            return sorted(notification_id for notification_id, popup in self._open.items()
                          if not popup.critical and popup.opened_at <= opened_before)

    def read(self, line: str) -> None:
        with self._lock:
            if line[:1] in (" ", "\t"):
                self._read_argument(line.strip())
            else:
                self._read_header(line)

    def _read_argument(self, argument: str) -> None:
        self._read_notify_argument(argument)
        handler, self._first_argument_goes_to = self._first_argument_goes_to, None
        notification_id = _id_in(argument)
        if handler is not None and notification_id is not None:
            handler(notification_id)

    def _read_notify_argument(self, argument: str) -> None:
        if self._notify_call is None:
            return
        urgency = _urgency_in(argument) if self._urgency_follows else None
        if urgency is not None:
            self._unanswered_notify_calls[self._notify_call] = urgency == _CRITICAL_URGENCY
        self._urgency_follows = argument == _URGENCY_HINT

    def _read_header(self, header: str) -> None:
        self._first_argument_goes_to = None
        self._notify_call = None
        self._urgency_follows = False
        if header.startswith("method call") and _field(header, "member") == "Notify":
            self._notify_call = (_field(header, "sender"), _field(header, "serial"))
            self._unanswered_notify_calls[self._notify_call] = False
        elif header.startswith(("method return", "error")):
            self._read_reply(header)
        elif header.startswith("signal") and _field(header, "member") == "NotificationClosed":
            self._first_argument_goes_to = self._close

    def _read_reply(self, header: str) -> None:
        call = (_field(header, "destination"), _field(header, "reply_serial"))
        if call not in self._unanswered_notify_calls:
            return
        critical = self._unanswered_notify_calls.pop(call)
        if header.startswith("method return"):
            self._first_argument_goes_to = lambda notification_id: self._open_popup(
                notification_id, critical)

    def _open_popup(self, notification_id: int, critical: bool) -> None:
        self._open[notification_id] = _Popup(critical, self._clock())

    def _close(self, notification_id: int) -> None:
        self._open.pop(notification_id, None)


def _uint32(value: int) -> QVariant:
    variant = QVariant(value)
    variant.convert(QMetaType(QMetaType.Type.UInt.value))
    return variant


def _close_notification(notification_id: int) -> None:
    message = QDBusMessage.createMethodCall(SERVICE, OBJECT_PATH, INTERFACE, "CloseNotification")
    message.setArguments([_uint32(notification_id)])
    QDBusConnection.sessionBus().asyncCall(message)


class FreedesktopNotificationPopups(NotificationPopups):
    def __init__(self, open_popups: OpenPopups | None = None,
                 closes_ordinary_after_s: float | None = None) -> None:
        self._open_popups = open_popups or OpenPopups()
        self._closes_ordinary_after_s = closes_ordinary_after_s
        self._monitor: subprocess.Popen | None = None
        self._expiry = QTimer()
        self._expiry.setInterval(_EXPIRY_CHECK_MS)
        self._expiry.timeout.connect(self._close_expired)

    def start(self) -> None:
        if self._monitor is not None:
            return
        monitor = shutil.which("dbus-monitor")
        if monitor is None:
            logger.warning("dbus-monitor not found: notification popups stay on screen")
            return
        self._monitor = subprocess.Popen(
            [monitor, "--session", *MATCH_RULES],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        threading.Thread(
            target=self._follow, args=(self._monitor,), daemon=True, name="notification-popups",
        ).start()

    def stop(self) -> None:
        self._expiry.stop()
        if self._monitor is None:
            return
        self._monitor.terminate()
        self._monitor = None

    def expire_without_keyboard_or_mouse(self) -> None:
        if self._closes_ordinary_after_s is not None:
            self._expiry.start()

    def wait_for_keyboard_or_mouse(self) -> None:
        self._expiry.stop()

    def dismiss_all(self) -> None:
        for notification_id in self._open_popups.ids():
            _close_notification(notification_id)

    def _close_expired(self) -> None:
        for notification_id in self._open_popups.ordinary_open_for(self._closes_ordinary_after_s):
            _close_notification(notification_id)

    def _follow(self, monitor: subprocess.Popen) -> None:
        for line in monitor.stdout:
            self._open_popups.read(line.rstrip("\n"))
