"""Snapshot-based WindowManager for Linux compositors, where a launched app's windows may belong to its child processes."""

from __future__ import annotations

from dataclasses import replace

from domain.catalog.window import Window
from infrastructure.common.qt.polling_window_manager import PollingWindowManager
from infrastructure.linux.proc import expand_pid_tree, game_identity


class LinuxPollingWindowManager(PollingWindowManager):
    def raise_self(self) -> None:
        # Layer-shell surfaces (and GNOME's helper extension) keep Kasual Desktop above apps.
        pass

    def _identified(self, window: Window) -> Window:
        return replace(window, game_identity=game_identity(window.pid))

    def _owned_pids(self, pids: set[int]) -> set[int]:
        return expand_pid_tree(pids)

    def activate_windows_for_pids(self, pids: set[int]) -> None:
        for window in self._windows_for_pids(pids):
            self.activate_window(window.id)

    def minimize_windows_for_pids(self, pids: set[int]) -> None:
        for window in self._windows_for_pids(pids):
            self._minimize(window.id)

    def _minimize(self, window_id: str) -> None:
        self.put_away_window(window_id)
