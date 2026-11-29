"""How one physical pad's evdev codes and axis ranges map onto Kasual Desktop's controls."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from evdev import AbsInfo, InputDevice, ecodes

from domain.input.pad_controls import PadAxis, PadButton, PadTrigger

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

_GENERIC_FACE_BUTTONS = frozenset({
    ecodes.BTN_JOYSTICK, ecodes.BTN_THUMB, ecodes.BTN_THUMB2, ecodes.BTN_TOP,
})

_DIRECTION_AXES: Mapping[int, PadAxis] = {
    ecodes.ABS_X:     PadAxis.HORIZONTAL,
    ecodes.ABS_HAT0X: PadAxis.HORIZONTAL,
    ecodes.ABS_Y:     PadAxis.VERTICAL,
    ecodes.ABS_HAT0Y: PadAxis.VERTICAL,
}

_TRIGGER_AXES: Mapping[int, PadTrigger] = {
    ecodes.ABS_Z:  PadTrigger.LEFT,
    ecodes.ABS_RZ: PadTrigger.RIGHT,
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
class DirectionAxis:
    axis: PadAxis
    span: AxisSpan


@dataclass(frozen=True)
class TriggerAxis:
    trigger: PadTrigger
    span: AxisSpan


@dataclass(frozen=True)
class PadLayout:
    buttons: Mapping[int, PadButton]
    directions: Mapping[int, DirectionAxis]
    triggers: Mapping[int, TriggerAxis]
    driver: str = ""
    generic: bool = False


NO_PAD = PadLayout(buttons={}, directions={}, triggers={})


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
    triggers = _analog_triggers(spans)
    directions = {code: DirectionAxis(axis, spans[code])
                  for code, axis in _DIRECTION_AXES.items() if code in spans}

    if keys & _POSITIONAL_BUTTONS.keys():
        buttons = dict(_POSITIONAL_BUTTONS)
        if driver in _DRIVERS_NAMING_X_AND_Y_BY_LABEL:
            buttons.update(_X_AND_Y_BACK_IN_PLACE)
        if not triggers:
            buttons.update(_DIGITAL_TRIGGERS)
        return PadLayout(buttons=buttons, directions=directions, triggers=triggers,
                         driver=driver)

    if _GENERIC_FACE_BUTTONS <= keys:
        return PadLayout(buttons=_PS_STYLE_GENERIC_BUTTONS, directions=directions,
                         triggers=triggers, driver=driver, generic=True)
    return None


def _spans(abs_capabilities: list[tuple[int, AbsInfo]]) -> dict[int, AxisSpan]:
    return {code: AxisSpan(info.min, info.max)
            for code, info in abs_capabilities if info.max > info.min}


def _analog_triggers(spans: Mapping[int, AxisSpan]) -> dict[int, TriggerAxis]:
    has_a_right_stick_of_its_own = all(code in spans for code in _RIGHT_STICK_AXES)
    has_both_triggers = all(code in spans for code in _TRIGGER_AXES)
    if has_a_right_stick_of_its_own and has_both_triggers:
        return {code: TriggerAxis(trigger, spans[code])
                for code, trigger in _TRIGGER_AXES.items()}
    return {}


def _driver_of(device: InputDevice) -> str:
    link = Path("/sys/class/input") / Path(device.path).name / "device" / "device" / "driver"
    try:
        return os.path.basename(os.readlink(link))
    except OSError:
        return ""
