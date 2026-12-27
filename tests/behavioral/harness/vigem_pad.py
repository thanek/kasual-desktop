"""Virtual Xbox 360 pad for Windows, plugged in through the ViGEmBus driver.

Nothing on Windows grabs a pad, so every application running sees these presses,
Steam included.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vgamepad import XUSB_BUTTON

_PLUG_IN_SETTLE_S = 0.5
_BETWEEN_PRESSES_S = 0.15


class VigemPad:
    device_path = 'ViGEmBus, Xbox 360 pad'

    def __init__(self) -> None:
        import vgamepad

        self._buttons = vgamepad.XUSB_BUTTON
        self._pad = vgamepad.VX360Gamepad()
        self.presses: list[dict] = []
        self._pad.update()
        time.sleep(_PLUG_IN_SETTLE_S)

    def close(self) -> None:
        self._pad = None

    def hold(self, button: XUSB_BUTTON, seconds: float) -> None:
        self.presses.append({'at': time.time(), 'press': f'{button.name} for {seconds}s'})
        self._pad.press_button(button)
        self._pad.update()
        time.sleep(seconds)
        self._pad.release_button(button)
        self._pad.update()

    def press(self, button: XUSB_BUTTON, hold_s: float = 0.08) -> None:
        self.hold(button, hold_s)
        time.sleep(_BETWEEN_PRESSES_S)

    def confirm(self) -> None:
        self.press(self._buttons.XUSB_GAMEPAD_A)

    def back(self, hold_s: float = 0.08) -> None:
        self.press(self._buttons.XUSB_GAMEPAD_B, hold_s)

    def tile_menu(self) -> None:
        self.press(self._buttons.XUSB_GAMEPAD_Y)

    def home(self) -> None:
        self.press(self._buttons.XUSB_GAMEPAD_GUIDE)

    def hold_home(self, seconds: float = 1.5) -> None:
        self.press(self._buttons.XUSB_GAMEPAD_GUIDE, seconds)

    def left(self) -> None:
        self.press(self._buttons.XUSB_GAMEPAD_DPAD_LEFT)

    def right(self) -> None:
        self.press(self._buttons.XUSB_GAMEPAD_DPAD_RIGHT)

    def up(self) -> None:
        self.press(self._buttons.XUSB_GAMEPAD_DPAD_UP)

    def down(self) -> None:
        self.press(self._buttons.XUSB_GAMEPAD_DPAD_DOWN)
