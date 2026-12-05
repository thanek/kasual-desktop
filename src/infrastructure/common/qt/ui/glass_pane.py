"""Glass painted in Qt over the wallpaper Kasual Desktop draws itself: the scenery bent by a lens, tinted, lit at the rim."""

from collections.abc import Callable

from PyQt6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt
from PyQt6.QtGui import QLinearGradient, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import glass_rim, styles
from infrastructure.common.qt.ui.glass_lens import Lens, paint_lens
from infrastructure.common.qt.ui.scenery import Scenery
from infrastructure.common.qt.ui.theme import RimLight, TileFace


_home_view: Callable[[], QPixmap] | None = None
_home_in_front: Callable[[], bool] = lambda: False


def show_home_through(view: Callable[[], QPixmap], in_front: Callable[[], bool]) -> None:
    global _home_view, _home_in_front
    _home_view = view
    _home_in_front = in_front


def line_with_home(card: QWidget, radius: int, tint: tuple[str, int, int]) -> None:
    if _home_view is None or styles.tile_face() is not TileFace.GLASS or not _home_in_front():
        return
    GlassBacking(_home_seen_now(), radius, tint, card, shown=lambda: _home_in_front())


def _home_seen_now() -> Scenery:
    view = _home_view()
    seen = Scenery(view, styles.colors().backdrop)
    seen.fit(view.deviceIndependentSize().toSize())
    return seen


def paint_glass(widget: QWidget, scenery: Scenery, lens: Lens, radius: float,
                tint: tuple[str, int, int], rim: RimLight | None) -> None:
    area = QRectF(widget.rect())
    painter = QPainter(widget)
    paint_lens(painter, area, radius, lens, scenery.blurred(lens.blur),
               QPointF(widget.mapTo(widget.window(), QPoint(0, 0))))
    _tint(painter, area, radius, *tint)
    if rim is not None:
        glass_rim.stroke(painter, area, rim, radius)
    painter.end()


def glass_drawn_in_qt(scenery: Scenery | None) -> bool:
    return scenery is not None and styles.tile_face() is TileFace.GLASS


def resting_lens() -> Lens:
    look = styles.glass()
    return Lens(refraction=look.refraction, bevel=look.bevel, blur=look.blur)


class GlassBacking(QWidget):
    def __init__(self, scenery: Scenery, radius: int, tint: tuple[str, int, int],
                 parent: QWidget, *, shown: Callable[[], bool] = lambda: True) -> None:
        super().__init__(parent)
        self._shown = shown
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._scenery = scenery
        self._radius = radius
        self._tint = tint
        parent.installEventFilter(self)
        self.setGeometry(parent.rect())
        self.lower()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Resize:
            self.setGeometry(self.parentWidget().rect())
        return False

    def paintEvent(self, _event) -> None:
        if not self._shown():
            return
        rims = styles.rims()
        paint_glass(self, self._scenery, resting_lens(), self._radius, self._tint,
                    rims.plain if rims is not None else None)


def _tint(painter: QPainter, area: QRectF, radius: float, color: str, top: int, bottom: int) -> None:
    gradient = QLinearGradient(area.topLeft(), area.bottomLeft())
    gradient.setColorAt(0, styles.qcolor(color, top))
    gradient.setColorAt(1, styles.qcolor(color, bottom))
    shape = QPainterPath()
    shape.addRoundedRect(area, radius, radius)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.fillPath(shape, gradient)
    painter.restore()
