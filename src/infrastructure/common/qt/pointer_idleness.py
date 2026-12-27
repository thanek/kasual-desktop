"""Tells when the mouse has rested for a moment and when it moves again."""

from collections.abc import Callable

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtGui import QCursor

_POLL_MS = 100
_IDLE_MS = 1000


class PointerIdleness(QObject):
    def __init__(self, parent: QObject | None, *,
                 on_rest: Callable[[], None], on_move: Callable[[], None]) -> None:
        super().__init__(parent)
        self._on_rest = on_rest
        self._on_move = on_move
        self._resting = False
        self._idle_ms = 0
        self._last_pos = QCursor.pos()
        # Polls position instead of filtering motion events: Wayland delivers no
        # button-less MouseMove without per-widget mouse tracking, so a poll is
        # the only uniform reach across every surface (bare wallpaper included).
        self._timer = QTimer(self)
        self._timer.setInterval(_POLL_MS)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._resting = False
        self._idle_ms = 0
        self._last_pos = QCursor.pos()
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def _tick(self) -> None:
        pos = QCursor.pos()
        if pos != self._last_pos:
            self._last_pos = pos
            self._idle_ms = 0
            if self._resting:
                self._resting = False
                self._on_move()
            return
        if self._resting:
            return
        self._idle_ms += _POLL_MS
        if self._idle_ms >= _IDLE_MS:
            self._resting = True
            self._on_rest()
