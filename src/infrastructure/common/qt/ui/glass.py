"""Frosted panes: the rounded rects of a window whose backdrop the compositor blurs."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Protocol

from PyQt6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QPainter, QWindow
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import glass_rim
from infrastructure.common.qt.ui.glass_matte import paint_matte
from infrastructure.common.qt.ui.theme import RimLight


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
_outline: RimLight | None = None

_GEOMETRY_EVENTS = frozenset({
    QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.Move, QEvent.Type.Resize,
})


def use(backdrop: Backdrop) -> None:
    global _backdrop
    _backdrop = backdrop


def outline_with(rim: RimLight | None) -> None:
    global _outline
    _outline = rim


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
        self._followed: QWindow | None = None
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
            self._follow_to_other_screens()
        if event.type() in _GEOMETRY_EVENTS:
            self.refresh()
        return False

    def _follow_to_other_screens(self) -> None:
        handle = self._window.windowHandle()
        if handle is None or handle is self._followed:
            return
        self._followed = handle
        handle.screenChanged.connect(self._report_at_the_new_scale)

    def _report_at_the_new_scale(self) -> None:
        self._reported = None
        self.refresh()

    def _report(self) -> None:
        if not self._window.isVisible():
            return
        panes = tuple(pane for pane in self._panes() if pane is not None)
        if panes != self._reported:
            self._reported = panes
            _backdrop.frost(self._window, panes)


class _OverPanes(QWidget):
    def __init__(self, window: QWidget, panes: Callable[[], Iterable[Pane | None]],
                 watched: Iterable[QWidget]) -> None:
        super().__init__(window)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._panes = panes
        for widget in (window, *watched):
            widget.installEventFilter(self)
        self._cover_the_window()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in _GEOMETRY_EVENTS:
            self._cover_the_window()
        return False

    def _cover_the_window(self) -> None:
        self.setGeometry(self.parentWidget().rect())
        self._take_its_place()
        self.update()

    def _take_its_place(self) -> None:
        raise NotImplementedError

    def _paint_pane(self, painter: QPainter, area: QRectF, radius: int) -> None:
        raise NotImplementedError

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        for pane in self._panes():
            if pane is not None:
                self._paint_pane(painter, QRectF(pane.rect), pane.radius)
        painter.end()


class PaneRims(_OverPanes):
    def __init__(self, window: QWidget, panes: Callable[[], Iterable[Pane | None]],
                 rim: RimLight, watched: Iterable[QWidget]) -> None:
        self._rim = rim
        super().__init__(window, panes, watched)

    def _take_its_place(self) -> None:
        self.raise_()

    def _paint_pane(self, painter: QPainter, area: QRectF, radius: int) -> None:
        glass_rim.stroke(painter, area, self._rim, radius)


class PaneMatte(_OverPanes):
    def _take_its_place(self) -> None:
        self.lower()

    def _paint_pane(self, painter: QPainter, area: QRectF, radius: int) -> None:
        paint_matte(painter, area, radius)


def outlining() -> bool:
    return _outline is not None and not refracting()


def frosting() -> bool:
    return not isinstance(_backdrop, NoBackdrop)


def refracting() -> bool:
    return _backdrop.refracts


def frost(window: QWidget, panes: Callable[[], Iterable[Pane | None]],
          watched: Iterable[QWidget] = ()) -> FrostedWindow | None:
    watched = tuple(watched)
    if outlining():
        PaneRims(window, panes, _outline, watched)
        if not frosting():
            PaneMatte(window, panes, watched)
    if not frosting():
        return None
    return FrostedWindow(window, panes, watched)
