"""The keyboard as one more pad: every key Kasual Desktop understands reaches the screens as the pad event it stands for."""

from collections.abc import Callable
from typing import Protocol, runtime_checkable

from PyQt6.QtCore import QEvent, QObject
from PyQt6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit, QTextEdit

from domain.input.pad_control import PadControl
from domain.shared.event_emitter import EventEmitter, Unsubscribe
from kasual_kit.keyboard import KEY_EVENTS
from kasual_kit.navigation import Event

_TYPING_WIDGETS = (QLineEdit, QTextEdit, QPlainTextEdit)


@runtime_checkable
class ScreenWithSwitches(Protocol):
    def focus_is_on_a_switch(self) -> bool: ...


class KeyboardPad(QObject):
    def __init__(self, pad: PadControl, app: QApplication) -> None:
        super().__init__(app)
        self._pad = pad
        self._escape_means: Callable[[], Event] = lambda: Event.CANCEL
        self._keys_used = EventEmitter[None]()
        app.installEventFilter(self)

    def on_keys_used(self, handler: Callable[[], None]) -> Unsubscribe:
        return self._keys_used.subscribe(lambda _nothing: handler())

    def used_in_the_app_in_front(self) -> None:
        self._keys_used.emit(None)

    def let_escape_mean(self, meaning: Callable[[], Event]) -> None:
        self._escape_means = meaning

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.KeyPress or self._someone_is_typing():
            return False
        pad_event = KEY_EVENTS.get(event.key())
        if pad_event is None:
            return False
        self._keys_used.emit(None)
        self._pad.inject(self._meaning_here(pad_event))
        return True

    def _meaning_here(self, pad_event: Event) -> Event:
        if pad_event is Event.CANCEL:
            return self._escape_means()
        if pad_event is Event.ACTIONS and self._a_switch_is_focused():
            return Event.SELECT
        return pad_event

    def _a_switch_is_focused(self) -> bool:
        screen = getattr(self._pad.top_handler(), "__self__", None)
        return isinstance(screen, ScreenWithSwitches) and screen.focus_is_on_a_switch()

    @staticmethod
    def _someone_is_typing() -> bool:
        return isinstance(QApplication.focusWidget(), _TYPING_WIDGETS)
