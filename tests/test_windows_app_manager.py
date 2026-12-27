import sys
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="Tests Windows Win32/ctypes adapters; needs ctypes.windll",
)

from infrastructure.windows.catalog.app_manager import (
    WAIT_TIMEOUT,
    WindowsAppManager,
    _WinHandle,
)


def _make_manager():
    return WindowsAppManager()


def _running_proc(pid=1234):
    """Mock procesu który jeszcze działa (poll() → None)."""
    proc = MagicMock()
    proc.poll.return_value = None
    proc.pid = pid
    return proc




class TestLaunchExe:
    def _launch(self, am, app_id="a", command="C:\\app\\foo.exe", args=None, pid=1234,
                exists=True):
        """Run a normal-exe launch with Popen + Thread mocked.

        ``exists`` controls ``os.path.exists`` for the command — the production
        code routes a missing file to ``_find_in_path`` and then ``os.startfile``
        fallback, so tests that want the Popen path must lie that the file exists.
        """
        proc = _running_proc(pid=pid)
        with patch("infrastructure.windows.catalog.app_manager.subprocess.Popen", return_value=proc) as popen, \
             patch("infrastructure.common.lifecycle.base_app_manager.threading.Thread"), \
             patch("infrastructure.windows.catalog.app_manager.os.path.exists", return_value=exists):
            am.launch(app_id, command, args or [])
        return popen, proc









    def test_returns_true_on_successful_launch(self, qapp):
        am = _make_manager()
        with patch("infrastructure.windows.catalog.app_manager.subprocess.Popen", return_value=_running_proc()), \
             patch("infrastructure.common.lifecycle.base_app_manager.threading.Thread"), \
             patch("infrastructure.windows.catalog.app_manager.os.path.exists", return_value=True):
            assert am.launch("a", "foo.exe") is True

    def test_returns_false_when_already_running(self, qapp):
        am = _make_manager()
        am._processes["a"] = _running_proc()
        with patch("infrastructure.windows.catalog.app_manager.subprocess.Popen"):
            assert am.launch("a", "foo.exe") is False

    def test_returns_false_and_emits_failed_on_file_not_found(self, qapp):
        am = _make_manager()
        failed = []
        am.on_launch_failed(lambda e: failed.append((e.app_id, e.error)))
        with patch("infrastructure.windows.catalog.app_manager.subprocess.Popen", side_effect=FileNotFoundError):
            assert am.launch("c", "C:\\nope.exe") is False
        assert failed and failed[0][0] == "c"
        assert not am.is_running("c")

    def test_returns_false_on_permission_error(self, qapp):
        am = _make_manager()
        with patch("infrastructure.windows.catalog.app_manager.subprocess.Popen", side_effect=PermissionError):
            assert am.launch("a", "C:\\secret.exe") is False


class TestLaunchPathResolution:
    def test_find_in_path_returns_absolute_existing(self, qapp):
        am = _make_manager()
        with patch("infrastructure.windows.catalog.app_manager.os.path.isabs", return_value=True), \
             patch("infrastructure.windows.catalog.app_manager.os.path.exists", return_value=True):
            assert am._find_in_path("C:\\bin\\app.exe") == "C:\\bin\\app.exe"

    def test_find_in_path_resolves_dir(self, qapp, tmp_path):
        exe = tmp_path / "tool.exe"
        exe.write_text("x")
        am = _make_manager()
        with patch.dict("os.environ", {"PATH": str(tmp_path)}):
            assert am._find_in_path("tool") == str(exe)

    def test_find_in_path_appends_exe_extension(self, qapp, tmp_path):
        exe = tmp_path / "thing.exe"
        exe.write_text("x")
        am = _make_manager()
        with patch.dict("os.environ", {"PATH": str(tmp_path)}):
            assert am._find_in_path("thing") == str(exe)

    def test_find_in_path_returns_none_when_missing(self, qapp):
        am = _make_manager()
        with patch.dict("os.environ", {"PATH": "C:\\empty"}):
            assert am._find_in_path("nope") is None

    def test_launch_uses_path_resolved_target(self, qapp, tmp_path):
        exe = tmp_path / "tool.exe"
        exe.write_text("x")
        am = _make_manager()
        proc = _running_proc(pid=555)
        with patch.dict("os.environ", {"PATH": str(tmp_path)}), \
             patch("infrastructure.windows.catalog.app_manager.subprocess.Popen", return_value=proc) as popen, \
             patch("infrastructure.common.lifecycle.base_app_manager.threading.Thread"):
            am.launch("a", "tool")
        assert popen.call_args[0][0][0] == str(exe)


