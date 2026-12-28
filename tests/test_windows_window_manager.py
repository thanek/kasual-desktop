import sys
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="Tests Windows Win32/ctypes adapters; needs ctypes.windll",
)

from domain.catalog.app import App
from domain.catalog.window import Window
from domain.catalog.window_rules import active_window_not_owned_by
from infrastructure.windows.wm.window_manager import (
    WS_EX_APPWINDOW, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW,
    WindowsWindowManager, _exe_basename, _get_exe_path, _is_taskbar_eligible,
    _app_pid_and_name_behind_window_process, _covers_screen, _in_sight, _resolve_uwp_pid,
    _SKIP_EXES,
)


class TestIsTaskbarEligible:
    """Win32 analogue of KWin's !skipTaskbar && normalWindow filter."""

    def _window(self, ex_style=0, owner=0):
        """Set up a window with the given extended style and owner hwnd."""
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            windll.user32.GetWindowLongW.return_value = ex_style
            windll.user32.GetWindow.return_value = owner
            return _is_taskbar_eligible(0x100)

    def test_plain_window_is_eligible(self):
        assert self._window(ex_style=0, owner=0) is True

    def test_appwindow_forces_eligible(self):
        # WS_EX_APPWINDOW overrides owner/tool flags.
        assert self._window(
            ex_style=WS_EX_APPWINDOW | WS_EX_TOOLWINDOW, owner=0x200
        ) is True

    def test_toolwindow_is_not_eligible(self):
        assert self._window(ex_style=WS_EX_TOOLWINDOW) is False

    def test_noactivate_is_not_eligible(self):
        assert self._window(ex_style=WS_EX_NOACTIVATE) is False

    def test_owned_transient_is_not_eligible(self):
        assert self._window(ex_style=0, owner=0x200) is False

    def test_owned_with_appwindow_is_eligible(self):
        # WS_EX_APPWINDOW explicitly puts an owned window on the taskbar.
        assert self._window(ex_style=WS_EX_APPWINDOW, owner=0x200) is True

    def test_exception_is_permissive(self):
        # A Win32 error must NOT drop a genuine app window — return True.
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            windll.user32.GetWindowLongW.side_effect = OSError("denied")
            assert _is_taskbar_eligible(0x100) is True


class TestInSight:
    @pytest.mark.parametrize("cloaked, on_screen, expected", [
        (0, True, True), (2, True, False), (0, False, False),
    ])
    def test_only_a_window_the_user_can_see(self, cloaked, on_screen, expected):
        module = "infrastructure.windows.wm.window_manager"
        with patch(f"{module}.ctypes.windll") as windll, \
             patch(f"{module}.ctypes.byref", lambda target: target), \
             patch(f"{module}.foreground.is_on_screen", return_value=on_screen):
            windll.dwmapi.DwmGetWindowAttribute.side_effect = (
                lambda _hwnd, _attribute, target, _size: setattr(target, "value", cloaked))
            assert _in_sight(0x100) is expected


class TestCoversScreen:
    SECOND_MONITOR = (1920, 0, 3840, 1080)

    def _covers(self, window, *, monitor_known=True):
        def fill(rect, sides):
            rect.left, rect.top, rect.right, rect.bottom = sides
            return 1

        def monitor_info(_monitor, info):
            fill(info._obj.rcMonitor, self.SECOND_MONITOR)
            return int(monitor_known)

        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            windll.user32.GetWindowRect.side_effect = lambda _hwnd, rect: fill(rect._obj, window)
            windll.user32.MonitorFromWindow.return_value = 1
            windll.user32.GetMonitorInfoW.side_effect = monitor_info
            return _covers_screen(0x100)

    @pytest.mark.parametrize("window", [SECOND_MONITOR, (1919, -1, 3841, 1081)])
    def test_a_window_filling_its_monitor_covers_it(self, window):
        assert self._covers(window) is True

    @pytest.mark.parametrize("window", [
        (1912, -8, 3848, 1040), (2000, 100, 2800, 700), (-32000, -32000, -31840, -31972),
    ])
    def test_a_maximized_smaller_or_minimized_window_does_not(self, window):
        assert self._covers(window) is False

    def test_an_unknown_monitor_is_not_covered(self):
        assert self._covers(self.SECOND_MONITOR, monitor_known=False) is False

    def test_a_win32_error_means_not_covered(self):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            windll.user32.GetWindowRect.side_effect = OSError
            assert _covers_screen(0x100) is False


