"""Which of the open windows belong to an app Kasual Desktop launched."""

from domain.catalog.app import App
from domain.catalog.window import Window
from domain.catalog.window_rules import (
    ProcessTree, belongs_to_app, is_app_running, runs_outside_the_process_of,
)
from domain.lifecycle.process_manager import ProcessManager
from domain.lifecycle.window_manager import WindowManager


class AppWindows:
    def __init__(
        self, window_manager: WindowManager, app_manager: ProcessManager,
        processes: ProcessTree = ProcessTree(),
    ) -> None:
        self._wm          = window_manager
        self._app_manager = app_manager
        self._processes   = processes

    def owns(self, app: App, window: Window) -> bool:
        return belongs_to_app(window, app, self._app_manager.running_pid(app.id), self._processes)

    def of(self, app: App) -> list[Window]:
        return [w for w in self._wm.cached_windows() if self.owns(app, w)]

    def of_the_whole_process(self, app: App) -> list[Window]:
        app_pid = self._app_manager.running_pid(app.id)
        return [w for w in self._wm.cached_windows()
                if self.owns(app, w) or (w.pid != 0 and app_pid in self._processes.lineage(w.pid))]

    def is_running(self, app: App) -> bool:
        return is_app_running(app, self._wm.cached_windows(), self._app_manager.is_running)

    def holds_screen(self, app: App) -> bool:
        return any(w.holds_screen for w in self.of(app))

    def come_from_another_client(self, app: App) -> bool:
        app_pid = self._app_manager.running_pid(app.id)
        return any(runs_outside_the_process_of(w, app_pid, self._processes) for w in self.of(app))
