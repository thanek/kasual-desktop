"""Whole-screen captures without the pointer, by whatever this desktop offers a test for them."""

import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtDBus import QDBusConnection, QDBusMessage

Capture = Callable[[str], None]

_REPO_ROOT = Path(__file__).resolve().parents[3]
_OFF_SCREEN_CORNER = (1.0, 1.0)
_POINTER_SETTLE_S = 0.3

_CINNAMON = ('org.cinnamon.Screenshot', '/org/cinnamon/Screenshot', 'org.cinnamon.Screenshot')
_GNOME_HELPER = ('org.consoledesktop.GnomeHelper', '/org/consoledesktop/GnomeHelper',
                 'org.consoledesktop.GnomeHelper')
_INTROSPECTABLE = 'org.freedesktop.DBus.Introspectable'


def _run(command: list[str]) -> None:
    result = subprocess.run(command, capture_output=True, text=True, cwd=_REPO_ROOT)
    if result.returncode != 0:
        raise RuntimeError(f'{command[0]} exited with {result.returncode}: '
                           f'{result.stderr.strip() or result.stdout.strip() or "no output"}')


def _spectacle(path: str) -> None:
    _run(['spectacle', '--background', '--nonotify', '--fullscreen', '--output', path])


def _grim(path: str) -> None:
    _run(['grim', path])


def _windows(path: str) -> None:
    _run([sys.executable, '-m', 'tests.behavioral.harness.sources.windows_screen', path])


def _call(service: str, path: str, interface: str, method: str, *args) -> QDBusMessage:
    message = QDBusMessage.createMethodCall(service, path, interface, method)
    message.setArguments(list(args))
    return QDBusConnection.sessionBus().call(message, timeout=10_000)


def _answered(reply: QDBusMessage) -> None:
    if reply.type() != QDBusMessage.MessageType.ReplyMessage:
        raise RuntimeError(reply.errorMessage())


def _cinnamon(path: str) -> None:
    _answered(_call(*_CINNAMON, 'Screenshot', False, path, False))


def _gnome(path: str) -> None:
    _answered(_call(*_GNOME_HELPER, 'Screenshot', path))


def _offers(target: tuple[str, str, str], method: str) -> bool:
    reply = _call(target[0], target[1], _INTROSPECTABLE, 'Introspect')
    return (reply.type() == QDBusMessage.MessageType.ReplyMessage
            and f'name="{method}"' in reply.arguments()[0])


def build_screen_capture() -> Capture | None:
    if sys.platform == 'win32':
        return _windows
    from infrastructure.linux.compositor import Compositor, detect_compositor
    compositor = detect_compositor()
    grim_desktops = (
        Compositor.SWAY, Compositor.HYPRLAND, Compositor.LABWC, Compositor.COSMIC)
    if compositor is Compositor.KDE and shutil.which('spectacle'):
        return _spectacle
    if compositor in grim_desktops and shutil.which('grim'):
        return _grim
    if compositor is Compositor.CINNAMON and _offers(_CINNAMON, 'Screenshot'):
        return _cinnamon
    if compositor is Compositor.GNOME and _offers(_GNOME_HELPER, 'Screenshot'):
        return _gnome
    return None


def park_the_pointer_if_captured() -> str | None:
    from infrastructure.linux.compositor import Compositor, detect_compositor
    if detect_compositor() is not Compositor.COSMIC:
        return None
    from tests.behavioral.harness.virtual_mouse import VirtualMouse
    mouse = VirtualMouse()
    try:
        mouse.place(*_OFF_SCREEN_CORNER)
        time.sleep(_POINTER_SETTLE_S)
    finally:
        mouse.close()
    return 'grim on COSMIC captures the pointer, so its arrow hangs off the screen'


def grim_cannot_capture_cosmic() -> str:
    from infrastructure.linux.compositor import Compositor, detect_compositor
    if detect_compositor() is not Compositor.COSMIC or not shutil.which('grim'):
        return ''
    with tempfile.TemporaryDirectory(dir=os.environ.get('XDG_RUNTIME_DIR')) as scratch:
        result = subprocess.run(['grim', os.path.join(scratch, 'trial.png')],
                                capture_output=True, text=True)
    if result.returncode == 0:
        return ''
    return (f'this grim cannot capture COSMIC ({result.stderr.strip()}): it needs '
            f'ext-image-copy-capture, grim 1.5 or later')
