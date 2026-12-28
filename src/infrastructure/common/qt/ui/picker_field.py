"""A row showing what is chosen, with a chevron saying a picker opens from it."""

import qtawesome as qta
from PyQt6.QtWidgets import QFrame, QLabel

from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import (
    MARK_SIZE, choice_row_label, lay_out_as_choice_row,
)

_OPENS_GLYPH = "fa5s.chevron-right"


class PickerField(QFrame):
    def __init__(self, label: str) -> None:
        super().__init__()
        self._row = lay_out_as_choice_row(self)
        self._label = QLabel(label)
        self._label.setStyleSheet(choice_row_label())
        self._row.addWidget(self._label, 1)
        self._row.addWidget(self._chevron())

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

    def show_label(self, label: str) -> None:
        self._label.setText(label)
