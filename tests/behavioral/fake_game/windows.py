"""The fake game's Windows half: the pad read through XInput, and a launch the tile's process tree does not hold."""

from __future__ import annotations

import ctypes
import subprocess
import sys
from collections.abc import Callable
from ctypes import wintypes

from PyQt6.QtCore import QTimer

from fake_game import APP_SCRIPT, LAUNCH_ROLE

_START_DETACHED = (
    'import subprocess, sys; '
    'print(subprocess.Popen(sys.argv[1:], creationflags=subprocess.DETACHED_PROCESS, '
    'stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid)'
)
_SYNCHRONIZE = 0x00100000
_INFINITE = 0xFFFFFFFF
_PAD_READ_EVERY_MS = 10
_PADS_AT_MOST = 4
_A = 0x1000
_B = 0x2000


def run_as_tile(mode: str) -> int:
    started = subprocess.run(
        [sys.executable, '-c', _START_DETACHED, sys.executable, str(APP_SCRIPT), LAUNCH_ROLE, mode],
        check=True, capture_output=True, text=True)
    _wait_for_exit(int(started.stdout))
    return 0


def _wait_for_exit(pid: int) -> None:
    kernel32 = ctypes.WinDLL('kernel32')
    kernel32.OpenProcess.restype = wintypes.HANDLE
    process = wintypes.HANDLE(kernel32.OpenProcess(_SYNCHRONIZE, False, pid))
    if process:
        kernel32.WaitForSingleObject(process, wintypes.DWORD(_INFINITE))
        kernel32.CloseHandle(process)


class _PadState(ctypes.Structure):
    _fields_ = [
        ('packet', wintypes.DWORD),
        ('buttons', wintypes.WORD),
        ('triggers', ctypes.c_ubyte * 2),
        ('sticks', ctypes.c_short * 4),
    ]


class PadReader:
    def __init__(self, on_confirm: Callable[[], None], on_back: Callable[[], None]) -> None:
        self._handlers = {_A: on_confirm, _B: on_back}
        self._xinput = ctypes.WinDLL('xinput1_4')
        self._held = self._buttons()
        self._timer = QTimer()
        self._timer.setInterval(_PAD_READ_EVERY_MS)
        self._timer.timeout.connect(self._read)
        self._timer.start()

    def _read(self) -> None:
        held = self._buttons()
        pressed = held & ~self._held
        self._held = held
        for button, handler in self._handlers.items():
            if pressed & button:
                handler()

    def _buttons(self) -> int:
        held = 0
        for index in range(_PADS_AT_MOST):
            state = _PadState()
            if self._xinput.XInputGetState(index, ctypes.byref(state)) == 0:
                held |= state.buttons
        return held
