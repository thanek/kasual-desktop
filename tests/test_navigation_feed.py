"""NavigationFeed: an app's navigation events and live analog state, from pad frames."""

import time

import pytest

from kasual_kit.navigation import Event
from kasual_kit.navigation_feed import DPAD_ONLY, NavigationFeed
from kasual_kit.pad_controls import PadButton
from kasual_kit.pad_frame import PadAnalog, PadFrame


class FakeSource:
    def __init__(self):
        self._handlers = []

    def on_frame(self, handler):
        self._handlers.append(handler)

    def start(self):
        pass

    def send(self, frame):
        for handler in self._handlers:
            handler(frame)


@pytest.fixture
def source():
    return FakeSource()


@pytest.fixture
def navigation(qapp, source):
    return NavigationFeed(source)


@pytest.fixture
def events(navigation):
    received = []
    navigation.on_event(received.append)
    return received


def test_button_becomes_an_event(source, events):
    source.send(PadFrame(pressed=[PadButton.SOUTH]))
    assert events == [Event.SELECT]


def test_left_stick_steers_by_default(source, events):
    source.send(PadFrame(analogs={PadAnalog.LEFT_X: 1.0}))
    assert events == [Event.RIGHT]


def test_dpad_only_ignores_the_left_stick(navigation, source, events):
    navigation.steer_with(DPAD_ONLY)
    source.send(PadFrame(analogs={PadAnalog.LEFT_Y: 1.0}))
    source.send(PadFrame(analogs={PadAnalog.DPAD_Y: 1.0}))
    assert events == [Event.DOWN]


def test_analog_state_is_kept_even_when_it_does_not_steer(navigation, source):
    navigation.steer_with(DPAD_ONLY)
    source.send(PadFrame(analogs={PadAnalog.LEFT_Y: -0.7}))
    assert navigation.analog(PadAnalog.LEFT_Y) == -0.7
    assert navigation.analog(PadAnalog.RIGHT_X) == 0.0


def test_frames_pass_through(navigation, source):
    frames = []
    navigation.on_frame(frames.append)
    frame = PadFrame(pressed=[PadButton.WEST])
    source.send(frame)
    assert frames == [frame]


def test_held_direction_repeats(qapp, source, events):
    source.send(PadFrame(analogs={PadAnalog.DPAD_X: 1.0}))
    deadline = time.monotonic() + 2.0
    while len(events) < 2 and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert events[:2] == [Event.RIGHT, Event.RIGHT]


def test_released_direction_stops_repeating(qapp, source, events):
    source.send(PadFrame(analogs={PadAnalog.DPAD_X: 1.0}))
    source.send(PadFrame(analogs={PadAnalog.DPAD_X: 0.0}))
    deadline = time.monotonic() + 0.6
    while time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert events == [Event.RIGHT]