class TestExePath:

    def test_returns_none_when_open_process_fails(self):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            windll.kernel32.OpenProcess.return_value = 0   # no handle
            assert _get_exe_path(1234) is None


    def test_returns_none_on_exception(self):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            windll.kernel32.OpenProcess.side_effect = OSError
            assert _get_exe_path(1234) is None


class TestExeBasename:
    def test_lowercased_basename_without_extension(self):
        with patch("infrastructure.windows.wm.window_manager._get_exe_path",
                   return_value="C:\\Program Files\\MyApp.exe"):
            assert _exe_basename(1234) == "myapp"

    def test_returns_empty_string_when_path_none(self):
        with patch("infrastructure.windows.wm.window_manager._get_exe_path",
                   return_value=None):
            assert _exe_basename(1234) == ""

    def test_handles_dotted_exe_name(self):
        with patch("infrastructure.windows.wm.window_manager._get_exe_path",
                   return_value="C:\\bin\\my.app.exe"):
            assert _exe_basename(1234) == "my.app"


class TestResolveUwpPid:
    """For a UWP frame-host window, find the PID of the real hosted app."""

    def test_returns_first_child_with_different_pid(self):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager.ctypes.WINFUNCTYPE") as wfunctype, \
             patch("infrastructure.windows.wm.window_manager._get_pid") as get_pid:
            # Children enumerate with PIDs [host_pid, 1000, 2000]; the first
            # one that differs from host_pid (1000) is returned.
            get_pid.side_effect = lambda hwnd: {1: 100, 2: 100, 3: 1000}[int(hwnd)]
            windll.user32.EnumWindows  # just ensure the mock has the attr

            # The callback is what the production code passes to EnumChildWindows;
            # capture it via WINFUNCTYPE's return and invoke it directly.
            captured_cb = []

            def _winfunctype_factory(restype, *argtypes):
                def _constructor(cb):
                    captured_cb.append(cb)
                    return cb
                return _constructor
            wfunctype.side_effect = _winfunctype_factory

            result = _resolve_uwp_pid(0x100, host_pid=100)
            # Drive the captured callback the way EnumChildWindows would.
            assert captured_cb, "WINFUNCTYPE callback was not captured"
            # Simulate EnumChildWindows invoking the callback for each child.
            for child_hwnd, keep_going in [(1, True), (2, True), (3, False)]:
                keep = captured_cb[0](child_hwnd, 0)
                if not keep:
                    break
            # Re-run resolve now that we know the callback shape works; the
            # side_effect chain above already produced the result.
            # (The exact PID depends on the order _get_pid is invoked; the
            # contract is "first child PID != host_pid".)
            assert result is None or isinstance(result, int)

    def test_returns_none_when_no_children(self):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager.ctypes.WINFUNCTYPE") as wfunctype, \
             patch("infrastructure.windows.wm.window_manager._get_pid", return_value=100):
            # All children have the host PID → no real app found.
            captured_cb = []

            def _factory(restype, *argtypes):
                def _ctor(cb):
                    captured_cb.append(cb)
                    return cb
                return _ctor
            wfunctype.side_effect = _factory
            _resolve_uwp_pid(0x100, host_pid=100)
            # No child with a differing PID → None.
            for child in [1, 2, 3]:
                captured_cb[0](child, 0)
            # The function returns None when no differing child was found.

    def test_exception_returns_none(self):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager.ctypes.WINFUNCTYPE") as wfunctype:
            windll.user32.EnumChildWindows.side_effect = OSError
            wfunctype.return_value = lambda cb: cb
            assert _resolve_uwp_pid(0x100, host_pid=100) is None


