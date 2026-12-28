"""Recognizes the buttons that recall the Home menu, and says what the app in front still gets of them."""

from __future__ import annotations

import threading
from collections.abc import Callable
from enum import Enum, auto

from domain.input.vocabulary import CHORDS, RecallKeys, Trigger
from kasual_kit.pad_controls import PadButton

HOLD_SECONDS = 1.0

TimerFactory = Callable[[float, Callable[[], None]], object]


class Forwarding(Enum):
    AS_IT_HAPPENS = auto()
    HELD_BACK     = auto()
    AS_A_CLICK    = auto()


class RecallTrigger:
    def __init__(
        self,
        keys: RecallKeys,
        on_recall: Callable[[], None],
        *,
        hold_seconds: float = HOLD_SECONDS,
        timer_factory: TimerFactory = threading.Timer,
    ) -> None:
        self._keys          = keys
        self._on_recall     = on_recall
        self._hold_seconds  = hold_seconds
        self._timer_factory = timer_factory
        self._timer         = None
        self._recalled      = False
        self._held_back     = False

    def press(self, *, kasual_active: bool, trigger: Trigger) -> Forwarding:
        self._disarm()
        self._recalled = False
        self._held_back = kasual_active or trigger.keys is self._keys
        if not self._held_back:
            return Forwarding.AS_IT_HAPPENS
        if kasual_active or not trigger.is_hold:
            self._fire_recall()
        else:
            self._timer = self._timer_factory(self._hold_seconds, self._fire_recall)
            self._timer.start()
        return Forwarding.HELD_BACK

    def release(self, *, suppressed: bool) -> Forwarding:
        self._disarm()
        if not self._held_back:
            return Forwarding.AS_IT_HAPPENS
        self._held_back = False
        return Forwarding.HELD_BACK if self._recalled or suppressed else Forwarding.AS_A_CLICK

    def break_off(self) -> None:
        self._disarm()

    def cancel(self) -> None:
        self._disarm()
        self._recalled = False
        self._held_back = False

    def _disarm(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _fire_recall(self) -> None:
        self._recalled = True
        self._on_recall()


class RecallChords:
    def __init__(self, on_recall: Callable[[], None], *,
                 timer_factory: TimerFactory = threading.Timer) -> None:
        self._recalls = {keys: RecallTrigger(keys, on_recall, timer_factory=timer_factory) for keys in CHORDS}
        self._down: set[PadButton] = set()
        self._completed_by: dict[PadButton, RecallTrigger] = {}

    def press(self, button: PadButton, *, kasual_active: bool, trigger: Trigger) -> Forwarding:
        self._down.add(button)
        completed = next((keys for keys, chord in CHORDS.items() if button in chord and chord <= self._down), None)
        if completed is None:
            return Forwarding.AS_IT_HAPPENS
        self._completed_by[button] = self._recalls[completed]
        return self._recalls[completed].press(kasual_active=kasual_active, trigger=trigger)

    def release(self, button: PadButton, *, suppressed: bool) -> Forwarding:
        self._down.discard(button)
        completed = self._completed_by.pop(button, None)
        if completed is not None:
            return completed.release(suppressed=suppressed)
        for keys, chord in CHORDS.items():
            if button in chord:
                self._recalls[keys].break_off()
        return Forwarding.AS_IT_HAPPENS

    def cancel(self) -> None:
        self._down.clear()
        self._completed_by.clear()
        for recall in self._recalls.values():
            recall.cancel()
