"""Windows window manager using Win32 EnumWindows API."""

import ctypes
import logging
import os
from ctypes import wintypes
from dataclasses import replace

from domain.catalog.app import epic_game_identity, heroic_game_identity, steam_game_identity
from domain.catalog.web_kiosk import WINDOW_CLASS_VARIABLE
from domain.catalog.window import Window
from domain.provisioning.catalog import script_wm_class
from infrastructure.common.qt.polling_window_manager import PollingWindowManager
from infrastructure.windows.epic import epic_app_name_of
from infrastructure.windows.proc import arguments, environment, parent_pid
from infrastructure.windows.steam import steam_app_id_of
from infrastructure.windows.wm import foreground

logger = logging.getLogger(__name__)


def _get_pid(hwnd: int) -> int:
    try:
        user32 = ctypes.windll.user32
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value
    except Exception:
        return 0


def _get_window_text(hwnd: int) -> str:
    try:
        user32 = ctypes.windll.user32
        length = user32.GetWindowTextLengthW(hwnd)
        if length > 0:
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            return buffer.value
    except Exception as exc:
        logger.debug("GetWindowText(%s) failed: %s", hwnd, exc)
    return ""


def _is_visible(hwnd: int) -> bool:
    try:
        user32 = ctypes.windll.user32
        return bool(user32.IsWindowVisible(hwnd))
    except Exception:
        return False


# Win32 extended-window-style flags and GetWindow relation constants used by
# _is_taskbar_eligible — the analogue of KWin's `!skipTaskbar && normalWindow`
# filter (see infrastructure/kde/wm/window_manager.py::_LIST_SCRIPT).
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW  = 0x00040000
WS_EX_NOACTIVATE = 0x08000000
GWL_EXSTYLE      = -20
GW_OWNER         = 4

_SW_SHOWNOACTIVATE  = 4
_SW_SHOWMINNOACTIVE = 7


def _is_taskbar_eligible(hwnd: int) -> bool:
    """Whether *hwnd* would appear on the Windows taskbar.

    Suspended UWP frames (e.g. a background ``SystemSettings``
    ``ApplicationFrameWindow``), tool windows, and owned transients (dialogs)
    are not taskbar-eligible and must not be treated as live app tiles —
    otherwise a built-in tile whose ``wm_class`` matches a background UWP
    lights up as "running" and can't be closed (the UWP is suspended, so
    ``WM_CLOSE`` is never pumped).
    """
    try:
        user32 = ctypes.windll.user32
        ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        # WS_EX_APPWINDOW forces taskbar eligibility (overrides owner/tool flags).
        if ex_style & WS_EX_APPWINDOW:
            return True
        if ex_style & (WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE):
            return False
        # An owned top-level window (transient/dialog) is not on the taskbar
        # unless WS_EX_APPWINDOW is set (handled above).
        if user32.GetWindow(hwnd, GW_OWNER):
            return False
        return True
    except Exception:
        # Be permissive on error — don't drop genuine app windows.
        return True


_MONITOR_DEFAULTTONEAREST = 2


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize",    wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork",    wintypes.RECT),
        ("dwFlags",   wintypes.DWORD),
    ]


def _covers_screen(hwnd: int) -> bool:
    try:
        user32 = ctypes.windll.user32
        window = wintypes.RECT()
        if not user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(window)):
            return False
        user32.MonitorFromWindow.restype = wintypes.HMONITOR
        monitor = user32.MonitorFromWindow(wintypes.HWND(hwnd), _MONITOR_DEFAULTTONEAREST)
        info = _MONITORINFO(cbSize=ctypes.sizeof(_MONITORINFO))
        if not user32.GetMonitorInfoW(wintypes.HMONITOR(monitor), ctypes.byref(info)):
            return False
        return _contains(window, info.rcMonitor)
    except Exception as exc:
        logger.debug("Reading the size of window %s failed: %s", hwnd, exc)
        return False


def _contains(outer: wintypes.RECT, inner: wintypes.RECT) -> bool:
    return (outer.left <= inner.left and outer.top <= inner.top
            and outer.right >= inner.right and outer.bottom >= inner.bottom)


_DWMWA_CLOAKED = 14


