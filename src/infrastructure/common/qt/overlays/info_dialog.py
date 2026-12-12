from typing import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QPushButton, QLabel, QVBoxLayout, QWidget,
)

from domain.input.pad_control import PadControl
from kasual_kit.navigation import Event
from domain.shared.feedback import Cue, Feedback
from infrastructure.common.qt.ui import styles
from .base_overlay import BaseOverlay


class InfoDialog(BaseOverlay):
    """
    Fullscreen overlay displaying an informational message with a single OK button.
    """

    def __init__(
        self,
        message: str,
        on_confirmed: Callable[[], None],
        gamepad: PadControl,
        feedback: Feedback,
        parent: QWidget | None = None,
    ):
        super().__init__(gamepad, self._handle_pad, feedback, parent)
        self._on_confirmed = on_confirmed

        layout = self.build_message_card(message)

        self._btn_ok = QPushButton("✔  " + self.tr("OK"))
        self._btn_ok.setMinimumSize(200, 80)
        self._btn_ok.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        styles.style_dialog_button(self._btn_ok, role="primary", focused=True)
        self._btn_ok.clicked.connect(self._confirm)
        layout.addWidget(self._btn_ok, alignment=Qt.AlignmentFlag.AlignCenter)


        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    def _handle_pad(self, event: str) -> None:
        if event in (Event.SELECT, Event.CANCEL, Event.ACTIONS):
            self._confirm()

    def _confirm(self) -> None:
        if self._dismiss(sound=Cue.SELECT):
            self._on_confirmed()
