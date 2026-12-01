import subprocess

from PyQt6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

from infrastructure.kde.input.pointer_hiding import HIDE_CURSOR_EFFECT
from tests.behavioral.harness.virtual_mouse import VirtualMouse
from tests.behavioral.harness.sources.screen_captures import (
    WHERE_THE_POINTER_STANDS, ScreenCaptures,
)


def _spectacle(path: str, with_pointer: bool) -> None:
    pointer = ['--pointer'] if with_pointer else []
    subprocess.run(
        ['spectacle', '--background', '--nonotify', '--fullscreen', *pointer, '--output', path],
        capture_output=True, check=True)


class SpectaclePointerSource:
    def __init__(self) -> None:
        self._captures = ScreenCaptures(_spectacle)

    def is_available(self) -> bool:
        return subprocess.run(['spectacle', '--version'], capture_output=True).returncode == 0

    def state(self) -> str:
        effects = QDBusInterface('org.kde.KWin', '/Effects', 'org.kde.kwin.Effects',
                                 QDBusConnection.sessionBus())
        reply = effects.call('isEffectLoaded', HIDE_CURSOR_EFFECT)
        if reply.type() != QDBusMessage.MessageType.ReplyMessage:
            return f'KWin did not say whether {HIDE_CURSOR_EFFECT} is loaded'
        loaded = 'loaded' if reply.arguments()[0] else 'NOT loaded'
        return f'KWin effect {HIDE_CURSOR_EFFECT} {loaded}'

    def place(self, mouse: VirtualMouse) -> None:
        mouse.place(*WHERE_THE_POINTER_STANDS)

    def drawn(self) -> bool | None:
        return self._captures.drawn()

    def keep_evidence(self, kept: str) -> None:
        self._captures.keep_evidence(kept)

    def discard(self) -> None:
        self._captures.discard()
