"""Centred card crediting a library sound: its title, author, license and where it comes from."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QLabel, QPushButton, QVBoxLayout

from domain.audio.background_sound import LibrarySound
from domain.input.pad_control import PadControl
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from infrastructure.common.qt.ui import styles
from kasual_kit.navigation import Event
from .base_overlay import BaseOverlay

_CARD_WIDTH = 760
_GAP_BETWEEN_CREDITS = 14


class SoundCredits(BaseOverlay):
    closed = pyqtSignal()

    def __init__(self, sound: LibrarySound, gamepad: PadControl, feedback: Feedback,
                 dim: bool = True) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, dim=dim)
        self._build(sound)
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    def _build(self, sound: LibrarySound) -> None:
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card = self.build_card(_CARD_WIDTH)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(4)
        layout.addWidget(self._text(sound.title, styles.label(26)))
        for caption, lines in (
                (translate("Kasual Desktop", "Author"), (sound.author,)),
                (translate("Kasual Desktop", "License"), (sound.license.name, sound.license.url)),
                (translate("Kasual Desktop", "Source"), (sound.source_url,))):
            layout.addSpacing(_GAP_BETWEEN_CREDITS)
            layout.addWidget(self._text(caption, styles.label(16, styles.colors().text_caption)))
            for line in lines:
                layout.addWidget(self._text(line, styles.label(18)))
        layout.addSpacing(_GAP_BETWEEN_CREDITS)
        layout.addWidget(self._text(
            translate("Kasual Desktop", "Adapted to play in a loop in Kasual Desktop."),
            styles.label(16, styles.colors().text_caption)))
        layout.addSpacing(2 * _GAP_BETWEEN_CREDITS)
        layout.addWidget(self._close_button(), alignment=Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(card)

    @staticmethod
    def _text(text: str, style: str) -> QLabel:
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setStyleSheet(style)
        return label

    def _close_button(self) -> QPushButton:
        button = QPushButton(translate("Kasual Desktop", "Close"))
        button.setMinimumSize(200, 64)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        styles.style_dialog_button(button, role="primary", focused=True)
        button.clicked.connect(self._close)
        return button

    def _handle_pad(self, event: str) -> None:
        if event in (Event.SELECT, Event.CANCEL, Event.ACTIONS):
            self._close()

    def _on_outside_click(self) -> None:
        self._close()

    def _close(self) -> None:
        if self._dismiss(sound=Cue.POPUP_CLOSE):
            self.closed.emit()