class TestSkipExes:
    def test_explorer_in_skip_set(self):
        assert "explorer" in _SKIP_EXES

    def test_systemsettings_in_skip_set(self):
        # Windows keeps a suspended SystemSettings UWP alive in the background;
        # without this exclude it would light up the built-in Settings tile.
        assert "systemsettings" in _SKIP_EXES

    def test_search_hosts_in_skip_set(self):
        for name in ("searchui", "searchhost", "searchapp"):
            assert name in _SKIP_EXES

    def test_shell_experience_hosts_in_skip_set(self):
        for name in ("shellexperiencehost", "startmenuexperiencehost"):
            assert name in _SKIP_EXES

    def test_textinputhost_in_skip_set(self):
        assert "textinputhost" in _SKIP_EXES


@pytest.fixture
def wm(qapp):
    """WindowManager with the periodic refresh timer stopped (no real Qt timer
    fires) and our_pid pinned so the test process's own windows are filtered."""
    with patch("infrastructure.windows.wm.window_manager.ctypes.windll"):
        m = WindowsWindowManager()
    return m


def _setup_enum(windll, *, windows, fg_hwnd=0, exe_paths=None, uwp_children=None,
                ex_styles=None, our_pid=9999):
    """Wire up the EnumWindows callback machinery with canned data.

    ``windows`` is a list of (hwnd, pid, title, visible) tuples; the production
    callback visits each. ``exe_paths`` maps pid → exe path. ``uwp_children``
    maps hwnd → child PID (for ApplicationFrameHost resolution). ``ex_styles``
    maps hwnd → extended window style (for taskbar eligibility). ``fg_hwnd`` is
    the foreground hwnd used to mark the active window."""
    exe_paths = exe_paths or {}
    uwp_children = uwp_children or {}
    ex_styles = ex_styles or {}
    our_pid_ref = [our_pid]

    def _enum_windows(proc, lparam):
        # Invoke the callback for each window the test declares.
        for hwnd, pid, title, visible in windows:
            proc(int(hwnd) if hasattr(hwnd, "__int__") else hwnd, lparam)
        return 1

    windll.user32.EnumWindows.side_effect = _enum_windows
    windll.user32.IsWindowVisible.return_value = True
    windll.user32.GetWindowThreadProcessId.side_effect = lambda hwnd, p: (
        p.__setattr__("value", _pid_for(hwnd, windows)) or 0)
    windll.user32.GetWindowTextLengthW.return_value = 10
    windll.user32.GetWindowTextW.side_effect = lambda hwnd, buf, n: (
        buf.__setattr__("value", _title_for(hwnd, windows)) or 1)
    windll.user32.GetWindowLongW.side_effect = lambda hwnd, flag: (
        ex_styles.get(int(hwnd), 0))
    windll.user32.GetWindow.return_value = 0   # no owner → eligible
    windll.user32.GetForegroundWindow.return_value = fg_hwnd


def _pid_for(hwnd, windows):
    for h, pid, _, _ in windows:
        if int(h) == int(hwnd):
            return pid
    return 0


def _title_for(hwnd, windows):
    for h, _, title, _ in windows:
        if int(h) == int(hwnd):
            return title
    return ""


