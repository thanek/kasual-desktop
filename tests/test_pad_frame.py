"""PadFrame: what one batch of pad changes carries, over the bus and into the interpreter."""

import pytest

from kasual_kit.navigation import Event
from kasual_kit.pad_controls import PadButton
from kasual_kit.pad_frame import PadAnalog, PadFrame, feed
from kasual_kit.pad_interpreter import PadInterpreter


class TestJson:
    def test_round_trip(self):
        frame = PadFrame(pressed=[PadButton.SOUTH], released=[PadButton.WEST],
                         analogs={PadAnalog.RIGHT_X: -0.5, PadAnalog.LEFT_TRIGGER: 1.0})
        assert PadFrame.from_json(frame.to_json()) == frame

    def test_controls_from_a_newer_kasual_desktop_are_skipped(self):
        text = '{"pressed": ["SOUTH", "PADDLE_1"], "analogs": {"left_x": 0.5, "gyro_x": 1}}'
        frame = PadFrame.from_json(text)
        assert frame.pressed == [PadButton.SOUTH]
        assert frame.analogs == {PadAnalog.LEFT_X: 0.5}


class TestAbsorb:
    def test_buttons_add_up_and_analogs_keep_the_latest(self):
        frame = PadFrame(pressed=[PadButton.SOUTH], analogs={PadAnalog.LEFT_X: 0.2})
        frame.absorb(PadFrame(released=[PadButton.SOUTH], analogs={PadAnalog.LEFT_X: 0.9}))
        assert frame.pressed == [PadButton.SOUTH]
        assert frame.released == [PadButton.SOUTH]
        assert frame.analogs == {PadAnalog.LEFT_X: 0.9}

    def test_empty_frame_is_falsy(self):
        assert not PadFrame()


class TestFeed:
    @pytest.fixture
    def events(self):
        return []

    @pytest.fixture
    def interpreter(self, events):
        return PadInterpreter(on_event=events.append, on_home_chord=lambda: None)

    @pytest.mark.parametrize("analog, value, event", [
        (PadAnalog.DPAD_X, 1.0, Event.RIGHT),
        (PadAnalog.LEFT_X, -1.0, Event.LEFT),
        (PadAnalog.DPAD_Y, -1.0, Event.UP),
        (PadAnalog.LEFT_Y, 1.0, Event.DOWN),
        (PadAnalog.LEFT_TRIGGER, 1.0, Event.VOLUME_DOWN),
        (PadAnalog.RIGHT_TRIGGER, 1.0, Event.VOLUME_UP),
    ])
    def test_analogs_steer(self, interpreter, events, analog, value, event):
        feed(interpreter, PadFrame(analogs={analog: value}))
        assert events == [event]

    def test_right_stick_scrolls_instead_of_steering(self, interpreter, events):
        feed(interpreter, PadFrame(analogs={PadAnalog.RIGHT_X: 1.0, PadAnalog.RIGHT_Y: 1.0}))
        assert events == [Event.SCROLL_DOWN]

    def test_buttons_press(self, interpreter, events):
        feed(interpreter, PadFrame(pressed=[PadButton.SOUTH]))
        assert events == [Event.SELECT]
