"""Navigation events, with auto-repeat, and the live analog state for a bundled app."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QObject, QTimer

from kasual_kit.navigation import Event
from kasual_kit.pad_frame import PadAnalog, PadFrame, feed
from kasual_kit.pad_interpreter import PadInterpreter
from kasual_kit.pad_source import PadSource

_NO_REPEAT_PENDING_S = 1.0

DPAD_ONLY = frozenset({PadAnalog.DPAD_X, PadAnalog.DPAD_Y})
DPAD_AND_LEFT_STICK = DPAD_ONLY | {PadAnalog.LEFT_X, PadAnalog.LEFT_Y}
_STEERING_ANALOGS = DPAD_AND_LEFT_STICK


class NavigationFeed(QObject):
    def __init__(self, source: PadSource, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._event_handlers: list[Callable[[Event], None]] = []
        self._frame_handlers: list[Callable[[PadFrame], None]] = []
        self._analogs: dict[PadAnalog, float] = {}
        self._steering = DPAD_AND_LEFT_STICK
        self._interpreter = PadInterpreter(on_event=self._emit, on_home_chord=_kasual_desktop_owns_home)
        self._repeat = QTimer(self)
        self._repeat.setSingleShot(True)
        self._repeat.timeout.connect(self._emit_due_repeat)
        source.on_frame(self._receive)

    def on_event(self, handler: Callable[[Event], None]) -> None:
        self._event_handlers.append(handler)

    def on_frame(self, handler: Callable[[PadFrame], None]) -> None:
        self._frame_handlers.append(handler)

    def analog(self, control: PadAnalog) -> float:
        return self._analogs.get(control, 0.0)

    def steer_with(self, analogs: frozenset[PadAnalog]) -> None:
        self._steering = analogs
        self.reset()

    def reset(self) -> None:
        self._interpreter.reset()
        self._repeat.stop()

    def _receive(self, frame: PadFrame) -> None:
        self._analogs.update(frame.analogs)
        feed(self._interpreter, self._steering_only(frame))
        for handler in self._frame_handlers:
            handler(frame)
        self._schedule_repeat()

    def _steering_only(self, frame: PadFrame) -> PadFrame:
        ignored = _STEERING_ANALOGS - self._steering
        return PadFrame(
            pressed=frame.pressed, released=frame.released,
            analogs={analog: value for analog, value in frame.analogs.items() if analog not in ignored},
        )

    def _emit(self, event: Event) -> None:
        for handler in self._event_handlers:
            handler(event)

    def _emit_due_repeat(self) -> None:
        self._interpreter.emit_due_repeat()
        self._schedule_repeat()

    def _schedule_repeat(self) -> None:
        wait_s = self._interpreter.repeat_timeout(_NO_REPEAT_PENDING_S)
        if wait_s < _NO_REPEAT_PENDING_S:
            self._repeat.start(max(1, round(wait_s * 1000)))
        else:
            self._repeat.stop()


def _kasual_desktop_owns_home() -> None:
    pass
