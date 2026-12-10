"""The gamepad launched apps see in place of the physical one Kasual Desktop holds."""

from __future__ import annotations

import logging

from evdev import InputDevice, InputEvent, UInput, ecodes

from infrastructure.linux.input.pad_layout import PadLayout

logger = logging.getLogger(__name__)

VIRTUAL_DEVICE_NAME = "kasual-vpad"


class VirtualPad:
    def __init__(self, uinput: UInput, layout: PadLayout) -> None:
        self._uinput = uinput
        self._layout = layout
        self._held_keys: set[int] = set()
        self._moved_axes: set[int] = set()

    @classmethod
    def mirroring(cls, device: InputDevice, layout: PadLayout) -> VirtualPad:
        return cls(UInput.from_device(device, name=VIRTUAL_DEVICE_NAME), layout)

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

    def close(self) -> None:
        try:
            self._uinput.close()
        except Exception as exc:
            logger.debug("Closing virtual pad failed: %s", exc)

    def _remember_what_to_let_go_of(self, event: InputEvent) -> None:
        if event.type == ecodes.EV_KEY:
            if event.value:
                self._held_keys.add(event.code)
            else:
                self._held_keys.discard(event.code)
        elif event.type == ecodes.EV_ABS and event.code in self._layout.analogs:
            self._moved_axes.add(event.code)
