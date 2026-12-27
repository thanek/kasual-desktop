from __future__ import annotations

import os
import sys
import time
from typing import Protocol

from tests.behavioral.harness import progress, timeouts
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.mice import VirtualMouse


_WRITABLE_BY_EVERY_TEST_ACCOUNT = 0o777


class PointerSource(Protocol):
    def is_available(self) -> bool: ...
    def state(self) -> str: ...
    def place(self, mouse: VirtualMouse) -> None: ...
    def drawn(self) -> bool | None: ...
    def keep_evidence(self, kept: str) -> None: ...
    def discard(self) -> None: ...


def build_pointer_source() -> PointerSource | None:
    if sys.platform == 'win32':
        from tests.behavioral.harness.sources.windows_pointer import DuplicatedPointerSource
        return DuplicatedPointerSource()
    from infrastructure.linux.compositor import Compositor, detect_compositor
    compositor = detect_compositor()
    if compositor is Compositor.KDE:
        from tests.behavioral.harness.sources.kde_pointer import SpectaclePointerSource
        return SpectaclePointerSource()
    if compositor is Compositor.GNOME:
        from tests.behavioral.harness.sources.gnome_pointer import GnomePointerSource
        return GnomePointerSource()
    if compositor is Compositor.CINNAMON:
        from tests.behavioral.harness.sources.cinnamon_pointer import CinnamonPointerSource
        return CinnamonPointerSource()
    if compositor is Compositor.SWAY:
        from tests.behavioral.harness.sources.grim_pointer import (
            GrimPointerSource, sway_hides_unseen,
        )
        return GrimPointerSource(sway_hides_unseen)
    if compositor is Compositor.HYPRLAND:
        from tests.behavioral.harness.sources.grim_pointer import (
            GrimPointerSource, hyprland_cursor_timeout,
        )
        return GrimPointerSource(hyprland_cursor_timeout)
    return None


class PointerWatch:
    def __init__(self, source: PointerSource, artifacts: str) -> None:
        self._source = source
        self._artifacts = artifacts
        self.history: list[dict] = []

    def place(self, mouse: VirtualMouse) -> None:
        self._source.place(mouse)

    def desktop_state(self) -> str:
        return self._source.state()

    def discard(self) -> None:
        self._source.discard()

    def keep_evidence(self, label: str) -> str:
        kept = os.path.join(self._artifacts, f'pointer-{label}-{time.strftime("%Y%m%d-%H%M%S")}')
        _make_writable_by_every_test_account(kept)
        self._source.keep_evidence(kept)
        return kept

    def drawn(self) -> bool | None:
        verdict = self._source.drawn()
        self.history.append({'at': time.time(), 'drawn': verdict})
        return verdict


def _make_writable_by_every_test_account(path: str) -> None:
    previous = os.umask(0)
    try:
        os.makedirs(path, mode=_WRITABLE_BY_EVERY_TEST_ACCOUNT)
    finally:
        os.umask(previous)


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
    kept = watch.keep_evidence(label)
    detail = 'the screen kept changing around the pointer' if seen is None else hint
    report(what, 'FAIL', f'{detail}; {watch.desktop_state()}; evidence: {kept}')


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


def expect_the_watch_sees_the_pointer(watch: PointerWatch, mouse: VirtualMouse, where: str) -> None:
    if not expect_drawn_while_moving(watch, mouse, f'{where}, before anything hides it'):
        raise ScenarioAborted('a watch that never sees the pointer proves nothing about hiding it')
