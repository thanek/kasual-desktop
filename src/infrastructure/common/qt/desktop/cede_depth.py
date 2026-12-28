"""Depth of the ceded Desktop under a running app, tracked as the app restacks."""

import logging

from collections.abc import Callable

from domain.catalog.app import App
from domain.catalog.window import Window
from domain.lifecycle.cede_depth import CedeDepth
from domain.lifecycle.process_manager import ProcessManager
from domain.lifecycle.window_manager import WindowManager
from domain.shared.event_emitter import Unsubscribe
from infrastructure.common.qt.desktop.app_windows import (
    app_holds_screen, app_window_fullscreen, launch_has_a_window)

logger = logging.getLogger(__name__)


class CedeDepthWatcher(CedeDepth):
    # KWin stacks a fullscreen window over layer-shell TOP only while it holds focus.

    def __init__(
        self,
        wm:          WindowManager,
        app_manager: ProcessManager,
        on_sink:     Callable[[bool], None],
        on_reveal:   Callable[[bool], None],
    ) -> None:
        self._wm          = wm
        self._app_manager = app_manager
        self._on_sink     = on_sink
        self._on_reveal   = on_reveal

        self._app:      App | None         = None
        self._unsub:    Unsubscribe | None = None
        self._sunk:     bool               = False
        self._revealed: bool               = False

    @property
    def is_armed(self) -> bool:
        return self._app is not None

    def arm(self, app: App) -> None:
        self.cancel()
        self._app = app
        self._unsub = self._wm.on_windows_updated(self._on_windows)

    def cancel(self) -> None:
        if self._app is None:
            return
        self._app = None
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        self._set_sunk(False)
        self._set_revealed(False)

    def _on_windows(self, windows: list[Window]) -> None:
        app = self._app
        if app is None:
            return
        app_shows_an_ordinary_window = (
            launch_has_a_window(app, windows, self._app_manager)
            and not app_holds_screen(app, windows, self._app_manager))
        self._set_sunk(app_shows_an_ordinary_window or _focus_on_an_ordinary_window(windows))
        self._set_revealed(not app_window_fullscreen(app, windows, self._app_manager))

    def _set_sunk(self, sunk: bool) -> None:
        if sunk == self._sunk:
            return
        self._sunk = sunk
        logger.info('Ceded Desktop %s the app', 'sinks under' if sunk else 'floats over')
        self._on_sink(sunk)

    def _set_revealed(self, revealed: bool) -> None:
        if revealed == self._revealed:
            return
        self._revealed = revealed
        logger.info('Ceded Desktop %s', 'shows around the app' if revealed else 'is covered by the app')
        self._on_reveal(revealed)


def _focus_on_an_ordinary_window(windows: list[Window]) -> bool:
    return any(w.active and not w.holds_screen for w in windows)
