"""The gamepad launched apps see in place of the physical one Kasual Desktop holds."""

from __future__ import annotations

import logging

from evdev import InputDevice, InputEvent, UInput, ecodes

from infrastructure.linux.input.held_pad import mark_of_held_pad, wait_for_return_of
from infrastructure.linux.input.pad_layout import PadLayout
from infrastructure.linux.input.rumble_relay import RumbleRelay, can_rumble

logger = logging.getLogger(__name__)

VIRTUAL_DEVICE_NAME = "kasual-vpad"


class VirtualPad:
    def __init__(self, uinput: UInput, layout: PadLayout, rumble: RumbleRelay, stands_in_for: str) -> None:
        self._uinput = uinput
        self._stands_in_for = stands_in_for
        self._rumble = rumble
        self._layout = layout
        self._held_keys: set[int] = set()
        self._moved_axes: set[int] = set()

    @classmethod
    def mirroring(cls, device: InputDevice, layout: PadLayout) -> VirtualPad:
        uinput = _reemitter_of(device)
        return cls(uinput, layout, RumbleRelay(uinput, device), device.path)

    def fileno(self) -> int:
        return self._uinput.fileno()

    @property
    def path(self) -> str:
        udev_has_settled = self._uinput.device is not None
        return self._uinput.device.path if udev_has_settled else "?"

    def forward(self, event: InputEvent) -> None:
        self._remember_what_to_let_go_of(event)
        self._uinput.write(event.type, event.code, event.value)

    def end_frame(self) -> None:
        self._uinput.syn()

    def click(self, key: int) -> None:
        for value in (1, 0):
            self._uinput.write(ecodes.EV_KEY, key, value)
            self._uinput.syn()

    def let_go(self) -> None:
        if not (self._held_keys or self._moved_axes):
            return
        for key in self._held_keys:
            self._uinput.write(ecodes.EV_KEY, key, 0)
        for axis in self._moved_axes:
            self._uinput.write(ecodes.EV_ABS, axis, self._layout.analogs[axis].resting_value)
        self._uinput.syn()
        self._held_keys.clear()
        self._moved_axes.clear()

    def relay_rumble(self) -> None:
        self._rumble.relay_pending()

    def answer_unannounced_rumble(self) -> None:
        self._rumble.answer_unannounced()

    def close(self) -> None:
        try:
            self._uinput.close()
        except Exception as exc:
            logger.debug("Closing virtual pad failed: %s", exc)
        wait_for_return_of(self._stands_in_for)

    def _remember_what_to_let_go_of(self, event: InputEvent) -> None:
        if event.type == ecodes.EV_KEY:
            if event.value:
                self._held_keys.add(event.code)
            else:
                self._held_keys.discard(event.code)
        elif event.type == ecodes.EV_ABS and event.code in self._layout.analogs:
            self._moved_axes.add(event.code)


def _reemitter_of(device: InputDevice) -> UInput:
    unmirrored_types = (ecodes.EV_SYN,) if can_rumble(device) else (ecodes.EV_SYN, ecodes.EV_FF)
    return UInput.from_device(device, filtered_types=unmirrored_types, name=VIRTUAL_DEVICE_NAME,
                              phys=mark_of_held_pad(device.path))
