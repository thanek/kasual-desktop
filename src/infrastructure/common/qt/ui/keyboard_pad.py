"""The keyboard as one more pad: every key Kasual Desktop understands reaches the screens as the pad event it stands for."""

from collections.abc import Callable

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit, QTextEdit

from domain.input.pad_control import PadControl
from kasual_kit.navigation import Event

KEY_EVENTS: dict[Qt.Key, Event] = {
    Qt.Key.Key_Up:           Event.UP,
    Qt.Key.Key_Down:         Event.DOWN,
    Qt.Key.Key_Left:         Event.LEFT,
    Qt.Key.Key_Right:        Event.RIGHT,
    Qt.Key.Key_Return:       Event.SELECT,
    Qt.Key.Key_Enter:        Event.SELECT,
    Qt.Key.Key_Escape:       Event.CANCEL,
    Qt.Key.Key_Space:        Event.ACTIONS,
    Qt.Key.Key_BracketLeft:  Event.SECTION_PREV,
    Qt.Key.Key_BracketRight: Event.SECTION_NEXT,
    Qt.Key.Key_Minus:        Event.VOLUME_DOWN,
    Qt.Key.Key_Equal:        Event.VOLUME_UP,
    Qt.Key.Key_PageUp:       Event.SCROLL_UP,
    Qt.Key.Key_PageDown:     Event.SCROLL_DOWN,
}

_TYPING_WIDGETS = (QLineEdit, QTextEdit, QPlainTextEdit)


class KeyboardPad(QObject):
    def __init__(self, pad: PadControl, app: QApplication) -> None:
        super().__init__(app)
        self._pad = pad
        self._escape_means: Callable[[], Event] = lambda: Event.CANCEL
        app.installEventFilter(self)

    def let_escape_mean(self, meaning: Callable[[], Event]) -> None:
        self._escape_means = meaning

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.KeyPress or self._someone_is_typing():
            return False
        pad_event = KEY_EVENTS.get(event.key())
        if pad_event is None:
            return False
        self._pad.inject(self._escape_means() if pad_event is Event.CANCEL else pad_event)
        return True

    @staticmethod
    def _someone_is_typing() -> bool:
        return isinstance(QApplication.focusWidget(), _TYPING_WIDGETS)
