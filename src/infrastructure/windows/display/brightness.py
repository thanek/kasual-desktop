"""Windows display-brightness control (the BrightnessControl port).

Probed once at construction:
  1. A laptop's own panel via WMI (``screen_brightness_control``, sbc) and the
     monitors via DDC/CI (``monitor_brightness``), whichever answer. sbc is kept
     away from monitors: with a display that is switched off but remembered by
     Windows it fails, or blocks for seconds on every read.
  2. Gamma-ramp fallback via Win32 ``SetDeviceGammaRamp`` — a visual dimming
     LUT adjustment that works on every display. Not true backlight control
     (highlights are clamped at lower levels), but the only viable option when
     no monitor answers. The LUT resets to identity
     (100 %) on reboot, sleep, or display reconfiguration.
"""

import ctypes
import logging
import warnings
from ctypes import wintypes

from domain.system.brightness import Brightness, BrightnessControl
from infrastructure.windows.display.monitor_brightness import probe_monitors

logger = logging.getLogger(__name__)

_LAPTOP_PANEL = "wmi"

# screen_brightness_control logs DDC/CI probe failures at WARNING on every call —
# redundant with our own "falling back to gamma ramp" message — so quiet it to
# errors only. And the `wmi` package it pulls in has invalid `\_` escapes in its
# docstrings that raise SyntaxWarning on Python 3.12+; silence that library noise.
logging.getLogger("screen_brightness_control").setLevel(logging.ERROR)
# Match by message, not module: this fires at compile time when `wmi` is (re)imported
# (kasual.ps1 clears the venv __pycache__ each launch, so it recompiles every run),
# and a module= filter doesn't catch compile-time SyntaxWarnings reliably.
warnings.filterwarnings("ignore", category=SyntaxWarning, message=r"invalid escape sequence")


class _LaptopPanelBrightnessControl(BrightnessControl):
    """Backlight of the built-in panel via screen_brightness_control."""

    def __init__(self, current: int) -> None:
        self._current = current

    def get(self) -> Brightness:
        try:
            import screen_brightness_control as sbc
            values = sbc.get_brightness(method=_LAPTOP_PANEL)
            if values:
                self._current = int(values[0])
        except Exception as exc:
            logger.warning("Brightness get failed (sbc): %s", exc)
        return Brightness(self._current)

    def set(self, brightness: Brightness) -> None:
        try:
            import screen_brightness_control as sbc
            sbc.set_brightness(brightness.value, method=_LAPTOP_PANEL)
            self._current = brightness.value
        except Exception as exc:
            logger.warning("Brightness set failed (sbc): %s", exc)

    def is_controllable(self) -> bool:
        # Selected only when sbc actually read the panel at probe time.
        return True


# ── Gamma-ramp fallback ──────────────────────────────────────────────────────


class _GammaRamp(ctypes.Structure):
    """Win32 RAMP struct — three 256-entry WORD LUTs (R, G, B)."""
    _fields_ = [
        ("red", ctypes.c_ushort * 256),
        ("green", ctypes.c_ushort * 256),
        ("blue", ctypes.c_ushort * 256),
    ]


# Win32 bindings used by the gamma-ramp fallback. Set up once at import.
user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

gdi32.SetDeviceGammaRamp.argtypes = [wintypes.HDC, ctypes.POINTER(_GammaRamp)]
gdi32.SetDeviceGammaRamp.restype = wintypes.BOOL
# CreateDCW(device_name, None, None, None) → HDC for a specific monitor.
gdi32.CreateDCW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p]
gdi32.CreateDCW.restype = wintypes.HDC
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.DeleteDC.restype = wintypes.BOOL


class _MONITORINFOEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
        ("szDevice", ctypes.c_wchar * 32),
    ]


def _collect_monitor_dcs() -> list:
    """Return a DC per physical monitor via ``EnumDisplayMonitors``+``CreateDCW``.

    ``GetDC(0)`` only reaches the primary adapter's LUT, so on multi-monitor
    setups split across GPUs it leaves the secondary display untouched. This
    walker gives each monitor its own DC so the ramp reaches every display.
    """
    dcs: list = []

    EnumProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), ctypes.c_void_p
    )

    def _cb(_hmon, _hdc, _rect, _lparam):
        info = _MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(_MONITORINFOEXW)
        if user32.GetMonitorInfoW(_hmon, ctypes.byref(info)):
            dc = gdi32.CreateDCW(info.szDevice, None, None, None)
            if dc:
                dcs.append(dc)
        return True

    try:
        user32.EnumDisplayMonitors(0, None, EnumProc(_cb), 0)
    except Exception as exc:
        logger.warning("EnumDisplayMonitors failed: %s", exc)
    return dcs


