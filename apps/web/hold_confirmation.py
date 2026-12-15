"""Says again and again that something on the pad is held, so silence means the release may be on its way."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QObject, QTimer

from kasual_kit.pad_controls import PadButton
from kasual_kit.pad_frame import PadAnalog, PadFrame

INTERVAL_MS = 100
HELD_FROM = 0.5


class HoldConfirmation(QObject):
    def __init__(self, confirm: Callable[[], None], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._buttons: set[PadButton] = set()
        self._analogs: set[PadAnalog] = set()
        self._timer = QTimer(self)
        self._timer.setInterval(INTERVAL_MS)
        self._timer.timeout.connect(confirm)

    @property
    def is_confirming(self) -> bool:
        return self._timer.isActive()

    def follow(self, frame: PadFrame) -> None:
        self._buttons.update(frame.pressed)
        self._buttons.difference_update(frame.released)
        for analog, value in frame.analogs.items():
            if abs(value) >= HELD_FROM:
                self._analogs.add(analog)
            else:
                self._analogs.discard(analog)
        self._confirm_only_a_hold()

    def follow_the_pad_holder(self, kasual_desktop_holds_it: bool) -> None:
        if kasual_desktop_holds_it:
            self._buttons.clear()
            self._analogs.clear()
            self._confirm_only_a_hold()

    def _confirm_only_a_hold(self) -> None:
        if not (self._buttons or self._analogs):
            self._timer.stop()
        elif not self._timer.isActive():
            self._timer.start()