def _in_sight(hwnd: int) -> bool:
    cloaked = wintypes.DWORD()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(
        wintypes.HWND(hwnd), _DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
    return not cloaked.value and foreground.is_on_screen(hwnd)


_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def _get_exe_path(pid: int) -> str | None:
    """Full executable path for a process ID, or None.

    Uses QueryFullProcessImageNameW (kernel32) — the modern, reliable call.
    The older GetModuleFileNameExW lives in psapi, not kernel32, so the previous
    kernel32.GetModuleFileNameExW raised AttributeError and silently returned None
    for *every* window, leaving the whole window list empty.
    """
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if handle:
            try:
                size = ctypes.c_ulong(260)
                buffer = ctypes.create_unicode_buffer(size.value)
                if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                    return buffer.value
            finally:
                kernel32.CloseHandle(handle)
    except Exception as exc:
        logger.debug("QueryFullProcessImageName(%s) failed: %s", pid, exc)
    return None


def _exe_basename(pid: int) -> str:
    """Lowercased executable basename (no extension) for *pid*, e.g. 'systemsettings'."""
    exe = _get_exe_path(pid) or ""
    return os.path.splitext(os.path.basename(exe))[0].lower() if exe else ""


def _resolve_uwp_pid(hwnd: int, host_pid: int) -> int | None:
    """For a UWP frame-host window, find the PID of the real hosted app.

    A UWP app's top-level ``ApplicationFrameWindow`` belongs to
    ApplicationFrameHost.exe; the actual app (e.g. SystemSettings.exe) owns a
    child ``Windows.UI.Core.CoreWindow``. Return the first child PID that differs
    from the host, or None."""
    found = [None]

    EnumChildProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def _cb(child, _lparam):
        cpid = _get_pid(int(child))
        if cpid and cpid != host_pid:
            found[0] = cpid
            return False
        return True

    try:
        ctypes.windll.user32.EnumChildWindows(int(hwnd), EnumChildProc(_cb), 0)
    except Exception as exc:
        logger.debug("EnumChildWindows(%s) failed: %s", hwnd, exc)
    return found[0]


# Shell/system processes whose windows are never app tiles.
# ``systemsettings`` is included because Windows keeps a suspended
# ``SystemSettings.exe`` UWP alive in the background — visible to
# ``EnumWindows`` but not on the taskbar—so without this exclude it would
# surface as a spurious dynamic tile (and light up the built-in Settings
# tile as "running"). The built-in Settings tile launches Settings via
# ``ms-settings:`` directly; it doesn't need the window enumerator.
_SKIP_EXES = frozenset({
    "explorer", "searchui", "searchhost", "searchapp", "shellexperiencehost",
    "startmenuexperiencehost", "textinputhost", "systemsettings",
})

_STEAM_WINDOW_DRAWING_PROCESS = "steamwebhelper"
_KIOSK_BROWSER = "firefox"
_INTERPRETERS = frozenset({"python", "pythonw"})


def _app_pid_and_name_behind_window_process(window_pid: int) -> tuple[int, str]:
    name = _exe_basename(window_pid)
    if name == _STEAM_WINDOW_DRAWING_PROCESS:
        steam_pid = parent_pid(window_pid)
        if steam_pid is not None and _exe_basename(steam_pid) == "steam":
            return steam_pid, "steam"
    if name in _INTERPRETERS:
        return window_pid, script_wm_class(arguments(window_pid)) or name
    if name == _KIOSK_BROWSER:
        return window_pid, environment(window_pid).get(WINDOW_CLASS_VARIABLE) or name
    return window_pid, name


def _game_identity(pid: int) -> str:
    exe_path = _get_exe_path(pid) or ""
    if (steam_app_id := steam_app_id_of(exe_path)) is not None:
        return steam_game_identity(steam_app_id)
    if heroic_app_name := environment(pid).get("HEROIC_APP_NAME"):
        return heroic_game_identity(heroic_app_name)
    if (epic_app_name := epic_app_name_of(exe_path)) is not None:
        return epic_game_identity(epic_app_name)
    return ""


class WindowsWindowManager(PollingWindowManager):
    def _identified(self, window: Window) -> Window:
        return replace(window, game_identity=_game_identity(window.pid))

    def _owned_pids(self, pids: set[int]) -> set[int]:
        return pids

    def _enum_windows(self) -> list[Window]:
        windows = []
        our_pid = self._our_pid

        try:
            user32 = ctypes.windll.user32

            EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

            def enum_proc(hwnd, lparam):
                try:
                    if not _is_visible(int(hwnd)):
                        return True

                    # Win32 analogue of KWin's `!skipTaskbar && normalWindow`:
                    # drop suspended UWP frames, tool windows and owned
                    # transients so they don't surface as running tiles.
                    if not _is_taskbar_eligible(int(hwnd)):
                        return True

                    pid = _get_pid(int(hwnd))
                    if pid == 0 or pid == our_pid:
                        return True

                    title = _get_window_text(int(hwnd))
                    if not title or len(title.strip()) == 0:
                        return True

                    win_pid, basename = _app_pid_and_name_behind_window_process(pid)
                    if basename == "applicationframehost":
                        # UWP window: the frame host isn't the app. Resolve the
                        # real hosted process (e.g. SystemSettings) so the tile
                        # can be matched by its StartupWMClass / resourceClass.
                        real_pid = _resolve_uwp_pid(int(hwnd), pid)
                        if real_pid is None:
                            return True
                        win_pid = real_pid
                        basename = _exe_basename(real_pid)
                        # If resolve returned another ApplicationFrameHost
                        # (an edge case for suspended/empty UWP frames), there
                        # is no real hosted app to tile — skip.
                        if basename == "applicationframehost":
                            return True

                    if basename and basename not in _SKIP_EXES:
                        # resource_class carries the exe basename — the Windows
                        # analogue of an X11/Wayland app id — so Window.matches_app
                        # can attribute the window to a tile (command basename or
                        # StartupWMClass).
                        windows.append(Window(
                            id=str(int(hwnd)),
                            title=title,
                            pid=win_pid,
                            active=False,
                            covers_screen=_covers_screen(int(hwnd)),
                            in_sight=_in_sight(int(hwnd)),
                            desktop_file="",
                            resource_class=basename,
                        ))
                except Exception as e:
                    logger.debug("Error enumerating window 0x%x: %s", hwnd, e)
                return True

            user32.EnumWindows(EnumWindowsProc(enum_proc), 0)
        except Exception as e:
            logger.error("EnumWindows failed: %s", e)

        active_hwnd = user32.GetForegroundWindow()
        if active_hwnd:
            active_id = str(active_hwnd)
            result = []
            for w in windows:
                if w.id == active_id:
                    result.append(replace(w, active=True))
                else:
                    result.append(w)
            windows = result

        return windows

    def activate_window(self, window_id: str) -> None:
        try:
            user32 = ctypes.windll.user32
            hwnd = int(window_id)
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)
            user32.SetForegroundWindow(hwnd)
            logger.info("Activated window: %s", window_id)
        except Exception as e:
            logger.warning("Failed to activate window %s: %s", window_id, e)

    def put_away_window(self, window_id: str) -> None:
        ctypes.windll.user32.ShowWindowAsync(wintypes.HWND(int(window_id)), _SW_SHOWMINNOACTIVE)

    def bring_back_window(self, window_id: str) -> None:
        ctypes.windll.user32.ShowWindowAsync(wintypes.HWND(int(window_id)), _SW_SHOWNOACTIVATE)

    def close_window(self, window_id: str) -> None:
        try:
            user32 = ctypes.windll.user32
            WM_CLOSE = 0x0010
            hwnd = int(window_id)
            user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            logger.info("Closed window: %s", window_id)
        except Exception as e:
            logger.warning("Failed to close window %s: %s", window_id, e)

    def minimize_windows_for_pids(self, pids: set[int]) -> None:
        try:
            user32 = ctypes.windll.user32
            for window in self._windows_for_pids(pids):
                user32.ShowWindow(int(window.id), 6)
            logger.info("Minimized windows for pids: %s", pids)
        except Exception as e:
            logger.warning("Failed to minimize windows: %s", e)

    def activate_windows_for_pids(self, pids: set[int]) -> None:
        for window_id, window in self._cache.items():
            if window.pid in pids:
                self.activate_window(window_id)
                break

    def raise_self(self) -> None:
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if hwnd:
                user32.BringWindowToTop(hwnd)
                user32.ShowWindow(hwnd, 9)
        except Exception as e:
            logger.warning("Failed to raise self: %s", e)
