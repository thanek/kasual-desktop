"""Recognizes the buttons that recall the Home menu, and says what the app in front still gets of them."""

from __future__ import annotations

import threading
from collections.abc import Callable
from enum import Enum, auto

from domain.input.recall_buttons import RecallButton
from domain.input.vocabulary import Shortcut

HOLD_SECONDS = 1.0

TimerFactory = Callable[[float, Callable[[], None]], object]


class Forwarding(Enum):
    AS_IT_HAPPENS = auto()
    HELD_BACK     = auto()
    AS_A_CLICK    = auto()


class RecallTrigger:
    def __init__(
        self,
        buttons: frozenset[RecallButton],
        on_recall: Callable[[], None],
        *,
        hold_seconds: float = HOLD_SECONDS,
        timer_factory: TimerFactory = threading.Timer,
    ) -> None:
        self.buttons        = buttons
        self._on_recall     = on_recall
        self._hold_seconds  = hold_seconds
        self._timer_factory = timer_factory
        self._timer         = None
        self._held_back     = False
        self._owed_to_app   = False

    def press(self, *, kasual_active: bool, trigger: Shortcut) -> Forwarding:
        self._disarm()
        self._held_back = trigger.buttons == self.buttons
        self._owed_to_app = self._held_back and not kasual_active
        if not self._held_back:
            return Forwarding.AS_IT_HAPPENS
        if not trigger.is_hold:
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
        return Forwarding.AS_A_CLICK if self._owed_to_app and not suppressed else Forwarding.HELD_BACK

    def break_off(self) -> None:
        self._disarm()

    def cancel(self) -> None:
        self._disarm()
        self._held_back = False
        self._owed_to_app = False

    def _disarm(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _fire_recall(self) -> None:
        self._owed_to_app = False
        self._on_recall()


class RecallChords:
    def __init__(self, on_recall: Callable[[], None], *,
                 timer_factory: TimerFactory = threading.Timer) -> None:
        self._on_recall = on_recall
        self._timer_factory = timer_factory
        self._down: set[RecallButton] = set()
        self._completed_by: dict[RecallButton, RecallTrigger] = {}

    def press(self, button: RecallButton, *, kasual_active: bool, trigger: Shortcut) -> Forwarding:
        self._down.add(button)
        if (left_over := self._completed_by.pop(button, None)) is not None:
            left_over.cancel()
        if button not in trigger.buttons or not trigger.buttons <= self._down:
            return Forwarding.AS_IT_HAPPENS
        completed = self._completed_by[button] = RecallTrigger(
            trigger.buttons, self._on_recall, timer_factory=self._timer_factory)
        return completed.press(kasual_active=kasual_active, trigger=trigger)

    def release(self, button: RecallButton, *, suppressed: bool) -> Forwarding:
        self._down.discard(button)
        completed = self._completed_by.pop(button, None)
        if completed is not None:
            return completed.release(suppressed=suppressed)
        for recall in list(self._completed_by.values()):
            if button in recall.buttons:
                recall.break_off()
        return Forwarding.AS_IT_HAPPENS

    def cancel(self) -> None:
        self._down.clear()
        for recall in list(self._completed_by.values()):
            recall.cancel()
        self._completed_by.clear()
