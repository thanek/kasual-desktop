"""Pad frames read straight off the controller on Windows, where every app sees it."""

from __future__ import annotations

import threading
from collections.abc import Callable

import pygame
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QWidget

from kasual_kit.pad_controls import PadFamily
from kasual_kit.pad_frame import PadAnalog, PadFrame
from kasual_kit.pygame_layout import PYGAME_BUTTONS, PYGAME_STICKS, PYGAME_TRIGGERS, family_from_name

_POLLS_PER_SECOND = 60
_UNNOTICEABLE_MOTION = 0.01
_DPAD_HAT = 0

pygame.init()
pygame.joystick.init()
pygame.display.init()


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
        threading.Thread(target=self._poll, daemon=True, name="pygame-pad").start()

    def _deliver_family(self, family: PadFamily) -> None:
        for handler in self._family_handlers:
            handler(family)

    def _deliver(self, frame: PadFrame) -> None:
        for handler in self._handlers:
            handler(frame)

    def _poll(self) -> None:
        clock = pygame.time.Clock()
        joystick = None
        buttons: dict[int, bool] = {}
        analogs: dict[PadAnalog, float] = {}
        while True:
            clock.tick(_POLLS_PER_SECOND)
            pygame.event.pump()
            if joystick is None:
                joystick = _first_joystick()
                if joystick is not None:
                    self._family_hop.emit(family_from_name(joystick.get_name()))
                continue
            if not self._window.isActiveWindow():
                continue
            frame = PadFrame()
            _read_buttons(joystick, buttons, frame)
            _read_analogs(joystick, analogs, frame)
            if frame:
                self._frame_hop.emit(frame)


def _first_joystick():
    if pygame.joystick.get_count() == 0:
        return None
    joystick = pygame.joystick.Joystick(0)
    joystick.init()
    return joystick


def _read_buttons(joystick, held: dict[int, bool], frame: PadFrame) -> None:
    for index, button in PYGAME_BUTTONS.items():
        if index >= joystick.get_numbuttons():
            continue
        pressed = bool(joystick.get_button(index))
        if pressed != held.get(index, False):
            (frame.pressed if pressed else frame.released).append(button)
        held[index] = pressed


def _read_analogs(joystick, last: dict[PadAnalog, float], frame: PadFrame) -> None:
    readings: dict[PadAnalog, float] = {}
    for index, analog in PYGAME_STICKS.items():
        if index < joystick.get_numaxes():
            readings[analog] = joystick.get_axis(index)
    for index, analog in PYGAME_TRIGGERS.items():
        if index < joystick.get_numaxes():
            readings[analog] = max(0.0, joystick.get_axis(index))
    if joystick.get_numhats() > _DPAD_HAT:
        x, y_up = joystick.get_hat(_DPAD_HAT)
        readings[PadAnalog.DPAD_X] = float(x)
        readings[PadAnalog.DPAD_Y] = float(-y_up)
    for analog, value in readings.items():
        if abs(value - last.get(analog, 0.0)) > _UNNOTICEABLE_MOTION:
            frame.analogs[analog] = value
            last[analog] = value
