import logging
import time
from typing import Protocol

from PyQt6 import sip
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QWidget

from infrastructure.windows.wm import foreground

logger = logging.getLogger(__name__)

_CHECK_EVERY_MS = 30
_RETAKES_BEFORE_YIELDING_TO_AN_INSISTENT_APP = 5
_IN_A_ROW_S = 2.0


class GuideButton(Protocol):
    def guide_held(self) -> bool: ...
    def guide_in_use(self) -> bool: ...
    def window_guide_was_pressed_over(self) -> int: ...


class ForegroundKeeper:
    def __init__(self) -> None:
        self._taken: list[QWidget] = []
        self._last_other_window: int | None = None
        self._app_beneath: int | None = None
        self._retakes_in_a_row = 0
        self._retaken_at = 0.0
        self._timer: QTimer | None = None
        self._guide: GuideButton | None = None

    @property
    def _widget(self) -> QWidget | None:
        while self._taken and sip.isdeleted(self._taken[-1]):
            self._taken.pop()
        return self._taken[-1] if self._taken else None

    def watch_guide(self, guide: GuideButton) -> None:
        self._guide = guide

    def other_window_in_front(self, window: int) -> None:
        if self._widget is not None and self._is_refused(window):
            self._uncover_app_beneath(window)
            return
        self._last_other_window = window

    def _uncover_app_beneath(self, covering: int) -> None:
        if self._app_beneath not in (None, covering):
            foreground.put_beneath(covering, self._app_beneath)

    def take(self, widget: QWidget) -> None:
        self._remember_other_window_unless_ours_is_already_in_front()
        in_front = self._last_other_window
        self._app_beneath = self._last_other_window = self._app_guide_was_pressed_over() or in_front
        if in_front is not None:
            self._uncover_app_beneath(in_front)
        self._taken = [other for other in self._taken if other is not widget] + [widget]
        self._retakes_in_a_row = 0
        foreground.take_foreground(int(widget.winId()))
        self._start_checking()

    def leave(self, widget: QWidget) -> None:
        self._taken = [other for other in self._taken if other is not widget]

    def _app_guide_was_pressed_over(self) -> int | None:
        if not self._guide_in_use():
            return None
        window = self._guide.window_guide_was_pressed_over()
        return window if foreground.is_open(window) and not foreground.is_ours(window) else None

    def _remember_other_window_unless_ours_is_already_in_front(self) -> None:
        window = foreground.current_window()
        if window and not foreground.is_ours(window):
            self._last_other_window = window

    def pad_holder_changed(self, kasual_desktop_holds_it: bool) -> None:
        if kasual_desktop_holds_it:
            return
        if self._is_being_closed_with_guide_over_an_app():
            self._keep_app_beneath_in_front_until_guide_settles()
        else:
            self._let_go()

    def _is_being_closed_with_guide_over_an_app(self) -> bool:
        return (self._widget is not None and self._app_beneath is not None
                and self._guide is not None and self._guide.guide_held())

    def _keep_app_beneath_in_front_until_guide_settles(self) -> None:
        self._taken.clear()
        self._retakes_in_a_row = 0

    def _let_go(self) -> None:
        self._taken.clear()
        self._app_beneath = None
        if self._timer is not None:
            self._timer.stop()

    def _start_checking(self) -> None:
        if self._timer is None:
            self._timer = QTimer()
            self._timer.setInterval(_CHECK_EVERY_MS)
            self._timer.timeout.connect(self._check)
        self._timer.start()

    def _check(self) -> None:
        if self._widget is None and not self._guide_in_use():
            self._let_go()
            return
        if self._widget is not None and not self._widget.isVisible():
            return
        if not self._is_refused(foreground.current_window()):
            return
        now = time.monotonic()
        if now - self._retaken_at > _IN_A_ROW_S:
            self._retakes_in_a_row = 0
        if self._retakes_in_a_row == _RETAKES_BEFORE_YIELDING_TO_AN_INSISTENT_APP:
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
        return self._our_window_that_buries_no_other_when_raised()

    def _our_window_that_buries_no_other_when_raised(self) -> int:
        return foreground.our_topmost_window() or int(self._widget.winId())

    def _is_refused(self, window: int) -> bool:
        if not window or foreground.is_ours(window):
            return False
        if window == self._app_beneath:
            return self._widget is not None
        return self._guide_in_use()

    def _guide_in_use(self) -> bool:
        return self._guide is not None and self._guide.guide_in_use()
