"""A pick-one row showing a colour: a small swatch, what the colour is, and a chevron saying a picker opens from it."""

import qtawesome as qta
from PyQt6.QtWidgets import QFrame, QLabel

from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import (
    MARK_SIZE, choice_row_label, lay_out_as_choice_row,
)

_OPENS_GLYPH = "fa5s.chevron-right"
_SWATCH_RADIUS = 4


class ColorField(QFrame):
    def __init__(self, label: str, color: str | None) -> None:
        super().__init__()
        layout = lay_out_as_choice_row(self)
        self._swatch = QLabel()
        self._swatch.setFixedSize(MARK_SIZE, MARK_SIZE)
        layout.addWidget(self._swatch)
        self._label = QLabel()
        self._label.setStyleSheet(choice_row_label())
        layout.addWidget(self._label, 1)
        layout.addWidget(self._chevron())
        self.show_color(label, color)

    @staticmethod
    def _chevron() -> QLabel:
        chevron = QLabel()
        chevron.setStyleSheet("background: transparent;")
        chevron.setPixmap(
            qta.icon(_OPENS_GLYPH, color=styles.colors().text_caption).pixmap(MARK_SIZE, MARK_SIZE))
        return chevron

    @property
    def label(self) -> str:
        return self._label.text()

    def show_color(self, label: str, color: str | None) -> None:
        self._label.setText(label)
        self._swatch.setStyleSheet(
            f"background: {color or 'transparent'}; border-radius: {styles.rounded(_SWATCH_RADIUS)}px;")
