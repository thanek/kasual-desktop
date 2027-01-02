"""Window managers for wlroots compositors that speak a JSON IPC CLI (Sway, Hyprland)."""

from __future__ import annotations

import json
import logging

from PyQt6.QtCore import QObject

from infrastructure.linux import cli
from infrastructure.linux.wm.base import LinuxPollingWindowManager
from infrastructure.linux.wm.steam_focus import SteamFocusRecovery, XWaylandSteamFocus

logger = logging.getLogger(__name__)


class WlrootsWindowManager(LinuxPollingWindowManager):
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

    def _run(self, args: list[str]) -> None:
        cli.run(args)

    def _run_reply(self, args: list[str]) -> str:
        return cli.reply(args)

    def _run_json(self, args: list[str]):
        out = cli.output(args)
        if out is None:
            return None
        try:
            return json.loads(out)
        except json.JSONDecodeError as exc:
            logger.warning("%s query failed: %s", args[0], exc)
            return None
