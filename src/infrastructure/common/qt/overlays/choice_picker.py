"""Centred modal for picking one entry of a short list, offered over the field that shows it."""

from collections.abc import Callable, Sequence
from functools import partial

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QLabel, QVBoxLayout

from domain.input.pad_control import PadControl
from domain.menu.cursor import MenuCursor
from domain.shared.choice import Choice
from domain.shared.feedback import Cue, Feedback
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import style_choice_row
from infrastructure.common.qt.ui.hover import bind_hover
from .base_overlay import BaseOverlay
from .settings_rows import choice_frame

_CARD_WIDTH_PX = 680
_ROW_SPACING_PX = 8
_MAX_LABEL_CHARS = 60


class ChoicePicker(BaseOverlay):
    closed = pyqtSignal()

    def __init__(self, title: str, choices: Sequence[Choice], on_pick: Callable[[object], None],
                 gamepad: PadControl, feedback: Feedback, dim: bool = True) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, dim=dim)
        self._choices = tuple(choices)
        self._on_pick = on_pick
        self._cursor = MenuCursor(
            count=lambda: len(self._choices),
            render=lambda _index: self._render(),
            on_activate=self._pick,
            on_dismiss=self._close,
            feedback=feedback,
        )
        self._build(title)
        self._cursor.reset(next((i for i, choice in enumerate(self._choices) if choice.chosen), 0))
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    def _build(self, title: str) -> None:
        layout = QVBoxLayout(self.build_card(_CARD_WIDTH_PX))
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(_ROW_SPACING_PX)
        heading = QLabel(title)
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading.setStyleSheet(styles.label(24) + "padding-bottom: 10px;")
        layout.addWidget(heading)
        self._rows = [choice_frame(choice, _MAX_LABEL_CHARS).frame for choice in self._choices]
        for index, row in enumerate(self._rows):
            row.mousePressEvent = partial(self._pick_by_pointer, index)
            bind_hover(row, partial(self._cursor.hover, index))
            layout.addWidget(row)

    def _handle_pad(self, event: str) -> None:
        self._cursor.handle_pad(event)

    def _render(self) -> None:
        for index, row in enumerate(self._rows):
            style_choice_row(row, selected=index == self._cursor.index)
        self._trail.move_to(self._rows[self._cursor.index])

    def _on_outside_click(self) -> None:
        self._close()

    def _pick_by_pointer(self, index: int, _event) -> None:
        self._pick(index)

    def _pick(self, index: int) -> None:
        if self._dismiss(sound=Cue.SELECT):
            self.closed.emit()
            self._on_pick(self._choices[index].value)

    def _close(self) -> None:
        if self._dismiss(sound=Cue.POPUP_CLOSE):
            self.closed.emit()
