"""One batch of gamepad changes, normalized, as Kasual Desktop hands it to an app."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum

from kasual_kit.pad_controls import PadAxis, PadButton, PadTrigger
from kasual_kit.pad_interpreter import PadInterpreter


class PadAnalog(Enum):
    LEFT_X        = "left_x"
    LEFT_Y        = "left_y"
    RIGHT_X       = "right_x"
    RIGHT_Y       = "right_y"
    DPAD_X        = "dpad_x"
    DPAD_Y        = "dpad_y"
    LEFT_TRIGGER  = "left_trigger"
    RIGHT_TRIGGER = "right_trigger"

    @property
    def is_trigger(self) -> bool:
        return self in (PadAnalog.LEFT_TRIGGER, PadAnalog.RIGHT_TRIGGER)


_NAVIGATION_AXES: dict[PadAnalog, PadAxis] = {
    PadAnalog.LEFT_X: PadAxis.HORIZONTAL,
    PadAnalog.DPAD_X: PadAxis.HORIZONTAL,
    PadAnalog.LEFT_Y: PadAxis.VERTICAL,
    PadAnalog.DPAD_Y: PadAxis.VERTICAL,
    PadAnalog.RIGHT_Y: PadAxis.SCROLL,
}

_TRIGGERS: dict[PadAnalog, PadTrigger] = {
    PadAnalog.LEFT_TRIGGER:  PadTrigger.LEFT,
    PadAnalog.RIGHT_TRIGGER: PadTrigger.RIGHT,
}


@dataclass
class PadFrame:
    pressed: list[PadButton] = field(default_factory=list)
    released: list[PadButton] = field(default_factory=list)
    analogs: dict[PadAnalog, float] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return bool(self.pressed or self.released or self.analogs)

    @property
    def has_buttons(self) -> bool:
        return bool(self.pressed or self.released)

    def absorb(self, later: PadFrame) -> None:
        self.pressed.extend(later.pressed)
        self.released.extend(later.released)
        self.analogs.update(later.analogs)

    def to_json(self) -> str:
        return json.dumps({
            "pressed": [button.name for button in self.pressed],
            "released": [button.name for button in self.released],
            "analogs": {analog.value: value for analog, value in self.analogs.items()},
        })

    @classmethod
    def from_json(cls, text: str) -> PadFrame:
        data = json.loads(text)
        return cls(
            pressed=[PadButton[name] for name in data.get("pressed", []) if name in PadButton.__members__],
            released=[PadButton[name] for name in data.get("released", []) if name in PadButton.__members__],
            analogs={PadAnalog(key): float(value) for key, value in data.get("analogs", {}).items()
                     if key in _ANALOG_NAMES},
        )


_ANALOG_NAMES = frozenset(analog.value for analog in PadAnalog)


def feed(interpreter: PadInterpreter, frame: PadFrame) -> None:
    for button in frame.pressed:
        interpreter.press(button)
    for button in frame.released:
        interpreter.release(button)
    for analog, value in frame.analogs.items():
        if analog in _NAVIGATION_AXES:
            interpreter.tilt(_NAVIGATION_AXES[analog], value)
        elif analog in _TRIGGERS:
            interpreter.pull(_TRIGGERS[analog], value)
    interpreter.end_of_frame()
