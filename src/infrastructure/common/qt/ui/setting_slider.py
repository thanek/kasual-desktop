"""A row of a settings list holding a slider: what it sets, the slider and the level it stands at."""

from collections.abc import Callable

from PyQt6.QtCore import QSignalBlocker, Qt
from PyQt6.QtWidgets import QFrame, QLabel, QSlider

from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import choice_row_label, lay_out_as_choice_row

_SLIDER_SHARE = 2


class SettingSlider(QFrame):
    def __init__(self, label: str, lowest: int, highest: int, step: int, level: int,
                 level_label: Callable[[int], str], on_slide: Callable[[int], None]) -> None:
        super().__init__()
        self._level_label = level_label
        layout = lay_out_as_choice_row(self)
        self._label = QLabel(label)
        self._label.setStyleSheet(choice_row_label())
        layout.addWidget(self._label, 1)
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(lowest, highest)
        self._slider.setSingleStep(step)
        self._slider.setPageStep(step)
        self._slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._slider.setStyleSheet(styles.slider())
        self._slider.valueChanged.connect(on_slide)
        layout.addWidget(self._slider, _SLIDER_SHARE)
        self._value = QLabel()
        self._value.setStyleSheet(choice_row_label())
        self._value.ensurePolished()
        self._value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._value.setMinimumWidth(self._value.fontMetrics().horizontalAdvance(level_label(highest)))
        layout.addWidget(self._value)
        self.show_level(level)

    @property
    def label(self) -> str:
        return self._label.text()

    @property
    def level(self) -> int:
        return self._slider.value()

    def show_level(self, level: int) -> None:
        with QSignalBlocker(self._slider):
            self._slider.setValue(level)
        self._value.setText(self._level_label(level))
