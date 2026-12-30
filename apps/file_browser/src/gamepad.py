"""Gamepad input for File Browser: browse mode and media mode, each with its own keys."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtWidgets import QWidget

from kasual_kit.key_presses import Key, press
from kasual_kit.navigation import Event
from kasual_kit.navigation_feed import DPAD_AND_LEFT_STICK, DPAD_ONLY, NavigationFeed
from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog, PadFrame
from kasual_kit.pad_source import pad_source_for

BROWSE = "browse"
MEDIA = "media"

_DEAD_ZONE = 0.15

_KEYS: dict[str, dict[Event, Key]] = {
    BROWSE: {
        Event.SELECT:       Key.ENTER,
        Event.CANCEL:       Key.ESCAPE,
        Event.ACTIONS:      Key.H,
        Event.SECTION_PREV: Key.UP,
        Event.SECTION_NEXT: Key.DOWN,
        Event.VOLUME_DOWN:  Key.UP,
        Event.VOLUME_UP:    Key.DOWN,
        Event.LEFT:         Key.LEFT,
        Event.RIGHT:        Key.RIGHT,
        Event.UP:           Key.UP,
        Event.DOWN:         Key.DOWN,
    },
    MEDIA: {
        Event.SELECT:       Key.ENTER,
        Event.CANCEL:       Key.ESCAPE,
        Event.ACTIONS:      Key.H,
        Event.SECTION_PREV: Key.PAGE_UP,
        Event.SECTION_NEXT: Key.PAGE_DOWN,
        Event.VOLUME_DOWN:  Key.MINUS,
        Event.VOLUME_UP:    Key.EQUAL,
        Event.LEFT:         Key.LEFT,
        Event.RIGHT:        Key.RIGHT,
    },
}

_WEST_KEY = {BROWSE: Key.S, MEDIA: Key.R}

_STEERING = {BROWSE: DPAD_AND_LEFT_STICK, MEDIA: DPAD_ONLY}


class PadListener:
    def __init__(self, navigation: NavigationFeed, window: QWidget,
                 on_pad_used: Callable[[], None] = lambda: None) -> None:
        self._navigation = navigation
        self._window = window
        self._on_pad_used = on_pad_used
        self._mode = BROWSE
        navigation.on_event(self._on_event)
        navigation.on_frame(self._on_frame)

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        self._navigation.steer_with(_STEERING[mode])

    @property
    def stick(self) -> tuple[float, float]:
        return (self._beyond_dead_zone(PadAnalog.RIGHT_X), self._beyond_dead_zone(PadAnalog.RIGHT_Y))

    @property
    def left_y(self) -> float:
        return self._beyond_dead_zone(PadAnalog.LEFT_Y)

    def _beyond_dead_zone(self, control: PadAnalog) -> float:
        value = self._navigation.analog(control)
        return value if abs(value) >= _DEAD_ZONE else 0.0

    def _on_event(self, event: Event) -> None:
        key = _KEYS[self._mode].get(event)
        if key is not None:
            self._press(key)

    def _on_frame(self, frame: PadFrame) -> None:
        if PadButton.WEST in frame.pressed:
            self._press(_WEST_KEY[self._mode])

    def _press(self, key: Key) -> None:
        self._on_pad_used()
        press(key, self._window)


def drive_with_the_pad(app_id: str, window: QWidget,
                       on_family: Callable[[PadFamily], None],
                       on_pad_used: Callable[[], None],
                       on_kasual_desktop_in_front: Callable[[bool], None]) -> PadListener:
    source = pad_source_for(app_id, window)
    listener = PadListener(NavigationFeed(source, parent=window), window, on_pad_used)
    source.on_family(on_family)
    source.on_kasual_desktop_in_front(on_kasual_desktop_in_front)
    source.start()
    return listener
