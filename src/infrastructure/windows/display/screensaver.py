"""Keeps Windows from blanking the screen or falling asleep during a gamepad session."""

import ctypes
import logging
from collections.abc import Callable
from ctypes import wintypes

logger = logging.getLogger(__name__)

_ES_SYSTEM_REQUIRED = 0x00000001
_ES_DISPLAY_REQUIRED = 0x00000002
_ES_CONTINUOUS = 0x80000000
_SCREEN_IN_USE = _ES_SYSTEM_REQUIRED | _ES_DISPLAY_REQUIRED


def _set_execution_state(state: int) -> None:
    call = ctypes.windll.kernel32.SetThreadExecutionState
    call.argtypes = [wintypes.DWORD]
    call.restype = wintypes.DWORD
    if not call(state):
        logger.warning("Windows refused execution state %#x", state)


def restart_the_idle_countdown() -> None:
    _set_execution_state(_SCREEN_IN_USE)


class WindowsScreenSaverInhibitor:
    """The hold belongs to the calling thread, so take and release it on the same one."""

    def __init__(self, set_state: Callable[[int], None] = _set_execution_state) -> None:
        self._set_state = set_state
        self._held = False

    def inhibit(self) -> None:
        if self._held:
            return
        self._set_state(_ES_CONTINUOUS | _SCREEN_IN_USE)
        self._held = True

    def release(self) -> None:
        if not self._held:
            return
        self._set_state(_ES_CONTINUOUS)
        self._held = False
