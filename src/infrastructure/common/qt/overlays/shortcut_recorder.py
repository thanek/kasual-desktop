from collections.abc import Callable

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QLabel, QVBoxLayout

from domain.input.own_shortcut import MOST_BUTTONS, ShortcutRecording, refusal_of
from domain.input.pad_control import PadControl
from domain.input.recall_buttons import RecallButton
from domain.input.recall_shortcut import buttons_label, refusal_label
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from infrastructure.common.qt.ui import styles
from kasual_kit.navigation import Event
from kasual_kit.pad_controls import PadFamily
from .base_overlay import BaseOverlay

_CARD_WIDTH_PX = 680
_BUTTONS_HEIGHT_PX = 90
_NOTE_HEIGHT_PX = 80
_SILENCE_IS_EXPLAINED_AFTER_MS = 6000
_NOTHING_HEARD = "…"


class ShortcutRecorder(BaseOverlay):
    closed = pyqtSignal()

    def __init__(self, on_recorded: Callable[[frozenset[RecallButton]], None], family: PadFamily,
                 gamepad: PadControl, feedback: Feedback, dim: bool = True) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, dim=dim)
        self._on_recorded = on_recorded
        self._family = family
        self._recording = ShortcutRecording()
        self._silence = QTimer(self, singleShot=True, interval=_SILENCE_IS_EXPLAINED_AFTER_MS)
        self._silence.timeout.connect(self._explain_the_silence)
        self._build()
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()
        self.gone.connect(gamepad.hear_held_buttons(self._handler, self._take))
        self.gone.connect(self._silence.stop)
        self._silence.start()

    @property
    def shown_buttons(self) -> str:
        return self._buttons.text()

    @property
    def note(self) -> str:
        return self._note.text()

    def _build(self) -> None:
        layout = QVBoxLayout(self.build_card(_CARD_WIDTH_PX))
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(16)
        title = QLabel(translate("Kasual Desktop", "Press a button or a combination"))
        title.setStyleSheet(styles.label(24))
        self._buttons = QLabel(_NOTHING_HEARD)
        self._buttons.setWordWrap(True)
        self._buttons.setFixedHeight(_BUTTONS_HEIGHT_PX)
        self._buttons.setStyleSheet(styles.label(32, styles.colors().accent))
        self._note = QLabel(self._instructions())
        self._note.setWordWrap(True)
        self._note.setFixedHeight(_NOTE_HEIGHT_PX)
        self._note.setStyleSheet(styles.label(18, styles.colors().text_soft))
        for label in (title, self._buttons, self._note):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label)

    def _instructions(self) -> str:
        return translate(
            "Kasual Desktop", "Up to {0} buttons at once. Release them to finish, press {1} to cancel."
        ).format(MOST_BUTTONS, buttons_label([RecallButton.B], self._family))

    def _explain_the_silence(self) -> None:
        self._note.setText(translate(
            "Kasual Desktop", "If a button does not show up here, it cannot be used. "
                              "The pad's own software may let you assign another one to it."))

    def _take(self, held: frozenset[RecallButton]) -> None:
        self._silence.stop()
        recorded = self._recording.take(held)
        if self._recording.is_backing_out:
            self._close()
        elif recorded is None:
            self._buttons.setText(buttons_label(self._recording.heard, self._family) or _NOTHING_HEARD)
            self._note.setText(self._instructions())
        else:
            self._judge(recorded)

    def _judge(self, recorded: frozenset[RecallButton]) -> None:
        refusal = refusal_of(recorded)
        if refusal is not None:
            self._note.setText(refusal_label(refusal, self._family))
            self._feedback.play(Cue.POPUP_CLOSE)
        elif self._dismiss(sound=Cue.SELECT):
            self.closed.emit()
            self._on_recorded(recorded)

    def _handle_pad(self, event: str) -> None:
        if event == Event.CANCEL:
            self._close()

    def _on_outside_click(self) -> None:
        self._close()

    def _close(self) -> None:
        if self._dismiss(sound=Cue.POPUP_CLOSE):
            self.closed.emit()
