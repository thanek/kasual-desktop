"""A picker field showing a colour: a small swatch beside what the colour is."""

from PyQt6.QtWidgets import QLabel

from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import MARK_SIZE
from infrastructure.common.qt.ui.picker_field import PickerField

_SWATCH_RADIUS = 4


class ColorField(PickerField):
    def __init__(self, label: str, color: str | None) -> None:
        super().__init__(label)
        self._swatch = QLabel()
        self._swatch.setFixedSize(MARK_SIZE, MARK_SIZE)
        self._row.insertWidget(0, self._swatch)
        self.show_color(label, color)

    def show_color(self, label: str, color: str | None) -> None:
        self.show_label(label)
        self._swatch.setStyleSheet(
            f"background: {color or 'transparent'}; border-radius: {styles.rounded(_SWATCH_RADIUS)}px;")
