"""PointerSource for wlroots compositors: the view around the pointer, captured by grim, against the same view with the pointer parked away."""

import shutil
import subprocess
import time
from collections.abc import Callable

from PyQt6.QtGui import QImage

from tests.behavioral.harness.sources.screen_captures import (
    WHERE_THE_POINTER_STANDS, ScreenCaptures,
)
from tests.behavioral.harness.virtual_mouse import VirtualMouse

_PARKED_AWAY = (0.97, 0.03)
_SETTLE_S = 0.5
_ATTEMPTS = 3


def _grim(path: str, with_pointer: bool) -> None:
    pointer = ['-c'] if with_pointer else []
    subprocess.run(['grim', *pointer, path], capture_output=True, check=True)


def hyprland_cursor_timeout() -> str:
    reply = subprocess.run(['hyprctl', 'getoption', 'cursor:inactive_timeout', '-j'],
                           capture_output=True, text=True)
    return f'Hyprland {reply.stdout.strip() or reply.stderr.strip()}'


def sway_hides_unseen() -> str:
    return 'Sway does not report whether it hides the pointer'


class GrimPointerSource:
    def __init__(self, describe: Callable[[], str]) -> None:
        self._describe = describe
        self._captures = ScreenCaptures(_grim)
        self._without_pointer: QImage | None = None

    def is_available(self) -> bool:
        return shutil.which('grim') is not None

    def state(self) -> str:
        return self._describe()

    def place(self, mouse: VirtualMouse) -> None:
        mouse.place(*_PARKED_AWAY)
        time.sleep(_SETTLE_S)
        self._without_pointer = self._settled_view('parked-away')
        mouse.place(*WHERE_THE_POINTER_STANDS)

    def drawn(self) -> bool | None:
        if self._without_pointer is None:
            return None
        for _ in range(_ATTEMPTS):
            first = self._captures.crop('pointer-1', with_pointer=True)
            second = self._captures.crop('pointer-2', with_pointer=True)
            if first == second:
                return first != self._without_pointer
            if first != self._without_pointer and second != self._without_pointer:
                return True
        return None

    def keep_evidence(self, kept: str) -> None:
        self._captures.keep_evidence(kept)

    def discard(self) -> None:
        self._captures.discard()

    def _settled_view(self, name: str) -> QImage | None:
        for _ in range(_ATTEMPTS):
            first = self._captures.crop(f'{name}-1', with_pointer=True)
            second = self._captures.crop(f'{name}-2', with_pointer=True)
            if first == second:
                return first
        return None
