"""How each real pad's capabilities turn into a PadLayout."""

import sys
from unittest.mock import MagicMock

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="evdev pad layouts are Linux-only")

from evdev import ecodes as e

from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog
from infrastructure.linux.input.pad_layout import (
    AnalogAxis, AxisSpan, pad_layout, read_pad_layout,
)
from real_pads import (
    DUALSHOCK_4, GENERIC_USB_PAD, KEYBOARD_WITH_GAMEPAD_KEYS, PRO_CONTROLLER,
    XBOX_OVER_BLUETOOTH, XPAD_8BITDO_ULTIMATE,
)

SONY_VENDOR_ID = 0x054C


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

    @pytest.mark.parametrize("capabilities, driver", [
        (XPAD_8BITDO_ULTIMATE, "xpad"),
        (XBOX_OVER_BLUETOOTH, "microsoft"),
        (XBOX_OVER_BLUETOOTH, "xpadneo"),
        (XPAD_8BITDO_ULTIMATE, ""),
    ])
    def test_x_and_y_named_by_label_are_put_back_in_place(self, capabilities, driver):
        layout = pad_layout(capabilities, driver)
        assert layout.buttons[e.BTN_Y] is PadButton.NORTH
        assert layout.buttons[e.BTN_X] is PadButton.WEST

    def test_sony_pad_without_a_driver_is_positional(self):
        layout = pad_layout(DUALSHOCK_4, "", SONY_VENDOR_ID)
        assert layout.buttons[e.BTN_NORTH] is PadButton.NORTH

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


def _controls(layout):
    return {code: axis.control for code, axis in layout.analogs.items()}


class TestTriggers:
    def test_analog_triggers_when_the_pad_has_a_separate_right_stick(self):
        layout = pad_layout(DUALSHOCK_4, "playstation")
        assert layout.analogs[e.ABS_Z] == AnalogAxis(PadAnalog.LEFT_TRIGGER, AxisSpan(0, 255))
        assert layout.analogs[e.ABS_RZ] == AnalogAxis(PadAnalog.RIGHT_TRIGGER, AxisSpan(0, 255))

    def test_analog_triggers_leave_the_digital_ones_unmapped(self):
        layout = pad_layout(DUALSHOCK_4, "playstation")
        assert e.BTN_TL2 not in layout.buttons
        assert e.BTN_TR2 not in layout.buttons

    def test_pedal_axes_are_the_triggers_of_an_xbox_pad_over_bluetooth(self):
        controls = _controls(pad_layout(XBOX_OVER_BLUETOOTH, "microsoft"))
        assert controls[e.ABS_BRAKE] is PadAnalog.LEFT_TRIGGER
        assert controls[e.ABS_GAS] is PadAnalog.RIGHT_TRIGGER
        assert controls[e.ABS_Z] is PadAnalog.RIGHT_X
        assert controls[e.ABS_RZ] is PadAnalog.RIGHT_Y

    def test_pedal_axes_win_over_z_axes_when_the_right_stick_is_separate(self):
        trigger = dict(XBOX_OVER_BLUETOOTH[e.EV_ABS])[e.ABS_GAS]
        pedals = [(e.ABS_GAS, trigger), (e.ABS_BRAKE, trigger)]
        capabilities = {**DUALSHOCK_4, e.EV_ABS: DUALSHOCK_4[e.EV_ABS] + pedals}
        controls = _controls(pad_layout(capabilities, "hid-generic"))
        assert controls[e.ABS_GAS] is PadAnalog.RIGHT_TRIGGER
        assert e.ABS_Z not in controls

    def test_digital_triggers_when_there_are_no_analog_ones(self):
        layout = pad_layout(PRO_CONTROLLER, "nintendo")
        assert PadAnalog.LEFT_TRIGGER not in _controls(layout).values()
        assert layout.buttons[e.BTN_TL2] is PadButton.TL2
        assert layout.buttons[e.BTN_TR2] is PadButton.TR2

    def test_z_axes_of_a_generic_pad_are_its_right_stick(self):
        layout = pad_layout(GENERIC_USB_PAD, "pantherlord")
        assert _controls(layout)[e.ABS_Z] is PadAnalog.RIGHT_X
        assert _controls(layout)[e.ABS_RZ] is PadAnalog.RIGHT_Y
        assert layout.buttons[e.BTN_TOP2] is PadButton.TL2
        assert layout.buttons[e.BTN_PINKIE] is PadButton.TR2


class TestAnalogs:
    def test_spans_come_from_the_device(self):
        layout = pad_layout(DUALSHOCK_4, "playstation")
        assert layout.analogs[e.ABS_X] == AnalogAxis(PadAnalog.LEFT_X, AxisSpan(0, 255))
        assert layout.analogs[e.ABS_HAT0Y] == AnalogAxis(PadAnalog.DPAD_Y, AxisSpan(-1, 1))

    def test_right_stick_has_its_own_controls(self):
        controls = _controls(pad_layout(XPAD_8BITDO_ULTIMATE, "xpad"))
        assert controls[e.ABS_RX] is PadAnalog.RIGHT_X
        assert controls[e.ABS_RY] is PadAnalog.RIGHT_Y

    def test_stick_normalizes_to_minus_one_one(self):
        axis = pad_layout(DUALSHOCK_4, "playstation").analogs[e.ABS_X]
        assert axis.normalized(0) == pytest.approx(-1.0)
        assert axis.normalized(255) == pytest.approx(1.0)

    def test_trigger_normalizes_to_zero_one(self):
        axis = pad_layout(DUALSHOCK_4, "playstation").analogs[e.ABS_Z]
        assert axis.normalized(0) == 0.0
        assert axis.normalized(255) == 1.0


class TestRestingValues:
    @pytest.mark.parametrize("capabilities, axis, resting", [
        (DUALSHOCK_4, e.ABS_X, 128),
        (DUALSHOCK_4, e.ABS_Z, 0),
        (DUALSHOCK_4, e.ABS_HAT0X, 0),
        (XPAD_8BITDO_ULTIMATE, e.ABS_X, 0),
        (XBOX_OVER_BLUETOOTH, e.ABS_RZ, 32768),
    ])
    def test_sticks_rest_in_the_middle_and_triggers_at_the_bottom(self, capabilities, axis, resting):
        assert pad_layout(capabilities, "").analogs[axis].resting_value == resting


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


class TestFamily:
    @pytest.mark.parametrize("capabilities, driver, family", [
        (DUALSHOCK_4, "playstation", PadFamily.PLAYSTATION),
        (PRO_CONTROLLER, "nintendo", PadFamily.NINTENDO),
        (XPAD_8BITDO_ULTIMATE, "xpad", PadFamily.XBOX),
        (GENERIC_USB_PAD, "pantherlord", PadFamily.PLAYSTATION),
        (DUALSHOCK_4, "", PadFamily.XBOX),
    ])
    def test_family_follows_the_driver(self, capabilities, driver, family):
        assert pad_layout(capabilities, driver).family is family
