"""Plays the vibrations an app asks of the virtual pad on the physical one."""

from __future__ import annotations

import logging
from errno import EIO

from evdev import InputDevice, InputEvent, UInput, UInputError, ecodes
from evdev.eventio import EvdevError

logger = logging.getLogger(__name__)

_NEW_EFFECT = -1
_DEVICE_WIDE_SETTINGS = frozenset({ecodes.FF_GAIN, ecodes.FF_AUTOCENTER})
_PAD_REFUSALS = (OSError, EvdevError)


def can_rumble(device: InputDevice) -> bool:
    return ecodes.EV_FF in device.capabilities() and device.ff_effects_count > 0


class RumbleRelay:
    def __init__(self, uinput: UInput, physical_pad: InputDevice) -> None:
        self._uinput = uinput
        self._physical_pad = physical_pad
        self._physical_ids: dict[int, int] = {}

    def relay_pending(self) -> None:
        try:
            for event in self._uinput.read():
                self._relay(event)
        except (*_PAD_REFUSALS, UInputError) as exc:
            logger.debug("Relaying a vibration failed: %s", exc)

    def _relay(self, event: InputEvent) -> None:
        if event.type == ecodes.EV_FF:
            self._play(event)
        elif event.type == ecodes.EV_UINPUT and event.code == ecodes.UI_FF_UPLOAD:
            self._upload(event.value)
        elif event.type == ecodes.EV_UINPUT and event.code == ecodes.UI_FF_ERASE:
            self._erase(event.value)

    def _play(self, event: InputEvent) -> None:
        if event.code in _DEVICE_WIDE_SETTINGS:
            self._physical_pad.write(ecodes.EV_FF, event.code, event.value)
        elif event.code in self._physical_ids:
            self._physical_pad.write(ecodes.EV_FF, self._physical_ids[event.code], event.value)

    def _upload(self, request_id: int) -> None:
        upload = self._uinput.begin_upload(request_id)
        virtual_id = upload.effect.id
        upload.effect.id = self._physical_ids.get(virtual_id, _NEW_EFFECT)
        try:
            self._physical_ids[virtual_id] = self._physical_pad.upload_effect(upload.effect)
            upload.retval = 0
        except _PAD_REFUSALS as exc:
            upload.retval = _refusal_code(exc)
        finally:
            upload.effect.id = virtual_id
            self._uinput.end_upload(upload)

    def _erase(self, request_id: int) -> None:
        erase = self._uinput.begin_erase(request_id)
        try:
            physical_id = self._physical_ids.pop(erase.effect_id, None)
            if physical_id is not None:
                self._physical_pad.erase_effect(physical_id)
            erase.retval = 0
        except _PAD_REFUSALS as exc:
            erase.retval = _refusal_code(exc)
        finally:
            self._uinput.end_erase(erase)


def _refusal_code(refusal: Exception) -> int:
    return -(getattr(refusal, "errno", None) or EIO)
