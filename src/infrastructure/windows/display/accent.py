"""The accent colour of Windows, read from the registry and watched for changes."""

import ctypes
import logging
import winreg
from collections.abc import Callable
from ctypes import wintypes

from PyQt6.QtCore import QObject, QWinEventNotifier

logger = logging.getLogger(__name__)

_WINDOW_MANAGER_KEY = r"Software\Microsoft\Windows\DWM"
_ACCENT = "AccentColor"
_VALUE_WRITTEN = 0x00000004


def accent_from(value: object) -> str | None:
    if not isinstance(value, int):
        return None
    red, green, blue = value & 0xFF, value >> 8 & 0xFF, value >> 16 & 0xFF
    return f"#{red:02x}{green:02x}{blue:02x}"


class WindowsAccent(QObject):
    def __init__(self, parent: QObject | None = None, key_path: str = _WINDOW_MANAGER_KEY) -> None:
        super().__init__(parent)
        self._key_path = key_path
        self._accent = self._read()
        self._on_change: Callable[[], None] = lambda: None
        self._key: winreg.HKEYType | None = None
        self._notifier: QWinEventNotifier | None = None

    def accent(self) -> str | None:
        return self._accent

    def on_change(self, callback: Callable[[], None]) -> None:
        self._on_change = callback
        if self._notifier is None:
            self._watch()

    def _read(self) -> str | None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._key_path) as key:
                return accent_from(winreg.QueryValueEx(key, _ACCENT)[0])
        except OSError:
            return None

    def _watch(self) -> None:
        create_event = ctypes.windll.kernel32.CreateEventW
        create_event.restype = wintypes.HANDLE
        try:
            self._key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, self._key_path, 0, winreg.KEY_NOTIFY)
        except OSError as error:
            logger.warning("Changes of the Windows accent colour go unnoticed: %s", error)
            return
        self._changed = create_event(None, False, False, None)
        self._notifier = QWinEventNotifier(self._changed, self)
        self._notifier.activated.connect(self._registry_changed)
        self._ask_to_be_told()

    def _ask_to_be_told(self) -> None:
        ctypes.windll.advapi32.RegNotifyChangeKeyValue(
            wintypes.HKEY(self._key.handle), False, _VALUE_WRITTEN, wintypes.HANDLE(self._changed), True)

    def _registry_changed(self) -> None:
        self._ask_to_be_told()
        accent = self._read()
        if accent != self._accent:
            self._accent = accent
            self._on_change()
