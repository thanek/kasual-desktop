"""How one physical pad's evdev codes and axis ranges map onto Kasual Desktop's controls."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from evdev import AbsInfo, InputDevice, ecodes

from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog

_POSITIONAL_BUTTONS: Mapping[int, PadButton] = {
    ecodes.BTN_SOUTH:  PadButton.SOUTH,
    ecodes.BTN_EAST:   PadButton.EAST,
    ecodes.BTN_WEST:   PadButton.WEST,
    ecodes.BTN_NORTH:  PadButton.NORTH,
    ecodes.BTN_TL:     PadButton.TL,
    ecodes.BTN_TR:     PadButton.TR,
    ecodes.BTN_START:  PadButton.START,
    ecodes.BTN_SELECT: PadButton.SELECT,
}

_DIGITAL_TRIGGERS: Mapping[int, PadButton] = {
    ecodes.BTN_TL2: PadButton.TL2,
    ecodes.BTN_TR2: PadButton.TR2,
}

# xpad reports BTN_X/BTN_Y by the printed label, and those alias BTN_NORTH/BTN_WEST.
_DRIVERS_NAMING_X_AND_Y_BY_LABEL = frozenset({"xpad"})

_X_AND_Y_BACK_IN_PLACE: Mapping[int, PadButton] = {
    ecodes.BTN_NORTH: PadButton.WEST,
    ecodes.BTN_WEST:  PadButton.NORTH,
}

_PS_STYLE_GENERIC_BUTTONS: Mapping[int, PadButton] = {
    ecodes.BTN_JOYSTICK: PadButton.NORTH,
    ecodes.BTN_THUMB:    PadButton.EAST,
    ecodes.BTN_THUMB2:   PadButton.SOUTH,
    ecodes.BTN_TOP:      PadButton.WEST,
    ecodes.BTN_BASE:     PadButton.TL,
    ecodes.BTN_BASE2:    PadButton.TR,
    ecodes.BTN_TOP2:     PadButton.TL2,
    ecodes.BTN_PINKIE:   PadButton.TR2,
    ecodes.BTN_BASE3:    PadButton.SELECT,
    ecodes.BTN_BASE4:    PadButton.START,
}

_FAMILY_OF_DRIVER: Mapping[str, PadFamily] = {
    "playstation": PadFamily.PLAYSTATION,
    "sony":        PadFamily.PLAYSTATION,
    "nintendo":    PadFamily.NINTENDO,
}

_GENERIC_FACE_BUTTONS = frozenset({
    ecodes.BTN_JOYSTICK, ecodes.BTN_THUMB, ecodes.BTN_THUMB2, ecodes.BTN_TOP,
})

_FIXED_ANALOGS: Mapping[int, PadAnalog] = {
    ecodes.ABS_X:     PadAnalog.LEFT_X,
    ecodes.ABS_Y:     PadAnalog.LEFT_Y,
    ecodes.ABS_RX:    PadAnalog.RIGHT_X,
    ecodes.ABS_RY:    PadAnalog.RIGHT_Y,
    ecodes.ABS_HAT0X: PadAnalog.DPAD_X,
    ecodes.ABS_HAT0Y: PadAnalog.DPAD_Y,
}

_Z_AXES_AS_TRIGGERS: Mapping[int, PadAnalog] = {
    ecodes.ABS_Z:  PadAnalog.LEFT_TRIGGER,
    ecodes.ABS_RZ: PadAnalog.RIGHT_TRIGGER,
}

_Z_AXES_AS_RIGHT_STICK: Mapping[int, PadAnalog] = {
    ecodes.ABS_Z:  PadAnalog.RIGHT_X,
    ecodes.ABS_RZ: PadAnalog.RIGHT_Y,
}

_RIGHT_STICK_AXES = (ecodes.ABS_RX, ecodes.ABS_RY)


@dataclass(frozen=True)
class AxisSpan:
    low: int
    high: int

    def deflection(self, value: int) -> float:
        half = (self.high - self.low) / 2
        return (value - self.low - half) / half

    def pull(self, value: int) -> float:
        return (value - self.low) / (self.high - self.low)


@dataclass(frozen=True)
class AnalogAxis:
    control: PadAnalog
    span: AxisSpan

    def normalized(self, value: int) -> float:
        if self.control.is_trigger:
            return self.span.pull(value)
        return self.span.deflection(value)


@dataclass(frozen=True)
class PadLayout:
    buttons: Mapping[int, PadButton]
    analogs: Mapping[int, AnalogAxis]
    driver: str = ""
    generic: bool = False
    family: PadFamily = PadFamily.XBOX


NO_PAD = PadLayout(buttons={}, analogs={})


def read_pad_layout(device: InputDevice) -> PadLayout | None:
    try:
        return pad_layout(device.capabilities(), _driver_of(device))
    except OSError:
        return None


def pad_layout(capabilities: Mapping[int, list], driver: str) -> PadLayout | None:
    keys = set(capabilities.get(ecodes.EV_KEY, []))
    if ecodes.KEY_A in keys:
        return None
    spans = _spans(capabilities.get(ecodes.EV_ABS, []))
    analogs = _analogs(spans)

    if keys & _POSITIONAL_BUTTONS.keys():
        buttons = dict(_POSITIONAL_BUTTONS)
        if driver in _DRIVERS_NAMING_X_AND_Y_BY_LABEL:
            buttons.update(_X_AND_Y_BACK_IN_PLACE)
        has_analog_triggers = any(axis.control.is_trigger for axis in analogs.values())
        if not has_analog_triggers:
            buttons.update(_DIGITAL_TRIGGERS)
        return PadLayout(buttons=buttons, analogs=analogs, driver=driver,
                         family=_FAMILY_OF_DRIVER.get(driver, PadFamily.XBOX))

    if _GENERIC_FACE_BUTTONS <= keys:
        return PadLayout(buttons=_PS_STYLE_GENERIC_BUTTONS, analogs=analogs,
                         driver=driver, generic=True, family=PadFamily.PLAYSTATION)
    return None


def _spans(abs_capabilities: list[tuple[int, AbsInfo]]) -> dict[int, AxisSpan]:
    return {code: AxisSpan(info.min, info.max)
            for code, info in abs_capabilities if info.max > info.min}


def _analogs(spans: Mapping[int, AxisSpan]) -> dict[int, AnalogAxis]:
    has_a_right_stick_of_its_own = all(code in spans for code in _RIGHT_STICK_AXES)
    z_axes = _Z_AXES_AS_TRIGGERS if has_a_right_stick_of_its_own else _Z_AXES_AS_RIGHT_STICK
    roles = {**_FIXED_ANALOGS, **z_axes}
    return {code: AnalogAxis(control, spans[code])
            for code, control in roles.items() if code in spans}


def _driver_of(device: InputDevice) -> str:
    link = Path("/sys/class/input") / Path(device.path).name / "device" / "device" / "driver"
    try:
        return os.path.basename(os.readlink(link))
    except OSError:
        return ""
