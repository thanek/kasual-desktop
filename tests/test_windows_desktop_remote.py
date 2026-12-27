"""kasual.ps1 <command> reaches the running Kasual Desktop over a named pipe."""

import gc
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="named pipes")

from PyQt6.QtCore import QThread

from infrastructure.common.remote_commands import REMOTE_COMMANDS

_ROOT = Path(__file__).resolve().parent.parent
_PIPE = "kasual-desktop-remote-unit-test"
_HANDLERS = {
    "show": "show", "hide": "hide",
    "show-menu": "show_menu", "hide-menu": "hide_menu", "toggle-menu": "toggle_menu",
}


class Telling(QThread):
    def __init__(self, command):
        super().__init__()
        self._command = command
        self.exit_code = None

    def run(self):
        from infrastructure.windows.desktop_remote import tell_running_desktop
        self.exit_code = tell_running_desktop(self._command, _PIPE)


@pytest.fixture
def handlers():
    return {name: MagicMock(return_value=None) for name in _HANDLERS.values()}


@pytest.fixture(autouse=True)
def remote(qapp, handlers):
    from infrastructure.windows.desktop_remote import DesktopRemotePipe
    remote = DesktopRemotePipe(**handlers, name=_PIPE)
    yield remote
    remote.close()


@pytest.mark.parametrize("command", REMOTE_COMMANDS)
def test_each_command_reaches_its_own_handler(qtbot, handlers, command):
    telling = Telling(command)
    telling.start()
    qtbot.waitUntil(telling.isFinished, timeout=3000)

    assert telling.exit_code == 0
    assert [name for name, handler in handlers.items() if handler.called] == [_HANDLERS[command]]


def test_a_garbage_collection_right_after_connecting_loses_no_command(qtbot, handlers, remote):
    remote._server.newConnection.connect(gc.collect)
    telling = Telling("show")
    telling.start()
    qtbot.waitUntil(telling.isFinished, timeout=8000)

    assert telling.exit_code == 0
    handlers["show"].assert_called_once_with()


def test_without_a_running_desktop_the_command_fails_and_says_so(capsys):
    from infrastructure.windows.desktop_remote import tell_running_desktop

    assert tell_running_desktop("show", "kasual-desktop-nobody-here") == 1
    assert "Kasual Desktop did not answer: it is not running" in capsys.readouterr().err


def test_the_launcher_passes_every_command_through():
    launcher = (_ROOT / "kasual.ps1").read_text(encoding="utf-8")
    passed_through = ", ".join(f"'{command}'" for command in ("--version", *REMOTE_COMMANDS))
    assert f"@({passed_through})" in launcher


def test_the_entry_point_prints_the_version_and_exits():
    result = subprocess.run([sys.executable, "src/windows_main.py", "--version"], cwd=_ROOT,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0
    assert result.stdout.startswith("Kasual Desktop ")