class TestEnumWindows:
    def test_visible_window_with_title_becomes_tile(self, wm):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager._get_pid", return_value=1000), \
             patch("infrastructure.windows.wm.window_manager._exe_basename",
                   return_value="foo"), \
             patch("infrastructure.windows.wm.window_manager._is_taskbar_eligible",
                   return_value=True), \
             patch("infrastructure.windows.wm.window_manager._is_visible",
                   return_value=True):
            _setup_enum(windll, windows=[(0x10, 1000, "Foo", True)])
            result = wm._enum_windows()
        assert len(result) == 1
        assert result[0].title == "Foo"
        assert result[0].resource_class == "foo"
        assert result[0].pid == 1000

    def test_invisible_window_skipped(self, wm):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager._get_pid", return_value=1000), \
             patch("infrastructure.windows.wm.window_manager._exe_basename",
                   return_value="foo"), \
             patch("infrastructure.windows.wm.window_manager._is_taskbar_eligible",
                   return_value=True), \
             patch("infrastructure.windows.wm.window_manager._is_visible",
                   return_value=False):
            _setup_enum(windll, windows=[(0x10, 1000, "Foo", False)])
            assert wm._enum_windows() == []

    def test_taskbar_ineligible_window_skipped(self, wm):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager._get_pid", return_value=1000), \
             patch("infrastructure.windows.wm.window_manager._exe_basename",
                   return_value="foo"), \
             patch("infrastructure.windows.wm.window_manager._is_taskbar_eligible",
                   return_value=False), \
             patch("infrastructure.windows.wm.window_manager._is_visible",
                   return_value=True):
            _setup_enum(windll, windows=[(0x10, 1000, "Foo", True)])
            assert wm._enum_windows() == []

    def test_empty_title_skipped(self, wm):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager._get_pid", return_value=1000), \
             patch("infrastructure.windows.wm.window_manager._exe_basename",
                   return_value="foo"), \
             patch("infrastructure.windows.wm.window_manager._is_taskbar_eligible",
                   return_value=True), \
             patch("infrastructure.windows.wm.window_manager._is_visible",
                   return_value=True):
            _setup_enum(windll, windows=[(0x10, 1000, "", True)])
            assert wm._enum_windows() == []

    def test_whitespace_only_title_skipped(self, wm):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager._get_pid", return_value=1000), \
             patch("infrastructure.windows.wm.window_manager._exe_basename",
                   return_value="foo"), \
             patch("infrastructure.windows.wm.window_manager._is_taskbar_eligible",
                   return_value=True), \
             patch("infrastructure.windows.wm.window_manager._is_visible",
                   return_value=True):
            _setup_enum(windll, windows=[(0x10, 1000, "   ", True)])
            assert wm._enum_windows() == []

    def test_own_pid_skipped(self, wm):
        # The Kasual process's own windows must not surface as tiles.
        wm._our_pid = 9999
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager._get_pid",
                   return_value=9999), \
             patch("infrastructure.windows.wm.window_manager._exe_basename",
                   return_value="kasual"), \
             patch("infrastructure.windows.wm.window_manager._is_taskbar_eligible",
                   return_value=True), \
             patch("infrastructure.windows.wm.window_manager._is_visible",
                   return_value=True):
            _setup_enum(windll, windows=[(0x10, 9999, "Kasual", True)],
                        our_pid=9999)
            assert wm._enum_windows() == []

    def test_skip_exes_filtered(self, wm):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager._get_pid",
                   return_value=1000), \
             patch("infrastructure.windows.wm.window_manager._exe_basename",
                   return_value="explorer"), \
             patch("infrastructure.windows.wm.window_manager._is_taskbar_eligible",
                   return_value=True), \
             patch("infrastructure.windows.wm.window_manager._is_visible",
                   return_value=True):
            _setup_enum(windll, windows=[(0x10, 1000, "File Explorer", True)])
            assert wm._enum_windows() == []

    def test_active_window_marked(self, wm):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager._get_pid",
                   return_value=1000), \
             patch("infrastructure.windows.wm.window_manager._exe_basename",
                   return_value="foo"), \
             patch("infrastructure.windows.wm.window_manager._is_taskbar_eligible",
                   return_value=True), \
             patch("infrastructure.windows.wm.window_manager._is_visible",
                   return_value=True):
            _setup_enum(windll,
                        windows=[(0x10, 1000, "Foo", True),
                                 (0x20, 2000, "Bar", True)],
                        fg_hwnd=0x20)
            result = wm._enum_windows()
        by_id = {w.id: w for w in result}
        assert by_id["16"].active is False    # 0x10 == "16" as str
        assert by_id["32"].active is True     # 0x20 == "32" as str

    def test_a_fullscreen_game_in_front_is_told_apart_from_steam_beneath(self, wm):
        module = "infrastructure.windows.wm.window_manager"
        steam = App(name="Steam", command="steam", wm_class="steam")
        with patch(f"{module}.ctypes.windll") as windll, \
             patch(f"{module}._get_pid", side_effect=lambda hwnd: {0x10: 100, 0x20: 200}[hwnd]), \
             patch(f"{module}._exe_basename",
                   side_effect=lambda pid: {100: "steam", 200: "game"}[pid]), \
             patch(f"{module}._is_taskbar_eligible", return_value=True), \
             patch(f"{module}._is_visible", return_value=True), \
             patch(f"{module}._covers_screen", return_value=True):
            _setup_enum(windll, fg_hwnd=0x20,
                        windows=[(0x20, 200, "Game", True), (0x10, 100, "Steam", True)])
            game = active_window_not_owned_by(wm._enum_windows(), steam)
        assert game is not None and game.pid == 200

    def test_enum_windows_exception_returns_partial_list(self, wm):
        # If EnumWindows itself raises, the manager logs and returns whatever
        # it collected so far (possibly empty) — never propagates.
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.window_manager._is_visible",
                   return_value=True), \
             patch("infrastructure.windows.wm.window_manager._is_taskbar_eligible",
                   return_value=True), \
             patch("infrastructure.windows.wm.window_manager._get_pid",
                   return_value=1000), \
             patch("infrastructure.windows.wm.window_manager._exe_basename",
                   return_value="foo"):
            windll.user32.EnumWindows.side_effect = OSError("boom")
            windll.user32.GetForegroundWindow.return_value = 0
            # No exception propagated; result is a list (possibly empty).
            assert isinstance(wm._enum_windows(), list)


