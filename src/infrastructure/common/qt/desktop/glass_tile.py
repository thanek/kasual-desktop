"""The glass behind a Liquid Glass tile: the wallpaper bent by a lens, tinted in the tile's colour, lit at the rim."""

from dataclasses import replace

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.glass_lens import Lens
from infrastructure.common.qt.ui.glass_pane import paint_glass, resting_lens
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
        rims = styles.rims()
        rim = _between(rims.plain, rims.chosen, self._lift) if rims is not None else None
        paint_glass(self, self._scenery, self._lens(), styles.shapes().tile_radius,
                    (self._color, _TINT_TOP_ALPHA, _TINT_BOTTOM_ALPHA), rim)

    def _lens(self) -> Lens:
        resting = resting_lens()
        refraction = resting.refraction * (1 + (_RAISED_REFRACTION - 1) * self._lift)
        blur = resting.blur * (_RAISED_BLUR if self._lift >= _RAISED_HALFWAY else 1)
        return replace(resting, refraction=refraction, blur=blur)


def _between(low: RimLight, high: RimLight, share: float) -> RimLight:
    def mix(a: int, b: int) -> int:
        return round(a + (b - a) * share)
    return RimLight(lit=mix(low.lit, high.lit), shaded=mix(low.shaded, high.shaded),
                    counterlit=mix(low.counterlit, high.counterlit))
