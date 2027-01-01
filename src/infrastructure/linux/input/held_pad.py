"""The physical pad udev keeps out of other apps' reach while a virtual one stands in for it."""

from __future__ import annotations

import time
from pathlib import Path

_MARK = "kasual-desktop/"
_SYSFS_INPUT = Path("/sys/class/input")
_RETURN_TIMEOUT_S = 2.0
_RETURN_POLL_S = 0.02


def mark_of_held_pad(device_path: str) -> str:
    return _MARK + Path(device_path).name


def name_of_pad_held_by(virtual_pad_phys: str) -> str:
    event = virtual_pad_phys.removeprefix(_MARK)
    try:
        return (_SYSFS_INPUT / event / "device" / "name").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def wait_for_return_of(device_path: str) -> None:
    node = Path(device_path)
    still_connected = _SYSFS_INPUT / node.name
    deadline = time.monotonic() + _RETURN_TIMEOUT_S
    while still_connected.exists() and not node.exists() and time.monotonic() < deadline:
        time.sleep(_RETURN_POLL_S)
