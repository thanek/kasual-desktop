"""The desktop environment's own windows, kept out of sight while an app owns the screen."""

from collections.abc import Callable

from domain.catalog.window import Window
from domain.catalog.window_rules import ProcessTree
from domain.lifecycle.process_manager import ProcessManager
from domain.lifecycle.window_manager import WindowManager


class ForeignWindows:
    def __init__(
        self, window_manager: WindowManager, app_manager: ProcessManager,
        processes: ProcessTree = ProcessTree(),
    ) -> None:
        self._wm          = window_manager
        self._app_manager = app_manager
        self._processes   = processes
        self._put_away: list[str] = []

    def put_away_all_but(self, kept: Callable[[Window], bool]) -> None:
        launched_by_kasual = set(self._app_manager.all_running_pids())
        for window in self._wm.cached_windows():
            in_the_way = (window.in_sight and window.id not in self._put_away
                          and not kept(window)
                          and not self._started_by(window, launched_by_kasual))
            if in_the_way:
                self._wm.put_away_window(window.id)
                self._put_away.append(window.id)

    def bring_back(self) -> None:
        still_open = {window.id for window in self._wm.cached_windows()}
        for window_id in self._put_away:
            if window_id in still_open:
                self._wm.bring_back_window(window_id)
        self._put_away.clear()

    def _started_by(self, window: Window, pids: set[int]) -> bool:
        return bool(window.pid) and bool(self._processes.lineage(window.pid) & pids)