class TestLaunchStartfileFallback:
    def test_startfile_emits_app_started_and_returns_true(self, qapp):
        am = _make_manager()
        received = []
        am.on_started(lambda e: received.append(e.app_id))
        with patch("infrastructure.windows.catalog.app_manager.os.path.exists", return_value=False), \
             patch.object(WindowsAppManager, "_find_in_path", return_value=None), \
             patch("infrastructure.windows.catalog.app_manager.os.startfile") as startfile:
            assert am.launch("e", "weird-command") is True
        startfile.assert_called_once_with("weird-command")
        assert received == ["e"]

    def test_startfile_failure_returns_false_and_emits_failed(self, qapp):
        am = _make_manager()
        failed = []
        am.on_launch_failed(lambda e: failed.append(e.app_id))
        with patch("infrastructure.windows.catalog.app_manager.os.path.exists", return_value=False), \
             patch.object(WindowsAppManager, "_find_in_path", return_value=None), \
             patch("infrastructure.windows.catalog.app_manager.os.startfile", side_effect=OSError("no")):
            assert am.launch("e", "weird-command") is False
        assert failed == ["e"]


class TestLaunchShellExecute:
    def _shell_launch(self, am, app_id="a", command="ms-settings:",
                      hProcess=0x100, pid=4321):
        """Run a shell-execute launch with mocked Win32 calls.

        Patches ``ctypes.byref`` to pass the struct directly so the
        ``ShellExecuteExW`` side_effect can mutate ``sei.hProcess`` — the real
        Win32 call writes the handle back through the byref pointer.
        Returns the windll mock and the SHELLEXECUTEINFO instance."""
        with patch("infrastructure.windows.catalog.app_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.catalog.app_manager.ctypes.byref", lambda obj: obj), \
             patch("infrastructure.windows.catalog.app_manager.ctypes.sizeof", return_value=64), \
             patch("infrastructure.common.lifecycle.base_app_manager.threading.Thread"):
            windll.shell32.ShellExecuteExW.return_value = 1  # success
            windll.kernel32.GetProcessId.return_value = pid
            windll.kernel32.WaitForSingleObject.return_value = WAIT_TIMEOUT
            # Capture the SHELLEXECUTEINFO instance via the call to byref.
            captured = {}

            def _sei_side_effect(sei):
                captured["sei"] = sei
                sei.hProcess = hProcess
                return 1
            windll.shell32.ShellExecuteExW.side_effect = _sei_side_effect
            am.launch(app_id, command)
        return windll, captured.get("sei")

    def test_lnk_routes_to_shell_execute(self, qapp):
        am = _make_manager()
        windll, _ = self._shell_launch(am, command="C:\\shortcuts\\app.lnk")
        assert windll.shell32.ShellExecuteExW.called

    def test_ms_protocol_routes_to_shell_execute(self, qapp):
        am = _make_manager()
        windll, _ = self._shell_launch(am, command="ms-settings:")
        assert windll.shell32.ShellExecuteExW.called

    def test_emits_app_started_when_no_handle(self, qapp):
        """A UWP/protocol activation with no process handle still announces
        start — running state is tracked via window-matching."""
        am = _make_manager()
        received = []
        am.on_started(lambda e: received.append(e.app_id))
        with patch("infrastructure.windows.catalog.app_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.catalog.app_manager.ctypes.byref", lambda obj: obj), \
             patch("infrastructure.windows.catalog.app_manager.ctypes.sizeof", return_value=64), \
             patch("infrastructure.common.lifecycle.base_app_manager.threading.Thread"):
            windll.shell32.ShellExecuteExW.return_value = 1
            am.launch("f", "ms-settings:")
        assert received == ["f"]
        # No process registered — running is detected via window-matching.
        assert not am.is_running("f")

    def test_with_handle_registers_process(self, qapp):
        am = _make_manager()
        # Asserts live INSIDE the patch scope: _WinHandle.poll() calls the real
        # WaitForSingleObject once the mock is gone, and the real Win32 call
        # rejects the fake handle 0x200 (WAIT_FAILED), marking the process
        # exited. Keeping the mock active for the duration of the assertions
        # keeps poll() returning None (WAIT_TIMEOUT) as intended.
        with patch("infrastructure.windows.catalog.app_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.catalog.app_manager.ctypes.byref", lambda obj: obj), \
             patch("infrastructure.windows.catalog.app_manager.ctypes.sizeof", return_value=64), \
             patch("infrastructure.common.lifecycle.base_app_manager.threading.Thread"):
            windll.shell32.ShellExecuteExW.return_value = 1
            windll.kernel32.GetProcessId.return_value = 999
            windll.kernel32.WaitForSingleObject.return_value = WAIT_TIMEOUT

            def _sei(sei):
                sei.hProcess = 0x200
                return 1
            windll.shell32.ShellExecuteExW.side_effect = _sei
            am.launch("c", "C:\\s.lnk")
            assert am.is_running("c")
            assert am.running_pid("c") == 999

    @pytest.mark.parametrize("command, steam_runs, tracked", [
        ("C:\\Steam\\Steam.lnk", True, False),
        ("C:\\Steam\\Steam.lnk", False, True),
        ("C:\\shortcuts\\app.lnk", True, True),
    ])
    def test_a_launch_the_running_steam_takes_over_is_not_tracked(
            self, qapp, command, steam_runs, tracked):
        am, started = _make_manager(), []
        am.on_started(lambda e: started.append(e.app_id))
        with patch("infrastructure.windows.catalog.app_manager.steam_is_running",
                   return_value=steam_runs):
            windll, _ = self._shell_launch(am, app_id="steam", command=command)
        assert ("steam" in am._processes) is tracked
        assert windll.kernel32.CloseHandle.called is not tracked
        assert "steam" in started

    def test_shell_execute_failure_returns_false(self, qapp):
        am = _make_manager()
        failed = []
        am.on_launch_failed(lambda e: failed.append(e.app_id))
        with patch("infrastructure.windows.catalog.app_manager.ctypes.windll") as windll, \
             patch("infrastructure.windows.catalog.app_manager.ctypes.byref", lambda obj: obj), \
             patch("infrastructure.windows.catalog.app_manager.ctypes.sizeof", return_value=64):
            windll.shell32.ShellExecuteExW.return_value = 0  # failure
            assert am.launch("g", "ms-broken:") is False
        assert failed == ["g"]


