"""The glass behind a Liquid Glass tile: the wallpaper bent by a lens, tinted in the tile's colour, lit at the rim."""

from PyQt6.QtCore import QPoint, QPointF, QRectF, Qt
from PyQt6.QtGui import QLinearGradient, QPainter, QPainterPath
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import glass_rim, styles
from infrastructure.common.qt.ui.glass_lens import Lens, paint_lens
from infrastructure.common.qt.ui.scenery import Scenery
from infrastructure.common.qt.ui.theme import RimLight

_RAISED_REFRACTION = 1.8
_RAISED_BLUR = 1.5
_RAISED_HALFWAY = 0.5
_TINT_TOP_ALPHA = 85
_TINT_BOTTOM_ALPHA = 45


class GlassTile(QWidget):
    def __init__(self, scenery: Scenery, color: str, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._scenery = scenery
        self._color = color
        self._lift = 0.0

    def set_color(self, color: str) -> None:
        self._color = color
        self.update()

    def set_lift(self, lift: float) -> None:
        self._lift = lift
        self.update()

    def paintEvent(self, _event) -> None:
        area = QRectF(self.rect())
        radius = styles.shapes().tile_radius
        lens = self._lens()
        painter = QPainter(self)
        paint_lens(painter, area, radius, lens, self._scenery.blurred(lens.blur),
                   QPointF(self.mapTo(self.window(), QPoint(0, 0))))
        self._tint(painter, area, radius)
        rims = styles.rims()
        if rims is not None:
            glass_rim.stroke(painter, area, _between(rims.plain, rims.chosen, self._lift), radius)
        painter.end()

    def _lens(self) -> Lens:
        look = styles.glass()
        refraction = look.refraction * (1 + (_RAISED_REFRACTION - 1) * self._lift)
        blur = look.blur * (_RAISED_BLUR if self._lift >= _RAISED_HALFWAY else 1)
        return Lens(refraction=refraction, bevel=look.bevel, blur=blur)

    def _tint(self, painter: QPainter, area: QRectF, radius: float) -> None:
        gradient = QLinearGradient(area.topLeft(), area.bottomLeft())
        gradient.setColorAt(0, styles.qcolor(self._color, _TINT_TOP_ALPHA))
        gradient.setColorAt(1, styles.qcolor(self._color, _TINT_BOTTOM_ALPHA))
        shape = QPainterPath()
        shape.addRoundedRect(area, radius, radius)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillPath(shape, gradient)
        painter.restore()


def _between(low: RimLight, high: RimLight, share: float) -> RimLight:
    def mix(a: int, b: int) -> int:
        return round(a + (b - a) * share)
    return RimLight(lit=mix(low.lit, high.lit), shaded=mix(low.shaded, high.shaded),
                    counterlit=mix(low.counterlit, high.counterlit))
