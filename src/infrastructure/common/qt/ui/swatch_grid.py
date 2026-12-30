"""A grid of colour swatches to pick one from, with a pad cursor's focus and the chosen colour marked."""

from collections.abc import Callable, Sequence

import qtawesome as qta
from PyQt6.QtCore import QRect, QRectF, Qt
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtWidgets import QGridLayout, QPushButton, QWidget

from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.hover import bind_hover
from infrastructure.common.qt.ui.theme import ink_on

SWATCH_PX = 88
SWATCH_GAP_PX = 16
COLUMNS = 10
_FACE_INSET_PX = 8
_FACE_OUTLINE_PX = 2
_FOCUS_RING_PX = 4
_CHECK_MARK_GLYPH = "fa5s.check"
_CHECK_MARK_PX = 36


def grid_width(count: int) -> int:
    return min(count, COLUMNS) * (SWATCH_PX + SWATCH_GAP_PX)


def is_in_top_row(index: int) -> bool:
    return index < COLUMNS


def is_in_bottom_row(index: int, count: int) -> bool:
    return index // COLUMNS == (count - 1) // COLUMNS


class Swatch(QPushButton):
    def __init__(self, color: str) -> None:
        super().__init__()
        self._color = color
        self._focused = False
        self._chosen = False
        self.setFixedSize(SWATCH_PX, SWATCH_PX)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    @property
    def focused(self) -> bool:
        return self._focused

    @property
    def chosen(self) -> bool:
        return self._chosen

    def mark(self, *, focused: bool, chosen: bool) -> None:
        if (focused, chosen) != (self._focused, self._chosen):
            self._focused, self._chosen = focused, chosen
            self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors = styles.colors()
        self._paint_shape(painter, _FACE_INSET_PX, colors.swatch_idle, _FACE_OUTLINE_PX, self._color)
        if self._focused:
            self._paint_shape(painter, 0, colors.text, _FOCUS_RING_PX)
        if self._chosen:
            self._paint_check_mark(painter)

    def _paint_shape(self, painter: QPainter, inset: int, outline: str, outline_px: int,
                     fill: str | None = None) -> None:
        painter.setPen(QPen(styles.qcolor(outline), outline_px))
        painter.setBrush(Qt.BrushStyle.NoBrush if fill is None else styles.qcolor(fill))
        middle_of_the_outline = inset + outline_px / 2
        shape = QRectF(self.rect()).adjusted(
            middle_of_the_outline, middle_of_the_outline, -middle_of_the_outline, -middle_of_the_outline)
        radius = styles.shapes().roundness * shape.width() / 2
        painter.drawRoundedRect(shape, radius, radius)

    def _paint_check_mark(self, painter: QPainter) -> None:
        place = QRect(0, 0, _CHECK_MARK_PX, _CHECK_MARK_PX)
        place.moveCenter(self.rect().center())
        qta.icon(_CHECK_MARK_GLYPH, color=ink_on(self._color)).paint(painter, place)


class SwatchGrid(QWidget):
    def __init__(self, colors: Sequence[str], on_pick: Callable[[int], None],
                 on_hover: Callable[[int], None]) -> None:
        super().__init__()
        self._colors = tuple(colors)
        self.setStyleSheet("background: transparent;")
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(SWATCH_GAP_PX)
        grid.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._swatches = [self._swatch(index, color, on_pick, on_hover)
                          for index, color in enumerate(self._colors)]
        for index, swatch in enumerate(self._swatches):
            grid.addWidget(swatch, index // COLUMNS, index % COLUMNS)

    @staticmethod
    def _swatch(index: int, color: str, on_pick: Callable[[int], None],
                on_hover: Callable[[int], None]) -> Swatch:
        swatch = Swatch(color)
        swatch.clicked.connect(lambda _checked=False: on_pick(index))
        bind_hover(swatch, lambda: on_hover(index))
        return swatch

    def swatch(self, index: int) -> Swatch:
        return self._swatches[index]

    def render(self, *, focused: int | None, chosen: str | None) -> None:
        for index, (swatch, color) in enumerate(zip(self._swatches, self._colors)):
            swatch.mark(focused=index == focused, chosen=color == chosen)
