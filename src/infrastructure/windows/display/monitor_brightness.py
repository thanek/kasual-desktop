"""Brightness the monitors themselves keep, over DDC/CI (dxva2)."""

import ctypes
import logging
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from ctypes import wintypes
from dataclasses import dataclass

from domain.system.brightness import Brightness
from infrastructure.common.display.brightness import DebouncedBrightnessControl

logger = logging.getLogger(__name__)

_BRIGHTNESS_FEATURE = 0x10
_TRIES = 4
_BETWEEN_TRIES_S = 0.05

_user32 = ctypes.WinDLL("user32")
_dxva2 = ctypes.WinDLL("dxva2")


class _PhysicalMonitor(ctypes.Structure):
    _fields_ = [("handle", wintypes.HANDLE), ("description", wintypes.WCHAR * 128)]


_MonitorEnumProc = ctypes.WINFUNCTYPE(
    wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
_user32.EnumDisplayMonitors.argtypes = [
    wintypes.HDC, ctypes.POINTER(wintypes.RECT), _MonitorEnumProc, wintypes.LPARAM]
_dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [
    wintypes.HMONITOR, ctypes.POINTER(wintypes.DWORD)]
_dxva2.GetPhysicalMonitorsFromHMONITOR.argtypes = [
    wintypes.HMONITOR, wintypes.DWORD, ctypes.POINTER(_PhysicalMonitor)]
_dxva2.GetVCPFeatureAndVCPFeatureReply.argtypes = [
    wintypes.HANDLE, wintypes.BYTE, ctypes.c_void_p,
    ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)]
_dxva2.SetVCPFeature.argtypes = [wintypes.HANDLE, wintypes.BYTE, wintypes.DWORD]
_dxva2.DestroyPhysicalMonitor.argtypes = [wintypes.HANDLE]


@dataclass(frozen=True)
class Backlight:
    current: int
    maximum: int

    @property
    def percent(self) -> int:
        return round(self.current * 100 / self.maximum)

    def raw(self, percent: int) -> int:
        return round(percent * self.maximum / 100)


def _screens() -> list[int]:
    found: list[int] = []

    def take(screen, _dc, _rect, _param) -> bool:
        found.append(screen)
        return True

    _user32.EnumDisplayMonitors(None, None, _MonitorEnumProc(take), 0)
    return found


def _monitors() -> Iterator[int]:
    for screen in _screens():
        count = wintypes.DWORD()
        if not _dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(screen, ctypes.byref(count)):
            continue
        monitors = (_PhysicalMonitor * count.value)()
        if not _dxva2.GetPhysicalMonitorsFromHMONITOR(screen, count.value, monitors):
            continue
        for monitor in monitors:
            try:
                yield monitor.handle
            finally:
                _dxva2.DestroyPhysicalMonitor(monitor.handle)


def _answers(ask: Callable[[], int]) -> bool:
    for attempt in range(_TRIES):
        if attempt:
            time.sleep(_BETWEEN_TRIES_S)
        if ask():
            return True
    return False


def _read(monitor: int) -> Backlight | None:
    current, maximum = wintypes.DWORD(), wintypes.DWORD()
    if not _answers(lambda: _dxva2.GetVCPFeatureAndVCPFeatureReply(
            monitor, _BRIGHTNESS_FEATURE, None, ctypes.byref(current), ctypes.byref(maximum))):
        return None
    return Backlight(current.value, maximum.value) if maximum.value else None


def _write(monitor: int, value: int) -> bool:
    return _answers(lambda: _dxva2.SetVCPFeature(monitor, _BRIGHTNESS_FEATURE, value))


def read_backlights() -> list[Backlight]:
    return [backlight for monitor in _monitors() if (backlight := _read(monitor)) is not None]


def set_backlights(percent: int) -> None:
    for monitor in _monitors():
        backlight = _read(monitor)
        if backlight is not None and not _write(monitor, backlight.raw(percent)):
            logger.warning("A monitor refused brightness %d %%", percent)


class MonitorBrightnessControl(DebouncedBrightnessControl):
    """A monitor takes about 60 ms per question, so writes stay off the GUI thread."""

    def __init__(self, current: int) -> None:
        super().__init__()
        self._chosen = Brightness(current)
        self._writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="monitor-brightness")
        self._writing: Future[None] | None = None

    def get(self) -> Brightness:
        if not self._is_changing():
            backlights = read_backlights()
            if backlights:
                self._chosen = Brightness(backlights[0].percent)
        return self._chosen

    def set(self, brightness: Brightness) -> None:
        self._chosen = brightness
        super().set(brightness)

    def is_controllable(self) -> bool:
        return True

    def _is_changing(self) -> bool:
        return self._pending is not None or (
            self._writing is not None and not self._writing.done())

    def _apply(self, brightness: Brightness) -> None:
        self._writing = self._writer.submit(self._write_unless_outdated, brightness)

    def _write_unless_outdated(self, brightness: Brightness) -> None:
        if brightness != self._chosen:
            return
        try:
            set_backlights(brightness.value)
        except Exception as exc:
            logger.warning("Setting the monitors' brightness failed: %s", exc)


def probe_monitors() -> MonitorBrightnessControl | None:
    backlights = read_backlights()
    return MonitorBrightnessControl(backlights[0].percent) if backlights else None
