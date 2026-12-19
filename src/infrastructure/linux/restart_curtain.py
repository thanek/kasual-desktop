"""Holds the wallpaper over the screen across a restart in place: a process of its own draws it before the restart, and the restarted Kasual Desktop lets it go once it is drawn."""

import logging
import os
import select
import subprocess
import sys
import threading
from collections.abc import Callable, MutableMapping
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.first_paint import after_first_paint
from infrastructure.common.qt.ui.wallpaper_snapshot import runtime_folder
from kasual_kit.screen import KASUAL_SCREEN_ENV

logger = logging.getLogger(__name__)

_HELD_CURTAIN = "KD_RESTART_CURTAIN"
_ANNOUNCEMENT = b"shown"
_PICTURE_FILE = "kasual-desktop-restart-curtain.png"
_LIFT_AFTER_FIRST_PAINT_MS = 100
_LIFT_AT_THE_LATEST_MS = 3000


@dataclass(frozen=True)
class StillFrame:
    picture: QPixmap
    screen_name: str


@dataclass(frozen=True)
class _HeldCurtain:
    let_go_fd: int
    pid: int


def curtain_fd_held_in(environment: MutableMapping[str, str]) -> int | None:
    held = _held_in(environment)
    return held.let_go_fd if held is not None else None


def _held_in(environment: MutableMapping[str, str]) -> _HeldCurtain | None:
    fd, _, pid = environment.get(_HELD_CURTAIN, "").partition(":")
    if not (fd.isdigit() and pid.isdigit()):
        return None
    return _HeldCurtain(int(fd), int(pid))


class RestartCurtain:
    def __init__(self, entry: Path, *,
                 environment: MutableMapping[str, str] = os.environ,
                 shown_within_s: float = 2.0,
                 picture_folder: Callable[[], Path] = runtime_folder) -> None:
        self._entry = entry
        self._environment = environment
        self._shown_within_s = shown_within_s
        self._picture_folder = picture_folder
        self._still_frame: Callable[[], StillFrame | None] = lambda: None
        self._held = _held_in(environment)
        environment.pop(_HELD_CURTAIN, None)

    def draw_from(self, still_frame: Callable[[], StillFrame | None]) -> None:
        self._still_frame = still_frame

    def draw(self) -> None:
        frame = self._still_frame()
        if frame is None:
            return
        picture = self._picture_folder() / _PICTURE_FILE
        if not frame.picture.save(str(picture)):
            logger.warning("Restart curtain not drawn: the wallpaper was not saved to %s", picture)
            return
        let_go_read, let_go_write = os.pipe()
        try:
            curtain = subprocess.Popen(
                [sys.executable, str(self._entry), str(picture)],
                stdin=let_go_read, stdout=subprocess.PIPE, env=self._curtain_environment(frame))
        except OSError as error:
            logger.warning("Restart curtain not drawn: %s", error)
            os.close(let_go_write)
            return
        finally:
            os.close(let_go_read)
        if not _announces_shown(curtain.stdout, self._shown_within_s):
            logger.warning("Restart curtain not on the screen in time; restarting without it")
            os.close(let_go_write)
            return
        self._environment[_HELD_CURTAIN] = f"{let_go_write}:{curtain.pid}"

    def _curtain_environment(self, frame: StillFrame) -> dict[str, str]:
        environment = dict(self._environment)
        environment.pop(_HELD_CURTAIN, None)
        environment[KASUAL_SCREEN_ENV] = frame.screen_name
        return environment

    def lift_once_drawn(self, widget: QWidget) -> None:
        if self._held is None:
            return
        if not widget.isVisible():
            self._lift()
            return
        after_first_paint(widget, lambda: QTimer.singleShot(_LIFT_AFTER_FIRST_PAINT_MS, self._lift))
        QTimer.singleShot(_LIFT_AT_THE_LATEST_MS, self._lift)

    def _lift(self) -> None:
        held, self._held = self._held, None
        if held is None:
            return
        os.close(held.let_go_fd)
        threading.Thread(target=_reap, args=(held.pid,), daemon=True).start()


def _announces_shown(stream, within_s: float) -> bool:
    readable, _, _ = select.select([stream], [], [], within_s)
    return bool(readable) and stream.readline().strip() == _ANNOUNCEMENT


def _reap(pid: int) -> None:
    try:
        os.waitpid(pid, 0)
    except ChildProcessError:
        pass
