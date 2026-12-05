"""Frosted panes: the rounded rects of a window whose backdrop the compositor blurs."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Protocol

from PyQt6.QtCore import QEvent, QObject, QPoint, QRect, QTimer
from PyQt6.QtWidgets import QWidget


@dataclass(frozen=True)
class Pane:
    rect: QRect
    radius: int


class Backdrop(Protocol):
    refracts: bool

    def prepare(self, window: QWidget) -> None: ...
    def frost(self, window: QWidget, panes: tuple[Pane, ...]) -> None: ...


class NoBackdrop(Backdrop):
    refracts = False

    def prepare(self, window: QWidget) -> None:
        pass

    def frost(self, window: QWidget, panes: tuple[Pane, ...]) -> None:
        pass


_backdrop: Backdrop = NoBackdrop()

_GEOMETRY_EVENTS = frozenset({
    QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.Move, QEvent.Type.Resize,
})


def use(backdrop: Backdrop) -> None:
    global _backdrop
    _backdrop = backdrop


def pane_over(widget: QWidget, window: QWidget, radius: int) -> Pane | None:
    if not widget.isVisibleTo(window) or widget.width() <= 0 or widget.height() <= 0:
        return None
    return Pane(QRect(widget.mapTo(window, QPoint(0, 0)), widget.size()), radius)


class FrostedWindow(QObject):
    def __init__(self, window: QWidget, panes: Callable[[], Iterable[Pane | None]],
                 watched: Iterable[QWidget]) -> None:
        super().__init__(window)
        self._window = window
        self._panes = panes
        self._reported: tuple[Pane, ...] | None = None
        self._report_soon = QTimer(self)
        self._report_soon.setSingleShot(True)
        self._report_soon.timeout.connect(self._report)
        for widget in (window, *watched):
            widget.installEventFilter(self)
        _backdrop.prepare(window)

    def refresh(self) -> None:
        self._report_soon.start(0)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._window and event.type() == QEvent.Type.Show:
            self._reported = None
        if event.type() in _GEOMETRY_EVENTS:
            self.refresh()
        return False

    def _report(self) -> None:
        if not self._window.isVisible():
            return
        panes = tuple(pane for pane in self._panes() if pane is not None)
        if panes != self._reported:
            self._reported = panes
            _backdrop.frost(self._window, panes)


def frosting() -> bool:
    return not isinstance(_backdrop, NoBackdrop)


def refracting() -> bool:
    return _backdrop.refracts


def frost(window: QWidget, panes: Callable[[], Iterable[Pane | None]],
          watched: Iterable[QWidget] = ()) -> FrostedWindow | None:
    if not frosting():
        return None
    return FrostedWindow(window, panes, watched)
