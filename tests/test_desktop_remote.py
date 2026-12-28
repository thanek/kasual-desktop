"""kasual-desktop <command> reaches the running Kasual Desktop over the session bus."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="session bus remote is Linux-only")

from domain.shared.feedback import Cue
from session import greeted_show, minimize_if_visible, quit_once_answered

_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def bus():
    fake = MagicMock()
    fake.registerObject.return_value = True
    fake.registerService.return_value = True
    return fake


@pytest.fixture
def remote_for(qapp, bus):
    from infrastructure.linux.desktop_remote import DesktopRemote

    def build(**handlers):
        commands = ("show", "hide", "show_menu", "hide_menu", "toggle_menu", "quit")
        with patch("infrastructure.linux.desktop_remote.QDBusConnection.sessionBus",
                   return_value=bus):
            return DesktopRemote(**{command: handlers.get(command, MagicMock())
                                    for command in commands})
    return build


def test_publishes_the_desktop_object_under_the_kasual_desktop_name(remote_for, bus):
    from infrastructure.linux.desktop_remote import DESKTOP_PATH
    from kasual_kit.kasual_bus import SERVICE

    remote = remote_for()

    assert bus.registerObject.call_args.args[:2] == (DESKTOP_PATH, remote)
    bus.registerService.assert_called_once_with(SERVICE)


def test_show_and_hide_reach_their_handlers(remote_for):
    calls = []
    remote = remote_for(show=lambda: calls.append("show"), hide=lambda: calls.append("hide"))

    remote.Show()
    remote.Hide()

    assert calls == ["show", "hide"]


@pytest.mark.parametrize("method, handler", [
    ("ShowMenu", "show_menu"), ("HideMenu", "hide_menu"), ("ToggleMenu", "toggle_menu"),
    ("Quit", "quit"),
])
def test_each_method_reaches_its_handler(remote_for, method, handler):
    asked = MagicMock()

    getattr(remote_for(**{handler: asked}), method)()

    asked.assert_called_once_with()


def test_every_command_names_an_exported_method(remote_for):
    from infrastructure.common.remote_commands import REMOTE_COMMANDS

    meta = remote_for().metaObject()
    exported = {bytes(meta.method(i).name()).decode() for i in range(meta.methodCount())}

    assert set(REMOTE_COMMANDS.values()) <= exported


@pytest.mark.parametrize("launcher", ["kasual.sh", "packaging/kasual-desktop"])
def test_launchers_pass_every_command_through(launcher):
    from infrastructure.common.remote_commands import REMOTE_COMMANDS

    passed_through = f"--version|{'|'.join(REMOTE_COMMANDS)})"

    assert passed_through in (_ROOT / launcher).read_text()


def test_show_greets_like_the_tray_does():
    feedback, desktop = MagicMock(), MagicMock()

    greeted_show(feedback, desktop)()

    feedback.play.assert_called_once_with(Cue.START)
    desktop.show_desktop.assert_called_once_with()


@pytest.mark.parametrize("visible, minimized", [(True, True), (False, False)])
def test_hide_minimizes_only_a_desktop_on_screen(visible, minimized):
    desktop = MagicMock()
    desktop.is_visible.return_value = visible

    minimize_if_visible(desktop)()

    assert desktop.pause.called is minimized


def test_quit_leaves_time_to_answer_before_the_app_ends(qtbot):
    app = MagicMock()

    quit_once_answered(app)()

    app.quit.assert_not_called()
    qtbot.waitUntil(lambda: app.quit.called, timeout=1000)


@pytest.mark.parametrize("arguments, recognized", [
    (["show"], True), (["hide"], True), (["toggle-menu"], True), (["quit"], True), ([], False),
    (["--version"], False), (["show", "extra"], False),
])
def test_recognizes_only_a_lone_command(arguments, recognized):
    from infrastructure.common.remote_commands import is_remote_command

    assert is_remote_command(arguments) is recognized


def test_without_a_running_desktop_the_command_fails_and_says_so(tmp_path):
    environment = {key: value for key, value in os.environ.items()
                   if key not in ("WAYLAND_DISPLAY", "DISPLAY")}
    environment["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={tmp_path / 'no-bus'}"

    result = subprocess.run([sys.executable, "src/main.py", "show"], cwd=_ROOT, env=environment,
                            capture_output=True, text=True, timeout=30)

    assert result.returncode == 1
    assert "Kasual Desktop did not answer" in result.stderr
