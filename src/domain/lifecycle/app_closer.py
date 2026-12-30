"""Ending an app: by its process, by its windows or by asking the Steam client to exit."""

import logging

from domain.catalog.app import App
from domain.catalog.window import Window
from domain.lifecycle.app_windows import AppWindows
from domain.lifecycle.process_manager import ProcessManager
from domain.lifecycle.window_manager import WindowManager
from domain.shared.scheduler import Scheduler

logger = logging.getLogger(__name__)

_STEAM_EXIT = ("-shutdown",)
_APP_CLOSING_MS = 1500
_WINDOW_CLOSING_MS = 1000


class AppCloser:
    def __init__(self, window_manager: WindowManager, app_manager: ProcessManager,
                 windows: AppWindows, scheduler: Scheduler) -> None:
        self._wm          = window_manager
        self._app_manager = app_manager
        self._windows     = windows
        self._scheduler   = scheduler

    def close(self, app: App) -> None:
        shares_the_steam_process = app.steam_app_id is not None
        if shares_the_steam_process:
            self._close_windows(app, self._windows.of(app))
        elif self._app_manager.is_running(app.id) and not self._windows.come_from_another_client(app):
            self._end_process_of(app)
        elif app.is_steam_client and self._windows.is_running(app):
            self._ask_untracked_steam_to_exit(app)
        else:
            self._close_windows(app, self._windows.of(app))

    def close_window(self, window_id: str) -> None:
        self._wm.close_window(window_id)
        self._scheduler.call_later(_WINDOW_CLOSING_MS, self._wm.refresh_now)

    def _end_process_of(self, app: App) -> None:
        windows = self._windows.of_the_whole_process(app) if self._app_manager.terminates_without_warning else []
        if windows:
            self._close_windows(app, windows)
            self._app_manager.terminate_if_it_stays(app.id)
        else:
            self._app_manager.terminate(app.id)

    def _ask_untracked_steam_to_exit(self, app: App) -> None:
        self._app_manager.hand_over(app.command, _STEAM_EXIT)
        self._scheduler.call_later(_APP_CLOSING_MS, self._wm.refresh_now)

    def _close_windows(self, app: App, windows: list[Window]) -> None:
        logger.info("Closing %s via windows %s (keys=%s)",
                    app.id, [w.id for w in windows], app.window_match_keys)
        for window in windows:
            self._wm.close_window(window.id)
        self._scheduler.call_later(_APP_CLOSING_MS, self._wm.refresh_now)