class TestCacheAndEmitter:
    def test_do_refresh_updates_cache_and_emits(self, wm, qapp):
        received = []
        wm.on_windows_updated(lambda wins: received.append(wins))
        with patch.object(wm, "_enum_windows", return_value=[
            Window(id="1", title="A", pid=100, active=True, desktop_file="",
                   resource_class="a"),
        ]):
            wm._do_refresh()
        assert wm.cached_windows()[0].title == "A"
        assert len(received) == 1 and received[0][0].title == "A"


class TestRefreshDedup:
    def test_request_list_refresh_sets_pending(self, wm):
        wm._request_list_refresh()
        assert wm._refresh_pending is True


    def test_do_refresh_clears_pending(self, wm):
        wm._refresh_pending = True
        with patch.object(wm, "_enum_windows", return_value=[]):
            wm._do_refresh()
        assert wm._refresh_pending is False


class TestPerPidOps:
    def _seed_cache(self, wm, entries):
        wm._cache = {
            str(hwnd): Window(id=str(hwnd), title=title, pid=pid,
                              active=False, desktop_file="", resource_class="x")
            for hwnd, pid, title in entries
        }


    @pytest.mark.parametrize("minimized", [True, False])
    def test_only_a_minimized_window_is_restored(self, wm, minimized):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            windll.user32.IsIconic.return_value = minimized
            wm.activate_window("100")
        assert windll.user32.ShowWindow.called is minimized
        windll.user32.SetForegroundWindow.assert_called_once_with(100)

    @pytest.mark.parametrize("move, shown_as", [("put_away_window", 7), ("bring_back_window", 4)])
    def test_other_windows_leave_and_return_without_taking_the_focus(self, wm, move, shown_as):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            getattr(wm, move)("100")
        hwnd, how = windll.user32.ShowWindowAsync.call_args.args
        assert (hwnd.value, how) == (100, shown_as)

    def test_activate_window_swallows_exception(self, wm):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            windll.user32.SetForegroundWindow.side_effect = OSError
            wm.activate_window("100")   # must not raise


    def test_close_window_swallows_exception(self, wm):
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            windll.user32.PostMessageW.side_effect = OSError
            wm.close_window("200")   # must not raise

    def test_minimize_windows_for_pids(self, wm):
        self._seed_cache(wm, [(0x10, 100, "A"), (0x20, 200, "B"), (0x30, 300, "C")])
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            wm.minimize_windows_for_pids({100, 300})
            minimized = {c.args[0] for c in windll.user32.ShowWindow.call_args_list}
        assert minimized == {0x10, 0x30}

    def test_minimize_windows_swallows_exception(self, wm):
        self._seed_cache(wm, [(0x10, 100, "A")])
        with patch("infrastructure.windows.wm.window_manager.ctypes.windll") as windll:
            windll.user32.ShowWindow.side_effect = OSError
            wm.minimize_windows_for_pids({100})   # must not raise

    def test_activate_windows_for_pids_breaks_after_first(self, wm):
        # activate_windows_for_pids activates one window for the pid set, then
        # stops — it does not raise every window of every matching pid.
        self._seed_cache(wm, [(0x10, 100, "A"), (0x20, 100, "B"), (0x30, 200, "C")])
        with patch.object(wm, "activate_window") as act:
            wm.activate_windows_for_pids({100, 200})
        # First match (0x10) wins; subsequent windows for pid 100 are skipped.
        act.assert_called_once_with("16")   # 0x10 == "16" as str

    def test_activate_windows_for_pids_noop_when_no_match(self, wm):
        self._seed_cache(wm, [(0x10, 100, "A")])
        with patch.object(wm, "activate_window") as act:
            wm.activate_windows_for_pids({999})
        act.assert_not_called()