def _build_ramp(percent: int) -> _GammaRamp:
    """Power-curve gamma ramp for *percent* (0..100).

    A linear scale (``i * 257 * factor``) is rejected by several display
    drivers below ~50 % (anti-blackout protection clamps the steepest LUTs).
    A power curve — ``val = (i/255)^gamma * 65535`` with ``gamma = 100/percent``
    — reaches far darker levels before the driver rejects it, because it keeps
    the upper end of the LUT intact and only flattens the dark section.
    """
    ramp = _GammaRamp()
    p = max(1, min(100, percent))
    gamma = 100.0 / p   # 100 % → 1.0 (identity), 50 % → 2.0, 25 % → 4.0
    for i in range(256):
        val = int(round((i / 255.0) ** gamma * 65535))
        ramp.red[i] = val
        ramp.green[i] = val
        ramp.blue[i] = val
    return ramp


class _GammaRampBrightnessControl(BrightnessControl):
    """Visual dimming via the Win32 gamma ramp (display LUT).

    Works on every display — including desktop monitors / TVs where DDC/CI is
    broken or unsupported (e.g. an HDMI TV with no CEC). At lower levels the
    LUT is scaled linearly so the monitor emits less light (highlights clamp).
    The ramp resets to the identity LUT (100 %) on reboot, sleep, or display
    reconfiguration, so the dimming never persists past the Windows session.

    Multi-monitor: enumerates every display via ``EnumDisplayMonitors`` and
    applies the ramp to each monitor's own DC (``CreateDCW`` on the device
    name), so dimming reaches all displays even when they sit on different
    graphics adapters (``GetDC(0)`` only reaches the primary adapter's LUT).

    Caveat: Windows clamps how far a gamma ramp may deviate from identity unless
    ``HKLM\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\ICM\\GdiICMGammaRange``
    is set (a system-wide, reboot-required tweak we deliberately don't write). On
    a clamped system the achievable dimming range is narrower than the slider
    implies — the power curve below still helps, but very low levels may be
    capped by the OS before the driver's own anti-blackout floor even applies.
    """

    def __init__(self) -> None:
        # The gamma LUT starts at identity (100 %) — not Brightness.DEFAULT,
        # which would show 70 % on the slider while the screen is at full.
        self._current: int = 100

    def get(self) -> Brightness:
        return Brightness(self._current)

    def set(self, brightness: Brightness) -> None:
        try:
            dcs = _collect_monitor_dcs()
            if not dcs:
                logger.warning("No monitor DCs available for gamma ramp")
                return
            try:
                ramp = _build_ramp(brightness.value)
                ok = True
                for dc in dcs:
                    if not gdi32.SetDeviceGammaRamp(dc, ctypes.byref(ramp)):
                        ok = False
                if ok:
                    self._current = brightness.value
                else:
                    # The display driver rejected the ramp — common below its
                    # anti-blackout floor (e.g. Dell monitors reject < ~25 %).
                    # The screen stays at the last accepted level; report it
                    # informatively rather than warning on every slider tick.
                    logger.info(
                        "Gamma ramp rejected at %d %% (driver anti-blackout floor); "
                        "screen held at last accepted level", brightness.value
                    )
            finally:
                # DCs from CreateDCW must be freed with DeleteDC (not ReleaseDC).
                for dc in dcs:
                    gdi32.DeleteDC(dc)
        except Exception as exc:
            logger.warning("Gamma-ramp brightness set failed: %s", exc)

    def is_controllable(self) -> bool:
        # The gamma-ramp LUT dims every display (it's a visual dim, not a true
        # backlight), so the slider is never dead on Windows — offer it.
        return True


def _probe_laptop_panel() -> BrightnessControl | None:
    """Return a control of the built-in panel, or None on a machine without one."""
    try:
        import screen_brightness_control as sbc
        values = sbc.get_brightness(method=_LAPTOP_PANEL)
        if values:
            return _LaptopPanelBrightnessControl(int(values[0]))
    except Exception as exc:
        logger.info("No laptop panel to dim: %s", exc)
    return None


class WindowsBrightnessControl(BrightnessControl):
    """Brightness control for Windows — drives every real backlight found at
    construction, or dims with the gamma ramp when none answers."""

    def __init__(self) -> None:
        backlights = [control for control in (_probe_laptop_panel(), probe_monitors())
                      if control is not None]
        self._backends: list[BrightnessControl] = backlights or [_GammaRampBrightnessControl()]
        logger.info("Brightness is driven by %s",
                    ", ".join(type(backend).__name__ for backend in self._backends))

    def get(self) -> Brightness:
        return self._backends[0].get()

    def set(self, brightness: Brightness) -> None:
        for backend in self._backends:
            backend.set(brightness)

    def is_controllable(self) -> bool:
        return self._backends[0].is_controllable()
