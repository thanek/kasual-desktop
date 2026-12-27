"""The fake game's Linux half: the pad Kasual Desktop re-emits, and a launch the tile's process tree does not hold."""

from __future__ import annotations

import os
import signal
import sys
import time
from collections.abc import Callable

from evdev import InputDevice, ecodes, list_devices
from PyQt6.QtCore import QSocketNotifier, QTimer

from fake_game import APP_SCRIPT, LAUNCH_ROLE

KD_REEMITTED_PAD = 'kasual-vpad'
_PAD_SEARCH_INTERVAL_MS = 500
_LAUNCH_WATCH_INTERVAL_S = 0.5
_LAUNCH_EXIT_WAIT_S = 5.0
_PRESSED = 1


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def _start_detached_launch(mode: str) -> int:
    read_end, write_end = os.pipe()
    if os.fork() == 0:
        os.close(read_end)
        os.setsid()
        launch_pid = os.fork()
        if launch_pid:
            os.write(write_end, str(launch_pid).encode())
            os._exit(0)
        os.close(write_end)
        os.execv(sys.executable, [sys.executable, str(APP_SCRIPT), LAUNCH_ROLE, mode])
    os.close(write_end)
    launch_pid = int(os.read(read_end, 32))
    os.close(read_end)
    os.wait()
    return launch_pid


def _end_launch(launch_pid: int) -> None:
    if _alive(launch_pid):
        os.kill(launch_pid, signal.SIGTERM)
    deadline = time.monotonic() + _LAUNCH_EXIT_WAIT_S
    while _alive(launch_pid) and time.monotonic() < deadline:
        time.sleep(0.1)
    sys.exit(0)


def run_as_tile(mode: str) -> int:
    launch_pid = _start_detached_launch(mode)
    signal.signal(signal.SIGTERM, lambda *_: _end_launch(launch_pid))
    while _alive(launch_pid):
        time.sleep(_LAUNCH_WATCH_INTERVAL_S)
    return 0


def _find_reemitted_pad() -> InputDevice | None:
    for path in list_devices():
        try:
            device = InputDevice(path)
        except OSError:
            continue
        if device.name == KD_REEMITTED_PAD:
            return device
        device.close()
    return None


class PadReader:
    def __init__(self, on_confirm: Callable[[], None], on_back: Callable[[], None]) -> None:
        self._on_confirm = on_confirm
        self._on_back = on_back
        self._device: InputDevice | None = None
        self._notifier: QSocketNotifier | None = None
        self._search = QTimer()
        self._search.setInterval(_PAD_SEARCH_INTERVAL_MS)
        self._search.timeout.connect(self._attach)
        self._search.start()
        self._attach()

    def _attach(self) -> None:
        if self._device is not None:
            return
        self._device = _find_reemitted_pad()
        if self._device is None:
            return
        self._notifier = QSocketNotifier(self._device.fd, QSocketNotifier.Type.Read)
        self._notifier.activated.connect(self._read)

    def _read(self) -> None:
        try:
            events = list(self._device.read())
        except BlockingIOError:
            return
        except OSError:
            self._detach()
            return
        for event in events:
            if event.type != ecodes.EV_KEY or event.value != _PRESSED:
                continue
            if event.code == ecodes.BTN_SOUTH:
                self._on_confirm()
            elif event.code == ecodes.BTN_EAST:
                self._on_back()

    def _detach(self) -> None:
        self._notifier.setEnabled(False)
        self._notifier = None
        self._device.close()
        self._device = None
