"""Keeps the foreground on our overlay against the app it was taken from.

Steam brings itself to the front when the guide button is released, which is right
after that same button opened the menu over it. Only that app is refused: any other
window coming forward is somebody's choice.
"""

import logging

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QWidget

from infrastructure.windows.wm import foreground

logger = logging.getLogger(__name__)

_CHECK_EVERY_MS = 30

# An app that insists wins in the end, rather than have the screen flicker for good.
_MAX_RETAKES = 5


class ForegroundKeeper:
    def __init__(self) -> None:
        self._widget: QWidget | None = None
        self._last_other_window: int | None = None
        self._app_beneath: int | None = None
        self._retakes_left = 0
        self._timer: QTimer | None = None

    def other_window_in_front(self, window: int) -> None:
        self._last_other_window = window

    def take(self, widget: QWidget) -> None:
        # Every other time Windows hands the foreground over on the bare show(), so
        # what is in front by now may already be the overlay itself.
        window = foreground.current_window()
        if window and not foreground.is_ours(window):
            self._last_other_window = window
        self._app_beneath = self._last_other_window
        self._widget = widget
        self._retakes_left = _MAX_RETAKES
        foreground.take_foreground(int(widget.winId()))
        if self._app_beneath is not None:
            self._start_checking()

    def pad_holder_changed(self, kasual_desktop_holds_it: bool) -> None:
        if not kasual_desktop_holds_it:
            self._let_go()

    def _let_go(self) -> None:
        self._widget = self._app_beneath = None
        if self._timer is not None:
            self._timer.stop()

    def _start_checking(self) -> None:
        if self._timer is None:
            self._timer = QTimer()
            self._timer.setInterval(_CHECK_EVERY_MS)
            self._timer.timeout.connect(self._check)
        self._timer.start()

    def _check(self) -> None:
        if foreground.current_window() != self._app_beneath or not self._widget.isVisible():
            return
        if self._retakes_left == 0:
            logger.warning("The app beneath keeps taking the foreground; leaving it there")
            self._let_go()
            return
        self._retakes_left -= 1
        logger.info("The app beneath took the foreground back; taking it again")
        foreground.take_foreground(int(self._widget.winId()))
