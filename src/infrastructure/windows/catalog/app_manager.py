"""Windows app manager - launches apps via .lnk or .exe."""

import ctypes
import logging
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from ctypes import wintypes
from pathlib import PureWindowsPath

from domain.lifecycle.app_events import AppStarted
from infrastructure.common.lifecycle.base_app_manager import BaseAppManager, Proc
from infrastructure.windows._win32 import SEE_MASK_NOCLOSEPROCESS, _SHELLEXECUTEINFO
from infrastructure.windows.display.scaling import leave_the_scale_to_windows, scale_left_to_windows
from infrastructure.windows.proc import is_steam, process_tree, steam_is_running
from infrastructure.windows.steam import STEAM_COMMAND, steam_client

logger = logging.getLogger(__name__)

CREATE_NO_WINDOW = 0x08000000
WAIT_TIMEOUT = 0x00000102

_STEAM_EXIT = ("-shutdown",)


def _starts_steam(command: str) -> bool:
    return PureWindowsPath(command).stem.lower() == "steam"


def _program_of(command: str) -> str:
    if command.lower() == STEAM_COMMAND:
        return steam_client() or command
    return command


def _runs_on_our_interpreter(command: str) -> bool:
    return PureWindowsPath(command).parent == PureWindowsPath(sys.executable).parent


class _WinHandle:
    """Thin subprocess.Popen-compatible wrapper around a Win32 process HANDLE."""

    def __init__(self, hProcess: int, pid: int) -> None:
        self._h = hProcess
        self.pid = pid
        self.returncode: int | None = None

    def poll(self) -> int | None:
        if self.returncode is not None or not self._h:
            return self.returncode
        rc = ctypes.windll.kernel32.WaitForSingleObject(self._h, 0)
        if rc != WAIT_TIMEOUT:
            self._read_exit_code()
        return self.returncode

    def wait(self) -> int:
        if self.returncode is None and self._h:
            ctypes.windll.kernel32.WaitForSingleObject(self._h, 0xFFFFFFFF)
            self._read_exit_code()
        return self.returncode or 0

    def terminate(self) -> None:
        if self._h:
            ctypes.windll.kernel32.TerminateProcess(self._h, 1)

    def kill(self) -> None:
        self.terminate()

    def _read_exit_code(self) -> None:
        ec = wintypes.DWORD()
        ctypes.windll.kernel32.GetExitCodeProcess(self._h, ctypes.byref(ec))
        self.returncode = ec.value
        ctypes.windll.kernel32.CloseHandle(self._h)
        self._h = None


class WindowsAppManager(BaseAppManager):
    """Manages running applications on Windows."""

    terminates_without_warning = True

    def launch(
        self,
        app_id: str,
        command: str,
        args: Sequence[object] = (),
        env: Mapping[str, str] | None = None,
    ) -> bool:
        if self.is_running(app_id):
            logger.warning("App %s is already running", app_id)
            return False

        arg_list = [str(a) for a in args]
        logger.info("Launching [%s] %s %s", app_id, command, arg_list)

        proc_env = self._build_env(command, env)

        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = 1

        try:
            # Protocol handlers (ms-settings: …) and shortcuts (.lnk) go through
            # the shell, which resolves them without pywin32/.lnk parsing.
            if command.startswith("ms-") or command.lower().endswith(".lnk"):
                return self._shell_execute(app_id, command)

            target = _program_of(command)
            if os.path.exists(target):
                proc = subprocess.Popen(
                    [target] + arg_list,
                    env=proc_env,
                    startupinfo=startupinfo,
                    creationflags=CREATE_NO_WINDOW,
                )
            else:
                found = self._find_in_path(target)
                if found is None:
                    try:
                        with scale_left_to_windows():
                            os.startfile(command)
                        self._started_emitter.emit(AppStarted(app_id))
                        return True
                    except Exception:
                        return self._fail_launch(app_id, command, f"Command not found: {command}")
                else:
                    target = found
                    proc = subprocess.Popen(
                        [target] + arg_list,
                        env=proc_env,
                        startupinfo=startupinfo,
                        creationflags=CREATE_NO_WINDOW,
                    )
        except FileNotFoundError as e:
            return self._fail_launch(app_id, command, f"Command not found: {command} - {e}")
        except PermissionError as e:
            return self._fail_launch(app_id, command, f"Permission denied: {command} - {e}")
        except Exception as e:
            return self._fail_launch(app_id, command, f"Failed to launch {command}: {e}")

        return self._after_spawn(app_id, proc)

    def hand_over(
        self,
        command: str,
        args: Sequence[object] = (),
        env: Mapping[str, str] | None = None,
    ) -> None:
        super().hand_over(_program_of(command), args, env)

    def _shell_execute(self, app_id: str, command: str) -> bool:
        """Launch a protocol or shortcut via ShellExecuteEx.

        Tracks the spawned process when the shell returns a handle (normal exe
        targets do, thanks to SEE_MASK_NOCLOSEPROCESS); some protocol/UWP
        activations return none and rely on window-matching for running state."""
        process_only_wakes_running_steam = _starts_steam(command) and steam_is_running()
        sei = _SHELLEXECUTEINFO()
        sei.cbSize = ctypes.sizeof(_SHELLEXECUTEINFO)
        sei.fMask = SEE_MASK_NOCLOSEPROCESS
        sei.lpFile = command
        sei.nShow = 1  # SW_SHOW
        with scale_left_to_windows():
            ok = ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(sei))
        if not ok:
            return self._fail_launch(app_id, command, f"ShellExecuteEx failed for {command}")
        if process_only_wakes_running_steam:
            logger.info("Handed %s over to the running Steam", app_id)
            if sei.hProcess:
                ctypes.windll.kernel32.CloseHandle(sei.hProcess)
        elif sei.hProcess:
            pid = ctypes.windll.kernel32.GetProcessId(sei.hProcess)
            proc = _WinHandle(int(sei.hProcess), pid)
            self._after_spawn(app_id, proc)
        else:
            logger.info("No process handle for %s — running tracked via window match", command)
        self._started_emitter.emit(AppStarted(app_id))
        return True

    def _find_in_path(self, cmd: str) -> str | None:
        if os.path.isabs(cmd) and os.path.exists(cmd):
            return cmd
        path_dirs = os.environ.get('PATH', '').split(os.pathsep)
        for d in path_dirs:
            candidate = os.path.join(d, cmd)
            if os.path.exists(candidate):
                return candidate
            candidate_ext = candidate + '.exe'
            if os.path.exists(candidate_ext):
                return candidate_ext
        return None

    # ── platform hooks ────────────────────────────────────────────────────────

    def process_tree(self, pid: int) -> set[int]:
        return process_tree(pid)

    def _prepare_env(self, command: str, proc_env: dict[str, str]) -> None:
        if not _runs_on_our_interpreter(command):
            leave_the_scale_to_windows(proc_env)

    def terminate_if_it_stays(self, app_id: str) -> None:
        if self.is_running(app_id) and self._ask_to_exit(self._processes[app_id]):
            return
        super().terminate_if_it_stays(app_id)

    def _ask_to_exit(self, proc: Proc) -> bool:
        if not is_steam(proc.pid):
            return False
        self.hand_over(STEAM_COMMAND, _STEAM_EXIT)
        return True

    def _terminate_proc(self, proc: Proc) -> None:
        proc.terminate()

    def _force_kill_proc(self, proc: Proc) -> None:
        proc.kill()

    def _wait_for_exit(self, proc: Proc) -> None:
        proc.wait()