"""The desktop's accent colour, read from the XDG desktop portal and watched for changes."""

from collections.abc import Callable

from PyQt6.QtCore import QObject, pyqtSlot
from PyQt6.QtDBus import QDBus, QDBusConnection, QDBusMessage
from PyQt6.QtGui import QColor

_PORTAL = "org.freedesktop.portal.Desktop"
_PORTAL_PATH = "/org/freedesktop/portal/desktop"
_SETTINGS = "org.freedesktop.portal.Settings"
_APPEARANCE = "org.freedesktop.appearance"
_ACCENT = "accent-color"
_PATIENCE_MS = 2000


def accent_from(value: object) -> str | None:
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        return None
    if not all(isinstance(channel, float) and 0.0 <= channel <= 1.0 for channel in value):
        return None
    return QColor.fromRgbF(*value).name()


class PortalAppearance(QObject):
    def __init__(self, bus: QDBusConnection | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._bus = bus or QDBusConnection.sessionBus()
        self._accent = self._read_accent()
        self._on_change: Callable[[], None] = lambda: None

    def accent(self) -> str | None:
        return self._accent

    def on_change(self, callback: Callable[[], None]) -> None:
        self._on_change = callback
        self._bus.connect(_PORTAL, _PORTAL_PATH, _SETTINGS, "SettingChanged", self._setting_changed)

    def _read_accent(self) -> str | None:
        call = QDBusMessage.createMethodCall(_PORTAL, _PORTAL_PATH, _SETTINGS, "ReadOne")
        call.setArguments([_APPEARANCE, _ACCENT])
        reply = self._bus.call(call, QDBus.CallMode.Block, _PATIENCE_MS)
        if reply.type() != QDBusMessage.MessageType.ReplyMessage or not reply.arguments():
            return None
        return accent_from(reply.arguments()[0])

    @pyqtSlot(QDBusMessage)
    def _setting_changed(self, message: QDBusMessage) -> None:
        namespace, key, value = message.arguments()
        if (namespace, key) != (_APPEARANCE, _ACCENT) or accent_from(value) == self._accent:
            return
        self._accent = accent_from(value)
        self._on_change()
