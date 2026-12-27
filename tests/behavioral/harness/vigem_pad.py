"""Virtual pads for Windows, plugged in through the ViGEmBus driver: an Xbox 360 pad and a DualShock 4.

Nothing on Windows grabs a pad, so every application running sees these presses,
Steam included.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from typing import Protocol

_PLUG_IN_SETTLE_S = 0.5
_BETWEEN_PRESSES_S = 0.15
_RIGHT_STICK_HOLD_S = 0.2


class Control(Enum):
    SOUTH = auto()
    EAST = auto()
    NORTH = auto()
    WEST = auto()
    LEFT_BUMPER = auto()
    GUIDE = auto()
    LEFT = auto()
    RIGHT = auto()
    UP = auto()
    DOWN = auto()


class PluggedPad(Protocol):
    def set(self, control: Control, held: bool) -> None: ...
    def tilt_left_stick(self, x: float) -> None: ...
    def tilt_right_stick(self, x: float, up: float) -> None: ...
    def pull_right_trigger(self, value: float) -> None: ...


class _Xbox360:
    def __init__(self) -> None:
        import vgamepad
        buttons = vgamepad.XUSB_BUTTON
        self._buttons = {
            Control.SOUTH: buttons.XUSB_GAMEPAD_A,
            Control.EAST: buttons.XUSB_GAMEPAD_B,
            Control.NORTH: buttons.XUSB_GAMEPAD_Y,
            Control.WEST: buttons.XUSB_GAMEPAD_X,
            Control.LEFT_BUMPER: buttons.XUSB_GAMEPAD_LEFT_SHOULDER,
            Control.GUIDE: buttons.XUSB_GAMEPAD_GUIDE,
            Control.LEFT: buttons.XUSB_GAMEPAD_DPAD_LEFT,
            Control.RIGHT: buttons.XUSB_GAMEPAD_DPAD_RIGHT,
            Control.UP: buttons.XUSB_GAMEPAD_DPAD_UP,
            Control.DOWN: buttons.XUSB_GAMEPAD_DPAD_DOWN,
        }
        self._gamepad = vgamepad.VX360Gamepad()
        self._gamepad.update()

    def set(self, control: Control, held: bool) -> None:
        change = self._gamepad.press_button if held else self._gamepad.release_button
        change(self._buttons[control])
        self._gamepad.update()

    def tilt_left_stick(self, x: float) -> None:
        self._gamepad.left_joystick_float(x, 0.0)
        self._gamepad.update()

    def tilt_right_stick(self, x: float, up: float) -> None:
        self._gamepad.right_joystick_float(x, up)
        self._gamepad.update()

    def pull_right_trigger(self, value: float) -> None:
        self._gamepad.right_trigger_float(value)
        self._gamepad.update()


class _DualShock4:
    def __init__(self) -> None:
        import vgamepad
        buttons, directions = vgamepad.DS4_BUTTONS, vgamepad.DS4_DPAD_DIRECTIONS
        self._buttons = {
            Control.SOUTH: buttons.DS4_BUTTON_CROSS,
            Control.EAST: buttons.DS4_BUTTON_CIRCLE,
            Control.NORTH: buttons.DS4_BUTTON_TRIANGLE,
            Control.WEST: buttons.DS4_BUTTON_SQUARE,
            Control.LEFT_BUMPER: buttons.DS4_BUTTON_SHOULDER_LEFT,
        }
        self._directions = {
            Control.LEFT: directions.DS4_BUTTON_DPAD_WEST,
            Control.RIGHT: directions.DS4_BUTTON_DPAD_EAST,
            Control.UP: directions.DS4_BUTTON_DPAD_NORTH,
            Control.DOWN: directions.DS4_BUTTON_DPAD_SOUTH,
        }
        self._no_direction = directions.DS4_BUTTON_DPAD_NONE
        self._ps_button = vgamepad.DS4_SPECIAL_BUTTONS.DS4_SPECIAL_BUTTON_PS
        self._gamepad = vgamepad.VDS4Gamepad()
        self._gamepad.update()

    def set(self, control: Control, held: bool) -> None:
        if control in self._directions:
            self._gamepad.directional_pad(self._directions[control] if held else self._no_direction)
        elif control is Control.GUIDE:
            change = (self._gamepad.press_special_button if held
                      else self._gamepad.release_special_button)
            change(self._ps_button)
        else:
            change = self._gamepad.press_button if held else self._gamepad.release_button
            change(self._buttons[control])
        self._gamepad.update()

    def tilt_left_stick(self, x: float) -> None:
        self._gamepad.left_joystick_float(x, 0.0)
        self._gamepad.update()

    def tilt_right_stick(self, x: float, up: float) -> None:
        self._gamepad.right_joystick_float(x, -up)
        self._gamepad.update()

    def pull_right_trigger(self, value: float) -> None:
        self._gamepad.right_trigger_float(value)
        self._gamepad.update()


@dataclass(frozen=True)
class VigemProfile:
    name: str
    plug_in: Callable[[], PluggedPad]
    stick: str = 'left stick'


XBOX_360 = VigemProfile('Xbox 360 pad', _Xbox360)
DUALSHOCK_4 = VigemProfile('DualShock 4', _DualShock4)


class VigemPad:
    def __init__(self, profile: VigemProfile = XBOX_360) -> None:
        self.profile = profile
        self.device_path = f'ViGEmBus, {profile.name}'
        self.presses: list[dict] = []
        self._pad: PluggedPad | None = profile.plug_in()
        time.sleep(_PLUG_IN_SETTLE_S)

    def close(self) -> None:
        self._pad = None

    def hold(self, control: Control, seconds: float) -> None:
        self.presses.append({'at': time.time(), 'press': f'{control.name} for {seconds}s'})
        self._pad.set(control, True)
        time.sleep(seconds)
        self._pad.set(control, False)

    def press(self, control: Control, hold_s: float = 0.08) -> None:
        self.hold(control, hold_s)
        time.sleep(_BETWEEN_PRESSES_S)

    def confirm(self) -> None:
        self.press(Control.SOUTH)

    def back(self, hold_s: float = 0.08) -> None:
        self.press(Control.EAST, hold_s)

    def tile_menu(self) -> None:
        self.press(Control.NORTH)

    def north(self) -> None:
        self.press(Control.NORTH)

    def west(self) -> None:
        self.press(Control.WEST)

    def left_bumper(self) -> None:
        self.press(Control.LEFT_BUMPER)

    def home(self) -> None:
        self.press(Control.GUIDE)

    def hold_home(self, seconds: float = 1.5) -> None:
        self.press(Control.GUIDE, seconds)

    def left(self) -> None:
        self.press(Control.LEFT)

    def right(self) -> None:
        self.press(Control.RIGHT)

    def up(self) -> None:
        self.press(Control.UP)

    def down(self) -> None:
        self.press(Control.DOWN)

    def stick_left(self) -> None:
        self._nudge_stick(-1.0)

    def stick_right(self) -> None:
        self._nudge_stick(1.0)

    def right_stick_left(self) -> None:
        self._nudge_right_stick(-1.0, 0.0)

    def right_stick_right(self) -> None:
        self._nudge_right_stick(1.0, 0.0)

    def right_stick_up(self) -> None:
        self._nudge_right_stick(0.0, 1.0)

    def right_stick_down(self) -> None:
        self._nudge_right_stick(0.0, -1.0)

    def right_trigger(self) -> None:
        self._nudge('right trigger', lambda: self._pad.pull_right_trigger(1.0),
                    lambda: self._pad.pull_right_trigger(0.0))

    def _nudge_stick(self, x: float) -> None:
        self._nudge(f'left stick x {x}', lambda: self._pad.tilt_left_stick(x),
                    lambda: self._pad.tilt_left_stick(0.0))

    def _nudge_right_stick(self, x: float, up: float) -> None:
        self._nudge(f'right stick x {x} up {up}', lambda: self._pad.tilt_right_stick(x, up),
                    lambda: self._pad.tilt_right_stick(0.0, 0.0), _RIGHT_STICK_HOLD_S)

    def _nudge(self, what: str, move: Callable[[], None], let_go: Callable[[], None],
               hold_s: float = 0.08) -> None:
        self.presses.append({'at': time.time(), 'press': f'{what} for {hold_s}s'})
        move()
        time.sleep(hold_s)
        let_go()
        time.sleep(_BETWEEN_PRESSES_S)