class TestTerminateIfItStays:
    def _killed_after_the_wait(self, exits_meanwhile):
        am, proc = _make_manager(), _running_proc()
        am._processes["a"] = proc
        with patch("infrastructure.common.lifecycle.base_app_manager.QTimer.singleShot") as timer:
            am.terminate_if_it_stays("a")
        proc.terminate.assert_not_called()
        proc.kill.assert_not_called()
        proc.poll.return_value = 0 if exits_meanwhile else None
        delay_ms, when_due = timer.call_args[0]
        assert delay_ms == 3000
        when_due()
        return proc.kill.called

    def test_a_process_still_running_after_the_wait_is_killed(self, qapp):
        assert self._killed_after_the_wait(exits_meanwhile=False)

    def test_a_process_that_exited_meanwhile_is_not(self, qapp):
        assert not self._killed_after_the_wait(exits_meanwhile=True)

    def test_nothing_is_scheduled_for_an_app_that_is_not_running(self, qapp):
        with patch("infrastructure.common.lifecycle.base_app_manager.QTimer.singleShot") as timer:
            _make_manager().terminate_if_it_stays("a")
        timer.assert_not_called()


class TestSteam:
    CLIENT = "C:\\Steam\\steam.exe"
    MODULE = "infrastructure.windows.catalog.app_manager"

    @pytest.fixture(autouse=True)
    def installed_steam(self):
        with patch("infrastructure.windows.store_clients.steam_client", return_value=self.CLIENT):
            yield

    def _run_by(self, act):
        with patch("subprocess.Popen") as popen, \
             patch("infrastructure.common.lifecycle.base_app_manager.threading.Thread"), \
             patch(f"{self.MODULE}.os.path.exists", return_value=True):
            act(_make_manager())
        return popen.call_args[0][0]

    def test_the_steam_command_launches_the_installed_client_with_its_arguments(self, qapp):
        url = "steam://rungameid/1448600"
        assert self._run_by(lambda am: am.launch("a", "steam", (url,))) == [self.CLIENT, url]

    def test_a_running_steam_is_handed_the_command_through_its_client(self, qapp):
        url = "steam://open/bigpicture"
        assert self._run_by(lambda am: am.hand_over("steam", (url,))) == [self.CLIENT, url]

    def test_a_steam_that_stays_is_asked_to_shut_down_and_not_killed(self, qapp):
        am = _make_manager()
        am._processes["steam"] = _running_proc()
        with patch(f"{self.MODULE}.is_steam", return_value=True), \
             patch.object(am, "hand_over") as hand_over, \
             patch("infrastructure.common.lifecycle.base_app_manager.QTimer.singleShot") as timer:
            am.terminate_if_it_stays("steam")
        hand_over.assert_called_once_with("steam", ("-shutdown",))
        timer.assert_not_called()


class TestWinHandle:
    def test_pid_stored(self):
        h = _WinHandle(hProcess=0x100, pid=4321)
        assert h.pid == 4321
        assert h.returncode is None

    def test_poll_returns_none_when_already_exited(self):
        h = _WinHandle(0x100, 1)
        h.returncode = 0
        assert h.poll() == 0

    def test_poll_returns_none_when_no_handle(self):
        h = _WinHandle(0, 1)
        assert h.poll() is None

    def test_poll_timeout_keeps_none_and_returncode(self):
        h = _WinHandle(0x100, 1)
        with patch("infrastructure.windows.catalog.app_manager.ctypes.windll") as windll:
            windll.kernel32.WaitForSingleObject.return_value = WAIT_TIMEOUT
            assert h.poll() is None
        assert h.returncode is None



    def test_wait_returns_zero_when_no_handle(self):
        h = _WinHandle(0, 1)
        assert h.wait() == 0

    def test_wait_returns_zero_when_already_exited(self):
        h = _WinHandle(0x100, 1)
        h.returncode = 0
        assert h.wait() == 0
