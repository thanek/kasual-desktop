from __future__ import annotations

import os
import shutil
import tempfile
import time
from collections.abc import Callable
from typing import Protocol

from PyQt6.QtCore import QRect
from PyQt6.QtGui import QImage

from tests.behavioral.harness import progress, timeouts
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.virtual_mouse import VirtualMouse

WHERE_THE_POINTER_STANDS = (0.5, 0.5)

_AROUND_THE_POINTER = (-0.02, -0.02, 0.06, 0.08)
_CONTENT_SETTLE_ATTEMPTS = 3


class PointerSource(Protocol):
    def is_available(self) -> bool: ...
    def state(self) -> str: ...
    def capture(self, path: str, with_pointer: bool) -> None: ...


def build_pointer_source() -> PointerSource | None:
    from infrastructure.linux.compositor import Compositor, detect_compositor
    if detect_compositor() is not Compositor.KDE:
        return None
    from tests.behavioral.harness.sources.kde_pointer import SpectaclePointerSource
    return SpectaclePointerSource()


def _around_the_pointer(image: QImage) -> QImage:
    x, y = WHERE_THE_POINTER_STANDS
    left, top, width, height = _AROUND_THE_POINTER
    return image.copy(QRect(
        round((x + left) * image.width()), round((y + top) * image.height()),
        round(width * image.width()), round(height * image.height())))


class PointerWatch:
    def __init__(self, source: PointerSource, artifacts: str) -> None:
        self._source = source
        self._artifacts = artifacts
        self._captures = tempfile.mkdtemp(prefix='kd-pointer-')
        self.history: list[dict] = []

    def desktop_state(self) -> str:
        return self._source.state()

    def discard(self) -> None:
        shutil.rmtree(self._captures, ignore_errors=True)

    def keep_last_captures(self, label: str) -> str:
        kept = os.path.join(self._artifacts, f'pointer-{label}-{time.strftime("%Y%m%d-%H%M%S")}')
        shutil.copytree(self._captures, kept)
        return kept

    def drawn(self) -> bool | None:
        for _ in range(_CONTENT_SETTLE_ATTEMPTS):
            before = self._crop('before', with_pointer=False)
            pointer = self._crop('pointer', with_pointer=True)
            after = self._crop('after', with_pointer=False)
            if before == after:
                verdict = pointer != before
                self.history.append({'at': time.time(), 'drawn': verdict})
                return verdict
        self.history.append({'at': time.time(), 'drawn': None})
        return None

    def _crop(self, name: str, with_pointer: bool) -> QImage:
        path = os.path.join(self._captures, f'{name}.png')
        self._source.capture(path, with_pointer)
        return _around_the_pointer(QImage(path))


def _wait_for(watch: PointerWatch, drawn: bool, timeout_s: float, description: str) -> bool | None:
    deadline = time.monotonic() + timeout_s
    seen: bool | None = None
    with progress.waiting(description, timeout_s) as bar:
        while time.monotonic() < deadline:
            seen = watch.drawn()
            if seen is drawn:
                return seen
            bar.tick()
    return seen


def _fail(watch: PointerWatch, what: str, seen: bool | None, label: str, hint: str) -> None:
    kept = watch.keep_last_captures(label)
    detail = 'the screen kept changing around the pointer' if seen is None else hint
    report(what, 'FAIL', f'{detail}; {watch.desktop_state()}; captures: {kept}')


def expect_drawn_while_moving(watch: PointerWatch, mouse: VirtualMouse, when: str) -> bool:
    what = f'the pointer is drawn while the mouse moves {when}'
    mouse.start_jiggling()
    try:
        seen = _wait_for(watch, True, timeouts.POINTER_SHOWS, f'the pointer {when}')
    finally:
        mouse.stop_jiggling()
    if seen is True:
        report(what, 'PASS')
        return True
    _fail(watch, what, seen, 'not-drawn', 'not on the capture')
    return False


def expect_hidden_once_idle(watch: PointerWatch, where: str) -> None:
    what = f'the pointer hides once the mouse rests {where}'
    started = time.monotonic()
    seen = _wait_for(watch, False, timeouts.POINTER_HIDES, 'the resting pointer to hide')
    if seen is False:
        report(what, 'PASS', f'after {time.monotonic() - started:.1f}s')
        return
    _fail(watch, what, seen, 'not-hidden',
          f'still drawn after {timeouts.POINTER_HIDES:.0f}s — or the mouse was touched')


def expect_the_capture_sees_the_pointer(watch: PointerWatch, mouse: VirtualMouse, where: str) -> None:
    if not expect_drawn_while_moving(watch, mouse, f'{where}, before anything hides it'):
        raise ScenarioAborted('a capture that never shows the pointer proves nothing about hiding it')
