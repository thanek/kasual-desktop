"""The physical pad udev keeps out of other apps' reach while a virtual one stands in for it."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from evdev import UInput, ecodes

logger = logging.getLogger(__name__)

MARK_DEVICE_NAME = "kasual-held-pad"

_UNTAGGED_BY_UDEV_AS_ANY_INPUT = {ecodes.EV_MSC: [ecodes.MSC_SCAN]}
_MARK = "kasual-desktop/"
_SYSFS_INPUT = Path("/sys/class/input")
_RETURN_TIMEOUT_S = 2.0
_RETURN_POLL_S = 0.02


class _UnopenedUInput(UInput):
    def _find_device(self, *_args) -> None:
        return None


class HeldPadMark:
    """An input device whose mere existence tells udev which pad to hide."""

    def __init__(self, uinput: UInput | None, device_path: str) -> None:
        self._uinput = uinput
        self._device_path = device_path

    @classmethod
    def put_on(cls, device_path: str) -> HeldPadMark:
        try:
            uinput = _UnopenedUInput(_UNTAGGED_BY_UDEV_AS_ANY_INPUT, name=MARK_DEVICE_NAME,
                                     phys=mark_of_held_pad(device_path))
        except Exception as exc:
            logger.warning("Other apps will still see %s: %s", device_path, exc)
            uinput = None
        return cls(uinput, device_path)

    def take_off(self) -> None:
        if self._uinput is None:
            return
        try:
            self._uinput.close()
        except Exception as exc:
            logger.debug("Taking the mark off %s failed: %s", self._device_path, exc)
        self._uinput = None
        wait_for_return_of(self._device_path)


def mark_of_held_pad(device_path: str) -> str:
    return _MARK + Path(device_path).name


def names_of_held_pads() -> list[str]:
    marked = [_attribute(event, "phys").removeprefix(_MARK)
              for event in _SYSFS_INPUT.glob("event*")
              if _attribute(event, "name") == MARK_DEVICE_NAME]
    return [name for event in marked if (name := _attribute(_SYSFS_INPUT / event, "name"))]


def _attribute(event: Path, attribute: str) -> str:
    try:
        return (event / "device" / attribute).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def wait_for_return_of(device_path: str) -> None:
    node = Path(device_path)
    still_connected = _SYSFS_INPUT / node.name
    deadline = time.monotonic() + _RETURN_TIMEOUT_S
    while still_connected.exists() and not node.exists() and time.monotonic() < deadline:
        time.sleep(_RETURN_POLL_S)
