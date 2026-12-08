"""Bringing one app's windows to the front while minimizing the rest."""

from __future__ import annotations

from domain.catalog.app import App
from domain.catalog.window_rules import ProcessTree, belongs_to_app
from domain.lifecycle.process_manager import ProcessManager
from domain.lifecycle.window_manager import WindowManager


class WindowArranger:
    """Activates an app's windows and minimizes the other running apps."""

    def __init__(
        self, window_manager: WindowManager, app_manager: ProcessManager,
        processes: ProcessTree = ProcessTree(),
    ) -> None:
        self._wm          = window_manager
        self._app_manager = app_manager
        self._processes   = processes

    def arrange(self, activate_pid: int | None = None) -> None:
        """Activate windows for activate_pid and minimize all other running apps."""
        all_pids = set(self._app_manager.all_running_pids())
        exclude: set[int] = set()
        if activate_pid is not None:
            self._wm.activate_windows_for_pids({activate_pid})
            exclude = {activate_pid}
        other_pids = all_pids - exclude
        if other_pids:
            self._wm.minimize_windows_for_pids(other_pids)

    def raise_app(self, app: App) -> None:
        pid = self._app_manager.running_pid(app.id)
        windows_are_the_process_own = app.steam_app_id is None and not app.opens_a_game_without_a_known_window
        if windows_are_the_process_own and pid is not None:
            self.arrange(pid)
            return
        own_windows = [w.id for w in self._wm.cached_windows()
                       if belongs_to_app(w, app, pid, self._processes)]
        if not own_windows:
            self.arrange(pid)
            return
        for win_id in own_windows:
            self._wm.activate_window(win_id)
        others = set(self._app_manager.all_running_pids())
        others.discard(pid)
        if others:
            self._wm.minimize_windows_for_pids(others)
