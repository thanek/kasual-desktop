"""Pad frames read straight off the controller on Windows, where every app sees it."""

from __future__ import annotations

import threading
from collections.abc import Callable

import pygame
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QWidget

from kasual_kit.pad_controls import PadFamily
from kasual_kit.pad_frame import PadFrame
from kasual_kit.pygame_pad import PygamePad

_POLLS_PER_SECOND = 60


class PygamePadSource(QObject):
    _frame_hop = pyqtSignal(object)
    _family_hop = pyqtSignal(object)

    def __init__(self, window: QWidget) -> None:
        super().__init__(window)
        self._window = window
        self._handlers: list[Callable[[PadFrame], None]] = []
        self._family_handlers: list[Callable[[PadFamily], None]] = []
        self._frame_hop.connect(self._deliver)
        self._family_hop.connect(self._deliver_family)

    def on_frame(self, handler: Callable[[PadFrame], None]) -> None:
        self._handlers.append(handler)

    def on_family(self, handler: Callable[[PadFamily], None]) -> None:
        self._family_handlers.append(handler)

    def on_kasual_desktop_in_front(self, handler: Callable[[bool], None]) -> None:
        pass

    def start(self) -> None:
        pad = PygamePad(on_connected=self._family_hop.emit, on_frame=self._take)
        threading.Thread(target=self._poll, args=(pad,), daemon=True, name="pygame-pad").start()

    def _deliver_family(self, family: PadFamily) -> None:
        for handler in self._family_handlers:
            handler(family)

    def _deliver(self, frame: PadFrame) -> None:
        for handler in self._handlers:
            handler(frame)

    @staticmethod
    def _poll(pad: PygamePad) -> None:
        clock = pygame.time.Clock()
        while True:
            clock.tick(_POLLS_PER_SECOND)
            pad.poll()

    def _take(self, frame: PadFrame) -> None:
        self._frame_hop.emit(frame if self._window.isActiveWindow() else _only_what_was_let_go(frame))


def _only_what_was_let_go(frame: PadFrame) -> PadFrame:
    return PadFrame(released=frame.released, analogs=dict.fromkeys(frame.analogs, 0.0))
