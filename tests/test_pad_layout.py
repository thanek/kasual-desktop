"""How each real pad's capabilities turn into a PadLayout."""

import sys
from unittest.mock import MagicMock

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="evdev pad layouts are Linux-only")

from evdev import ecodes as e

from domain.input.pad_controls import PadAxis, PadButton, PadTrigger
from infrastructure.linux.input.pad_layout import (
    AxisSpan, DirectionAxis, TriggerAxis, pad_layout, read_pad_layout,
)
from real_pads import (
    DUALSHOCK_4, GENERIC_USB_PAD, KEYBOARD_WITH_GAMEPAD_KEYS, PRO_CONTROLLER,
    XPAD_8BITDO_ULTIMATE,
)


class TestAxisSpan:
    def test_signed_stick_deflects_from_its_center(self):
        span = AxisSpan(-32768, 32767)
        assert span.deflection(-32768) == pytest.approx(-1.0)
        assert span.deflection(32767) == pytest.approx(1.0)
        assert span.deflection(0) == pytest.approx(0.0, abs=1e-4)

    def test_byte_stick_rests_at_its_middle(self):
        span = AxisSpan(0, 255)
        assert span.deflection(0) == pytest.approx(-1.0)
        assert span.deflection(255) == pytest.approx(1.0)
        assert span.deflection(128) == pytest.approx(0.0, abs=0.01)

    def test_hat_deflects_fully(self):
        span = AxisSpan(-1, 1)
        assert span.deflection(-1) == -1.0
        assert span.deflection(1) == 1.0
        assert span.deflection(0) == 0.0

    def test_trigger_pull_runs_from_zero_to_one(self):
        span = AxisSpan(0, 255)
        assert span.pull(0) == 0.0
        assert span.pull(255) == 1.0


class TestButtons:
    def test_positional_driver_keeps_north_on_top(self):
        layout = pad_layout(DUALSHOCK_4, "playstation")
        assert layout.buttons[e.BTN_NORTH] is PadButton.NORTH
        assert layout.buttons[e.BTN_WEST] is PadButton.WEST

    def test_xpad_labels_are_put_back_in_place(self):
        layout = pad_layout(XPAD_8BITDO_ULTIMATE, "xpad")
        assert layout.buttons[e.BTN_Y] is PadButton.NORTH
        assert layout.buttons[e.BTN_X] is PadButton.WEST

    def test_nintendo_driver_is_positional(self):
        layout = pad_layout(PRO_CONTROLLER, "nintendo")
        assert layout.buttons[e.BTN_NORTH] is PadButton.NORTH

    def test_generic_pad_uses_the_playstation_style_numbering(self):
        layout = pad_layout(GENERIC_USB_PAD, "pantherlord")
        assert layout.generic
        assert layout.buttons[e.BTN_JOYSTICK] is PadButton.NORTH
        assert layout.buttons[e.BTN_THUMB] is PadButton.EAST
        assert layout.buttons[e.BTN_THUMB2] is PadButton.SOUTH
        assert layout.buttons[e.BTN_TOP] is PadButton.WEST
        assert layout.buttons[e.BTN_BASE] is PadButton.TL
        assert layout.buttons[e.BTN_BASE2] is PadButton.TR
        assert layout.buttons[e.BTN_BASE3] is PadButton.SELECT
        assert layout.buttons[e.BTN_BASE4] is PadButton.START

    def test_real_gamepad_is_not_generic(self):
        assert not pad_layout(DUALSHOCK_4, "playstation").generic


class TestTriggers:
    def test_analog_triggers_when_the_pad_has_a_separate_right_stick(self):
        layout = pad_layout(DUALSHOCK_4, "playstation")
        assert layout.triggers == {
            e.ABS_Z: TriggerAxis(PadTrigger.LEFT, AxisSpan(0, 255)),
            e.ABS_RZ: TriggerAxis(PadTrigger.RIGHT, AxisSpan(0, 255)),
        }

    def test_analog_triggers_leave_the_digital_ones_unmapped(self):
        layout = pad_layout(DUALSHOCK_4, "playstation")
        assert e.BTN_TL2 not in layout.buttons
        assert e.BTN_TR2 not in layout.buttons

    def test_digital_triggers_when_there_are_no_analog_ones(self):
        layout = pad_layout(PRO_CONTROLLER, "nintendo")
        assert layout.triggers == {}
        assert layout.buttons[e.BTN_TL2] is PadButton.TL2
        assert layout.buttons[e.BTN_TR2] is PadButton.TR2

    def test_z_axes_of_a_generic_pad_are_its_right_stick(self):
        layout = pad_layout(GENERIC_USB_PAD, "pantherlord")
        assert layout.triggers == {}
        assert layout.buttons[e.BTN_TOP2] is PadButton.TL2
        assert layout.buttons[e.BTN_PINKIE] is PadButton.TR2


class TestDirections:
    def test_spans_come_from_the_device(self):
        layout = pad_layout(DUALSHOCK_4, "playstation")
        assert layout.directions[e.ABS_X] == DirectionAxis(PadAxis.HORIZONTAL, AxisSpan(0, 255))
        assert layout.directions[e.ABS_HAT0Y] == DirectionAxis(PadAxis.VERTICAL, AxisSpan(-1, 1))

    def test_right_stick_is_not_a_direction(self):
        layout = pad_layout(XPAD_8BITDO_ULTIMATE, "xpad")
        assert e.ABS_RX not in layout.directions


class TestRecognition:
    def test_keyboard_is_not_a_pad(self):
        assert pad_layout(KEYBOARD_WITH_GAMEPAD_KEYS, "") is None

    def test_device_without_keys_is_not_a_pad(self):
        assert pad_layout({}, "") is None

    def test_unreadable_device_is_not_a_pad(self):
        device = MagicMock()
        device.capabilities.side_effect = OSError("permission denied")
        assert read_pad_layout(device) is None

    def test_driver_is_kept_for_the_log(self):
        assert pad_layout(DUALSHOCK_4, "playstation").driver == "playstation"
