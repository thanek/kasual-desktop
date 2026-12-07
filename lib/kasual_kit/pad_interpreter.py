"""Turns normalized gamepad input into navigation events, the same way on every platform."""

from __future__ import annotations

from collections.abc import Callable

from kasual_kit.direction_repeat import DirectionRepeat
from kasual_kit.pad_controls import PadAxis, PadButton, PadTrigger
from kasual_kit.navigation import Event

TILT_THRESHOLD = 0.3
TILT_RESET     = 0.18
PULL_THRESHOLD = 0.6
PULL_RESET     = 0.2
SCROLL_FIRST_REPEAT = 0.2
SCROLL_PACES = ((0.9, 0.04), (0.6, 0.08), (0.0, 0.14))

_BUTTON_EVENTS: dict[PadButton, Event] = {
    PadButton.SOUTH: Event.SELECT,
    PadButton.EAST:  Event.CANCEL,
    PadButton.NORTH: Event.ACTIONS,
    PadButton.TL:    Event.SECTION_PREV,
    PadButton.TR:    Event.SECTION_NEXT,
    PadButton.TL2:   Event.VOLUME_DOWN,
    PadButton.TR2:   Event.VOLUME_UP,
}

_AXIS_EVENTS: dict[PadAxis, tuple[Event, Event]] = {
    PadAxis.HORIZONTAL: (Event.LEFT, Event.RIGHT),
    PadAxis.VERTICAL:   (Event.UP, Event.DOWN),
    PadAxis.SCROLL:     (Event.SCROLL_UP, Event.SCROLL_DOWN),
}

_TRIGGER_EVENTS: dict[PadTrigger, Event] = {
    PadTrigger.LEFT:  Event.VOLUME_DOWN,
    PadTrigger.RIGHT: Event.VOLUME_UP,
}

PAD_EVENTS: frozenset[Event] = frozenset(
    {*_BUTTON_EVENTS.values(), *_TRIGGER_EVENTS.values(),
     *(event for pair in _AXIS_EVENTS.values() for event in pair)})


class PadInterpreter:
    def __init__(
        self,
        on_event: Callable[[str], None],
        on_home_chord: Callable[[], None],
        repeat: DirectionRepeat | None = None,
    ) -> None:
        self._on_event = on_event
        self._on_home_chord = on_home_chord
        self._repeat = repeat or DirectionRepeat()
        self._held: set[PadButton] = set()
        self._tilted: dict[PadAxis, Event] = {}
        self._pulled: set[PadTrigger] = set()
        self._pending: list[Event] = []

    def press(self, button: PadButton) -> None:
        self._held.add(button)
        event = _BUTTON_EVENTS.get(button)
        if event is not None:
            self._on_event(event)
        elif button is PadButton.START and PadButton.SELECT in self._held:
            self._on_home_chord()

    def release(self, button: PadButton) -> None:
        self._held.discard(button)

    def tilt(self, axis: PadAxis, deflection: float) -> None:
        negative, positive = _AXIS_EVENTS[axis]
        current = self._tilted.get(axis)
        if deflection < -TILT_THRESHOLD and current is not negative:
            self._start_moving(axis, negative)
        elif deflection > TILT_THRESHOLD and current is not positive:
            self._start_moving(axis, positive)
        elif abs(deflection) < TILT_RESET:
            self._stop_moving(axis)
        if axis is PadAxis.SCROLL and axis in self._tilted:
            self._repeat.pace(self._tilted[axis], _scroll_pace(abs(deflection)))

    def pull(self, trigger: PadTrigger, amount: float) -> None:
        if amount > PULL_THRESHOLD and trigger not in self._pulled:
            self._pulled.add(trigger)
            self._on_event(_TRIGGER_EVENTS[trigger])
        elif amount < PULL_RESET:
            self._pulled.discard(trigger)

    def end_of_frame(self) -> None:
        for event in dict.fromkeys(self._pending):
            self._on_event(event)
        self._pending.clear()

    def emit_due_repeat(self) -> None:
        direction = self._repeat.due()
        if direction is not None:
            self._on_event(direction)

    def repeat_timeout(self, default: float) -> float:
        return self._repeat.next_timeout(default)

    def reset(self) -> None:
        self._held.clear()
        self._tilted.clear()
        self._pulled.clear()
        self._pending.clear()
        self._repeat.clear()

    def _start_moving(self, axis: PadAxis, direction: Event) -> None:
        self._tilted[axis] = direction
        self._pending.append(direction)
        self._repeat.press(direction, SCROLL_FIRST_REPEAT if axis is PadAxis.SCROLL else None)

    def _stop_moving(self, axis: PadAxis) -> None:
        previous = self._tilted.pop(axis, None)
        if previous is not None:
            self._repeat.release(previous)


def _scroll_pace(deflection: float) -> float:
    return next(interval for least, interval in SCROLL_PACES if deflection >= least)
