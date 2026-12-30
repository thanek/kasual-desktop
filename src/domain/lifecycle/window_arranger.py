"""Bringing one app's windows to the front while minimizing the rest."""

from __future__ import annotations

from domain.catalog.app import App
from domain.lifecycle.app_windows import AppWindows
from domain.lifecycle.process_manager import ProcessManager
from domain.lifecycle.window_manager import WindowManager


class WindowArranger:
    def __init__(self, window_manager: WindowManager, app_manager: ProcessManager,
                 windows: AppWindows) -> None:
        self._wm          = window_manager
        self._app_manager = app_manager
        self._windows     = windows

    def arrange(self, activate_pid: int | None = None) -> None:
        if activate_pid is not None:
            self._wm.activate_windows_for_pids({activate_pid})
        self._minimize_all_but(activate_pid)

    def raise_app(self, app: App) -> None:
        pid = self._app_manager.running_pid(app.id)
        windows_are_the_process_own = app.steam_app_id is None and not app.opens_a_game_without_a_known_window
        own_windows = [] if windows_are_the_process_own and pid is not None else self._windows.of(app)
        if not own_windows:
            self.arrange(pid)
            return
        for window in own_windows:
            self._wm.activate_window(window.id)
        self._minimize_all_but(pid)

    def _minimize_all_but(self, pid: int | None) -> None:
        others = set(self._app_manager.all_running_pids()) - {pid}
        if others:
            self._wm.minimize_windows_for_pids(others)
