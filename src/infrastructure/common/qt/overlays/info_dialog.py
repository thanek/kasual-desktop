from typing import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent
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

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = self.build_card(680)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(48, 48, 48, 48)
        layout.setSpacing(36)

        lbl = QLabel(message)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setWordWrap(True)
        lbl.setStyleSheet("font-size: 26px; color: white; background: transparent;")
        layout.addWidget(lbl)

        self._btn_ok = QPushButton("✔  " + self.tr("OK"))
        self._btn_ok.setMinimumSize(200, 80)
        self._btn_ok.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        styles.style_dialog_button(self._btn_ok, role="primary", focused=True)
        self._btn_ok.clicked.connect(self._confirm)
        layout.addWidget(self._btn_ok, alignment=Qt.AlignmentFlag.AlignCenter)

        outer.addWidget(card)

        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    def _handle_pad(self, event: str) -> None:
        if event in (Event.SELECT, Event.CANCEL, Event.ACTIONS):
            self._confirm()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Escape):
            self._confirm()

    def _confirm(self) -> None:
        if self._dismiss(sound=Cue.SELECT):
            self._on_confirmed()
