"""Whole-screen captures without the pointer, by whatever this desktop offers a test for them."""

import shutil
import subprocess
from collections.abc import Callable

from PyQt6.QtDBus import QDBusConnection, QDBusMessage

Capture = Callable[[str], None]

_CINNAMON = ('org.cinnamon.Screenshot', '/org/cinnamon/Screenshot', 'org.cinnamon.Screenshot')
_GNOME_HELPER = ('org.consoledesktop.GnomeHelper', '/org/consoledesktop/GnomeHelper',
                 'org.consoledesktop.GnomeHelper')
_INTROSPECTABLE = 'org.freedesktop.DBus.Introspectable'


def _run(command: list[str]) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f'{command[0]} exited with {result.returncode}: '
                           f'{result.stderr.strip() or result.stdout.strip() or "no output"}')


def _spectacle(path: str) -> None:
    _run(['spectacle', '--background', '--nonotify', '--fullscreen', '--output', path])


def _grim(path: str) -> None:
    _run(['grim', path])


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
    from infrastructure.linux.compositor import Compositor, detect_compositor
    compositor = detect_compositor()
    if compositor is Compositor.KDE and shutil.which('spectacle'):
        return _spectacle
    if compositor in (Compositor.SWAY, Compositor.HYPRLAND) and shutil.which('grim'):
        return _grim
    if compositor is Compositor.CINNAMON and _offers(_CINNAMON, 'Screenshot'):
        return _cinnamon
    if compositor is Compositor.GNOME and _offers(_GNOME_HELPER, 'Screenshot'):
        return _gnome
    return None
