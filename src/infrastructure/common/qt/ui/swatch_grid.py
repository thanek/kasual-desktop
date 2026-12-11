"""A grid of colour swatches to pick one from, with a pad cursor's focus and the chosen colour marked."""

from collections.abc import Callable, Sequence

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGridLayout, QPushButton, QWidget

from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.hover import bind_hover

SWATCH_PX = 88
SWATCH_GAP_PX = 16
COLUMNS = 10
_SWATCH_RADIUS_PX = 16


def grid_width(count: int) -> int:
    return min(count, COLUMNS) * (SWATCH_PX + SWATCH_GAP_PX)


def is_in_top_row(index: int) -> bool:
    return index < COLUMNS


def is_in_bottom_row(index: int, count: int) -> bool:
    return index // COLUMNS == (count - 1) // COLUMNS


def _paint_swatch(swatch: QPushButton, color: str, border: str) -> None:
    swatch.setStyleSheet(
        f"QPushButton {{ background-color: {color};"
        f" border: 3px solid {border};"
        f" border-radius: {styles.rounded(_SWATCH_RADIUS_PX)}px; }}"
    )


def _swatch_border(*, focused: bool, chosen: bool) -> str:
    colors = styles.colors()
    if focused:
        return colors.text
    return colors.accent if chosen else colors.swatch_idle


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
        self._swatches = [self._swatch(index, on_pick, on_hover) for index in range(len(self._colors))]
        for index, swatch in enumerate(self._swatches):
            grid.addWidget(swatch, index // COLUMNS, index % COLUMNS)

    @staticmethod
    def _swatch(index: int, on_pick: Callable[[int], None],
                on_hover: Callable[[int], None]) -> QPushButton:
        swatch = QPushButton()
        swatch.setFixedSize(SWATCH_PX, SWATCH_PX)
        swatch.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        swatch.clicked.connect(lambda _checked=False: on_pick(index))
        bind_hover(swatch, lambda: on_hover(index))
        return swatch

    def swatch(self, index: int) -> QPushButton:
        return self._swatches[index]

    def render(self, *, focused: int | None, chosen: str | None) -> None:
        for index, (swatch, color) in enumerate(zip(self._swatches, self._colors)):
            _paint_swatch(swatch, color,
                         _swatch_border(focused=index == focused, chosen=color == chosen))
