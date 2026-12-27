import logging
import os
import signal
import subprocess
import time
from collections.abc import Mapping, Sequence

from PyQt6.QtCore import QObject
from PyQt6.QtGui import QGuiApplication

from domain.lifecycle.app_events import AppLaunchFailed
from domain.provisioning.catalog import is_bundled
from infrastructure.common.lifecycle.base_app_manager import BaseAppManager
from infrastructure.common.qt.ui.tv_scaling import keep_the_interface_size_from
from infrastructure.linux.audio.qt_multimedia_env import drop_qt_multimedia_overrides
from infrastructure.linux.proc import expand_pid_tree

logger = logging.getLogger(__name__)

# Steam's client runs in a container, in a session of its own, out of killpg's reach.
_EXIT_COMMANDS = {"steam": ("steam", "-shutdown")}


class AppManager(BaseAppManager):
    """Linux app manager — launches apps as fresh process groups.

    Implements the `ProcessManager` port the app-lifecycle coordinator drives.
    Lifecycle events are exposed as framework-agnostic ``EventEmitter``s (the
    ``on_*`` port methods) rather than ``pyqtSignal``s, so the domain observes
    process state without the Qt machinery leaking through the port.
    """

    def launch(
        self,
        app_id: str,
        command: str,
        args: Sequence[object] = (),
        env: Mapping[str, str] | None = None,
    ) -> bool:
        """Start app *app_id*. Returns True if a new process was actually spawned,
        False if already running or the command could not be started — callers
        use this to decide whether to arm post-launch behaviour like deferred hide.
        """
        if self.is_running(app_id):
            logger.warning("App %s is already running — ignoring", app_id)
            return False

        arg_list = [str(a) for a in args]
        logger.info("Launching [%s] %s %s", app_id, command, arg_list)

        proc_env = self._build_env(command, env)

        try:
            proc = subprocess.Popen(
                [command] + arg_list,
                start_new_session=True,   # new session → separate process group
                env=proc_env,
            )
        except FileNotFoundError:
            return self._fail_launch(app_id, command, f"Command not found: {command}")
        except PermissionError:
            return self._fail_launch(app_id, command, f"Permission denied: {command}")

        return self._after_spawn(app_id, proc)

    # ── platform hooks ────────────────────────────────────────────────────────

    def process_tree(self, pid: int) -> set[int]:
        return expand_pid_tree({pid})

    def _prepare_env(self, command: str, proc_env: dict[str, str]) -> None:
        # A Qt child inheriting our layer-shell integration would respect panel
        # struts instead of going truly full-screen, leaving cut-off bars.
        proc_env.pop("QT_WAYLAND_SHELL_INTEGRATION", None)
        drop_qt_multimedia_overrides(proc_env)
        if not is_bundled(command):
            keep_the_interface_size_from(proc_env, QGuiApplication.instance())

    def _ask_to_exit(self, proc: subprocess.Popen) -> bool:
        exit_command = _EXIT_COMMANDS.get(os.path.basename(proc.args[0]))
        if exit_command is None:
            return False
        logger.info("Asking pid %d to exit: %s", proc.pid, " ".join(exit_command))
        try:
            exiting = subprocess.Popen(
                exit_command, start_new_session=True, env=self._build_env(exit_command[0], None))
        except OSError as exc:
            logger.error("Cannot run %s: %s", exit_command, exc)
            return False
        self._leave_no_zombie(exiting)
        return True

    def _terminate_proc(self, proc: subprocess.Popen) -> None:
        logger.info("SIGTERM to process group of pid %d", proc.pid)
        self._killpg(proc, signal.SIGTERM)

    def _force_kill_proc(self, proc: subprocess.Popen) -> None:
        logger.warning("Forcing SIGKILL for pid %d", proc.pid)
        self._killpg(proc, signal.SIGKILL)

    def _wait_for_exit(self, proc: subprocess.Popen) -> None:
        # Wait for the leader, then the whole process group: launchers (Steam,
        # Lutris, …) fork+exec and exit before the real app does.
        pgid = proc.pid
        proc.wait()
        while True:
            try:
                os.killpg(pgid, 0)   # signal 0 = just check if it exists
            except (ProcessLookupError, PermissionError):
                break
            time.sleep(0.2)

    # ── internal ──────────────────────────────────────────────────────────────

    def _killpg(self, proc: subprocess.Popen, sig: signal.Signals) -> None:
        try:
            os.killpg(os.getpgid(proc.pid), sig)
        except ProcessLookupError:
            pass
        except Exception as e:
            logger.error("killpg(%s) failed: %s", sig.name, e)
