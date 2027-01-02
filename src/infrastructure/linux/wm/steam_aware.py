from __future__ import annotations

from PyQt6.QtCore import QObject

from infrastructure.linux.wm.base import LinuxPollingWindowManager
from infrastructure.linux.wm.steam_focus import SteamFocusRecovery, XWaylandSteamFocus


class SteamAwareWindowManager(LinuxPollingWindowManager):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._steam_focus = SteamFocusRecovery(
            self.cached_windows, XWaylandSteamFocus(), parent=self)

    def screen_given_to_app(self) -> None:
        self._steam_focus.start()

    def keyboard_lent_to_menu(self) -> None:
        self._steam_focus.stop()

    def keyboard_back_from_menu(self) -> None:
        self._steam_focus.start()

    def raise_self(self) -> None:
        super().raise_self()
        self._steam_focus.stop()

    def close(self) -> None:
        super().close()
        self._steam_focus.stop()
