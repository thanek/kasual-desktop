"""Keeps the foreground on our window while the pad drives us.

Steam brings itself to the front when the guide button is released, which is right
after that same button was meant for us, and it does so from behind other windows
too. So nothing may come forward on the guide button, and the app beneath us never;
any other window coming forward is somebody's choice.

The same button closes the menu, and Steam answers that too. The pad is no longer ours
by then, so until the button settles the foreground is kept for the app beneath.
"""

import logging
import time
from typing import Protocol

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QWidget

from infrastructure.windows.wm import foreground

logger = logging.getLogger(__name__)

_CHECK_EVERY_MS = 30

# An app that insists wins in the end, rather than have the screen flicker for good.
_MAX_RETAKES_IN_A_ROW = 5
_IN_A_ROW_S = 2.0


class GuideButton(Protocol):
    def guide_held(self) -> bool: ...
    def guide_in_use(self) -> bool: ...


class ForegroundKeeper:
    def __init__(self) -> None:
        self._widget: QWidget | None = None
        self._last_other_window: int | None = None
        self._app_beneath: int | None = None
        self._retakes_in_a_row = 0
        self._retaken_at = 0.0
        self._timer: QTimer | None = None
        self._guide: GuideButton | None = None

    def watch_guide(self, guide: GuideButton) -> None:
        self._guide = guide

    def other_window_in_front(self, window: int) -> None:
        if self._widget is not None and self._is_refused(window):
            return
        self._last_other_window = window

    def take(self, widget: QWidget) -> None:
        # Every other time Windows hands the foreground over on the bare show(), so
        # what is in front by now may already be the overlay itself.
        window = foreground.current_window()
        if window and not foreground.is_ours(window):
            self._last_other_window = window
        self._app_beneath = self._last_other_window
        self._widget = widget
        self._retakes_in_a_row = 0
        foreground.take_foreground(int(widget.winId()))
        self._start_checking()

    def pad_holder_changed(self, kasual_desktop_holds_it: bool) -> None:
        if kasual_desktop_holds_it:
            return
        if self._widget is not None and self._app_beneath is not None \
                and self._guide is not None and self._guide.guide_held():
            self._widget = None
            self._retakes_in_a_row = 0
        else:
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
        if self._widget is None and not self._guide.guide_in_use():
            self._let_go()
            return
        if self._widget is not None and not self._widget.isVisible():
            return
        if not self._is_refused(foreground.current_window()):
            return
        now = time.monotonic()
        if now - self._retaken_at > _IN_A_ROW_S:
            self._retakes_in_a_row = 0
        if self._retakes_in_a_row == _MAX_RETAKES_IN_A_ROW:
            logger.warning("Another app keeps taking the foreground; leaving it there")
            self._let_go()
            return
        self._retakes_in_a_row += 1
        self._retaken_at = now
        logger.info("Another app took the foreground back; taking it again")
        foreground.take_foreground(self._rightful_window())

    def _rightful_window(self) -> int:
        if self._widget is None:
            return self._app_beneath
        # Taking the foreground also raises the window, and raising the Desktop would
        # bury the menu open above it.
        return foreground.our_topmost_window() or int(self._widget.winId())

    def _is_refused(self, window: int) -> bool:
        if not window or foreground.is_ours(window):
            return False
        if window == self._app_beneath:
            return self._widget is not None
        return self._guide is not None and self._guide.guide_in_use()
