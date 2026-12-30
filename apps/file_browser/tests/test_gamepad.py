"""File Browser's pad keys: what each control presses, in browse and in media mode."""

from unittest.mock import patch

import pytest

from gamepad import BROWSE, MEDIA, PadListener
from kasual_kit.key_presses import Key
from kasual_kit.navigation_feed import NavigationFeed
from kasual_kit.pad_controls import PadButton
from kasual_kit.pad_frame import PadAnalog, PadFrame


class FakeSource:
    def __init__(self):
        self._handlers = []

    def on_frame(self, handler):
        self._handlers.append(handler)

    def send(self, frame):
        for handler in self._handlers:
            handler(frame)


@pytest.fixture
def source():
    return FakeSource()


@pytest.fixture
def navigation(qapp, source):
    feed = NavigationFeed(source)
    yield feed
    feed.reset()


@pytest.fixture
def listener(navigation):
    return PadListener(navigation, window=None)


@pytest.fixture
def pressed():
    keys = []
    with patch("gamepad.press", side_effect=lambda key, window: keys.append(key)):
        yield keys


@pytest.mark.parametrize("frame, key", [
    (PadFrame(pressed=[PadButton.SOUTH]), Key.ENTER),
    (PadFrame(pressed=[PadButton.EAST]), Key.ESCAPE),
    (PadFrame(pressed=[PadButton.NORTH]), Key.H),
    (PadFrame(pressed=[PadButton.WEST]), Key.S),
    (PadFrame(pressed=[PadButton.TL]), Key.UP),
    (PadFrame(analogs={PadAnalog.RIGHT_TRIGGER: 1.0}), Key.DOWN),
    (PadFrame(analogs={PadAnalog.DPAD_X: -1.0}), Key.LEFT),
    (PadFrame(analogs={PadAnalog.LEFT_Y: 1.0}), Key.DOWN),
])
def test_browse(listener, source, pressed, frame, key):
    source.send(frame)
    assert pressed == [key]


@pytest.mark.parametrize("frame, key", [
    (PadFrame(pressed=[PadButton.WEST]), Key.R),
    (PadFrame(pressed=[PadButton.TR]), Key.PAGE_DOWN),
    (PadFrame(analogs={PadAnalog.LEFT_TRIGGER: 1.0}), Key.MINUS),
    (PadFrame(analogs={PadAnalog.DPAD_X: 1.0}), Key.RIGHT),
])
def test_media(listener, source, pressed, frame, key):
    listener.set_mode(MEDIA)
    source.send(frame)
    assert pressed == [key]


@pytest.mark.parametrize("frame", [
    PadFrame(pressed=[PadButton.WEST]), PadFrame(analogs={PadAnalog.DPAD_X: 1.0}),
])
def test_the_pad_in_use_is_told_about(navigation, source, pressed, frame):
    uses = []
    PadListener(navigation, window=None, on_pad_used=lambda: uses.append(True))
    source.send(frame)
    assert uses == [True]


def test_media_left_stick_zooms_instead_of_moving(listener, source, pressed):
    listener.set_mode(MEDIA)
    source.send(PadFrame(analogs={PadAnalog.LEFT_Y: -0.8}))
    assert pressed == []
    assert listener.left_y == -0.8


def test_right_stick_pans_beyond_the_dead_zone(listener, source):
    source.send(PadFrame(analogs={PadAnalog.RIGHT_X: 0.5, PadAnalog.RIGHT_Y: 0.05}))
    assert listener.stick == (0.5, 0.0)


def test_back_to_browse_steers_with_the_stick_again(listener, source, pressed):
    listener.set_mode(MEDIA)
    listener.set_mode(BROWSE)
    source.send(PadFrame(analogs={PadAnalog.LEFT_X: 1.0}))
    assert pressed == [Key.RIGHT]