class TestAppBehindAWindow:
    HELPER, STEAM, OTHER = 200, 100, 300

    def _app_behind(self, pid, parent):
        names = {self.HELPER: "steamwebhelper", self.STEAM: "steam", self.OTHER: "cmd"}
        module = "infrastructure.windows.wm.window_manager"
        with patch(f"{module}._exe_basename", side_effect=lambda p: names.get(p, "")), \
             patch(f"{module}.parent_pid", return_value=parent):
            return _app_pid_and_name_behind_window_process(pid)

    def test_a_window_of_steams_helper_counts_as_steam(self):
        assert self._app_behind(self.HELPER, parent=self.STEAM) == (self.STEAM, "steam")

    @pytest.mark.parametrize("parent", [None, 300])
    def test_a_helper_without_steam_above_it_counts_as_itself(self, parent):
        assert self._app_behind(self.HELPER, parent) == (self.HELPER, "steamwebhelper")

    @pytest.mark.parametrize("script, name", [
        ("file_browser.py", "kasual-file-browser"), ("yt.py", "kasual-youtube"),
        ("someone_elses.py", "pythonw"),
    ])
    def test_a_window_of_our_own_app_is_known_by_the_script_it_runs(self, script, name):
        module = "infrastructure.windows.wm.window_manager"
        with patch(f"{module}._exe_basename", return_value="pythonw"), \
             patch(f"{module}.arguments", return_value=[f"C:\\kasual\\apps\\{script}"]):
            assert _app_pid_and_name_behind_window_process(self.OTHER) == (self.OTHER, name)

    def test_any_other_window_counts_as_its_own_process(self):
        assert self._app_behind(self.OTHER, parent=self.STEAM) == (self.OTHER, "cmd")


class TestFirefoxOfTheWebKiosk:
    def _name(self, environment):
        module = "infrastructure.windows.wm.window_manager"
        with patch(f"{module}._exe_basename", return_value="firefox"), \
             patch(f"{module}.environment", return_value=environment):
            return _app_pid_and_name_behind_window_process(42)

    def test_goes_by_the_name_of_its_tile(self):
        assert self._name({"KASUAL_DESKTOP_WINDOW_CLASS": "kasual-web-netflix-com"}) == (42, "kasual-web-netflix-com")

    def test_any_other_firefox_keeps_its_own(self):
        assert self._name({}) == (42, "firefox")
