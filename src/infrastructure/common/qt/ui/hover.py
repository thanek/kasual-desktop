"""Hover that only a moving mouse can give: a parked pointer that surfaces map under, or that is seen through another of Kasual Desktop's surfaces, is no move, since Wayland tells a surface where the pointer is on it but never where the surface is."""

from collections.abc import Callable

from PyQt6 import sip
from PyQt6.QtCore import QEvent, QObject, QPoint, QPointF, pyqtSignal
from PyQt6.QtGui import QCursor, QGuiApplication
from PyQt6.QtWidgets import QWidget


class HoverReporting:
    """Emits ``hovered`` on real pointer entries only — an enter at the position
    latched by the last leave is Qt mapping the widget under a parked cursor.

    Mix in before the QWidget base: PyQt dispatches virtual events to class
    methods only.
    """

    hovered = pyqtSignal()

    _pos_at_leave: QPoint | None = None

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        synthetic = event.globalPosition().toPoint() == self._pos_at_leave
        self._pos_at_leave = None
        if not synthetic:
            self.hovered.emit()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._pos_at_leave = QCursor.pos()


def bind_hover(widget: QWidget, on_enter: Callable[[], None]) -> None:
    def enter(event) -> None:
        type(widget).enterEvent(widget, event)
        on_enter()
    widget.enterEvent = enter


class _PointerMotion(QObject):
    def __init__(self) -> None:
        super().__init__()
        self._last: tuple[int, QPointF] | None = None
        self.moves = 0

    def watch_every_window(self) -> None:
        for window in QGuiApplication.topLevelWindows():
            window.installEventFilter(self)

    def forget_where_it_was(self) -> None:
        self._last = None

    def eventFilter(self, window: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.MouseMove:
            here = (sip.unwrapinstance(window), event.position())
            if self._last is not None and self._last[0] == here[0] and self._last[1] != here[1]:
                self.moves += 1
            self._last = here
        return False


_motion: _PointerMotion | None = None


def watch_pointer_motion() -> _PointerMotion:
    global _motion
    if _motion is None:
        _motion = _PointerMotion()
    _motion.watch_every_window()
    return _motion


class ParkedCursorGate:
    def __init__(self) -> None:
        self._moves_when_parked: int | None = None

    def block_until_moved(self) -> None:
        motion = watch_pointer_motion()
        motion.forget_where_it_was()
        self._moves_when_parked = motion.moves

    def park_here(self) -> None:
        self.block_until_moved()

    def lets_through(self) -> bool:
        if self._moves_when_parked is None:
            return True
        if watch_pointer_motion().moves == self._moves_when_parked:
            return False
        self._moves_when_parked = None
        return True
