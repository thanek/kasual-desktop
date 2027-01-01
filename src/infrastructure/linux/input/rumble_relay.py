"""Plays the vibrations an app asks of the virtual pad on the physical one."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from errno import EIO, ENODEV

from evdev import InputDevice, InputEvent, UInput, UInputError, ecodes
from evdev.eventio import EvdevError
from evdev.ff import Effect

logger = logging.getLogger(__name__)

_NEW_EFFECT = -1
_DEVICE_WIDE_SETTINGS = frozenset({ecodes.FF_GAIN, ecodes.FF_AUTOCENTER})
_PAD_REFUSALS = (OSError, EvdevError)
_SOLE_REQUEST = 0  # the kernel lets one vibration request per pad wait at a time
_UNANNOUNCED_CHECK_SECONDS = 0.1


def can_rumble(device: InputDevice) -> bool:
    return ecodes.EV_FF in device.capabilities() and device.ff_effects_count > 0


class RumbleRelay:
    def __init__(
        self, uinput: UInput, physical_pad: InputDevice, clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._uinput = uinput
        self._physical_pad: InputDevice | None = physical_pad
        self._clock = clock
        self._next_unannounced_check = 0.0
        self._physical_ids: dict[int, int] = {}
        self._effects: dict[int, Effect] = {}
        self._settings: dict[int, int] = {}

    def unplug(self) -> None:
        self._physical_pad = None
        self._physical_ids.clear()

    def plug_into(self, physical_pad: InputDevice) -> None:
        self._physical_pad = physical_pad
        for effect in self._effects.values():
            self._restore(self._load, effect)
        for setting, value in self._settings.items():
            self._restore(physical_pad.write, ecodes.EV_FF, setting, value)

    @staticmethod
    def _restore(restore: Callable[..., None], *what: object) -> None:
        try:
            restore(*what)
        except _PAD_REFUSALS as exc:
            logger.warning("Restoring a vibration on the returned pad failed: %s", exc)

    def relay_pending(self) -> None:
        try:
            events = list(self._uinput.read())
        except _PAD_REFUSALS as exc:
            logger.warning("Reading vibration requests failed: %s", exc)
            return
        for event in events:
            try:
                self._relay(event)
            except UInputError as exc:
                logger.debug("Vibration request no longer waits: %s", exc)
            except _PAD_REFUSALS as exc:
                logger.warning("Relaying a vibration failed: %s", exc)

    def answer_unannounced(self) -> None:
        """Answer a request whose announcement never came.

        The app asking is frozen until it gets an answer or the kernel gives up after 30 s.
        """
        now = self._clock()
        if now < self._next_unannounced_check:
            return
        self._next_unannounced_check = now + _UNANNOUNCED_CHECK_SECONDS
        for request, answer in (("upload", self._upload), ("erase", self._erase)):
            try:
                answer(_SOLE_REQUEST)
            except UInputError:
                continue
            logger.warning("Answered an unannounced vibration %s", request)

    def _relay(self, event: InputEvent) -> None:
        if event.type == ecodes.EV_FF:
            self._play(event)
        elif event.type == ecodes.EV_UINPUT and event.code == ecodes.UI_FF_UPLOAD:
            self._upload(event.value)
        elif event.type == ecodes.EV_UINPUT and event.code == ecodes.UI_FF_ERASE:
            self._erase(event.value)

    def _play(self, event: InputEvent) -> None:
        if event.code in _DEVICE_WIDE_SETTINGS:
            self._settings[event.code] = event.value
            if self._physical_pad is not None:
                self._physical_pad.write(ecodes.EV_FF, event.code, event.value)
        elif event.code in self._physical_ids:
            self._physical_pad.write(ecodes.EV_FF, self._physical_ids[event.code], event.value)

    def _upload(self, request_id: int) -> None:
        upload = self._uinput.begin_upload(request_id)
        try:
            self._load(upload.effect)
            self._effects[upload.effect.id] = upload.effect
            upload.retval = 0
        except _PAD_REFUSALS as exc:
            upload.retval = _refusal_code(exc)
        finally:
            self._uinput.end_upload(upload)

    def _load(self, effect: Effect) -> None:
        if self._physical_pad is None:
            return
        virtual_id = effect.id
        effect.id = self._physical_ids.get(virtual_id, _NEW_EFFECT)
        try:
            self._physical_ids[virtual_id] = self._physical_pad.upload_effect(effect)
        except _PAD_REFUSALS as exc:
            if not _is_unplugged(exc):
                raise
        finally:
            effect.id = virtual_id

    def _erase(self, request_id: int) -> None:
        erase = self._uinput.begin_erase(request_id)
        try:
            self._effects.pop(erase.effect_id, None)
            physical_id = self._physical_ids.pop(erase.effect_id, None)
            if physical_id is not None:
                self._physical_pad.erase_effect(physical_id)
            erase.retval = 0
        except _PAD_REFUSALS as exc:
            erase.retval = 0 if _is_unplugged(exc) else _refusal_code(exc)
        finally:
            self._uinput.end_erase(erase)


def _is_unplugged(refusal: Exception) -> bool:
    return getattr(refusal, "errno", None) == ENODEV


def _refusal_code(refusal: Exception) -> int:
    return -(getattr(refusal, "errno", None) or EIO)
