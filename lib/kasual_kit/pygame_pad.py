"""The controller in use, read through SDL, which knows how each model numbers its buttons."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable

_MAP_BUTTONS_BY_POSITION = {"SDL_GAMECONTROLLER_USE_BUTTON_LABELS": "0"}
os.environ.update(_MAP_BUTTONS_BY_POSITION)

import pygame
from pygame._sdl2 import controller

from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog, PadFrame
from kasual_kit.pygame_layout import (
    PYGAME_BUTTONS, PYGAME_DPAD_HAT, PYGAME_GUIDE, PYGAME_STICKS, PYGAME_TRIGGERS, family_from_name,
)

_BUTTONS: dict[int, PadButton] = {
    pygame.CONTROLLER_BUTTON_A:             PadButton.SOUTH,
    pygame.CONTROLLER_BUTTON_B:             PadButton.EAST,
    pygame.CONTROLLER_BUTTON_X:             PadButton.WEST,
    pygame.CONTROLLER_BUTTON_Y:             PadButton.NORTH,
    pygame.CONTROLLER_BUTTON_LEFTSHOULDER:  PadButton.TL,
    pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: PadButton.TR,
    pygame.CONTROLLER_BUTTON_BACK:          PadButton.SELECT,
    pygame.CONTROLLER_BUTTON_START:         PadButton.START,
    pygame.CONTROLLER_BUTTON_LEFTSTICK:     PadButton.THUMBL,
    pygame.CONTROLLER_BUTTON_RIGHTSTICK:    PadButton.THUMBR,
}

_DPAD: dict[int, tuple[PadAnalog, float]] = {
    pygame.CONTROLLER_BUTTON_DPAD_LEFT:  (PadAnalog.DPAD_X, -1.0),
    pygame.CONTROLLER_BUTTON_DPAD_RIGHT: (PadAnalog.DPAD_X, 1.0),
    pygame.CONTROLLER_BUTTON_DPAD_UP:    (PadAnalog.DPAD_Y, -1.0),
    pygame.CONTROLLER_BUTTON_DPAD_DOWN:  (PadAnalog.DPAD_Y, 1.0),
}

_AXES: dict[int, PadAnalog] = {
    pygame.CONTROLLER_AXIS_LEFTX:        PadAnalog.LEFT_X,
    pygame.CONTROLLER_AXIS_LEFTY:        PadAnalog.LEFT_Y,
    pygame.CONTROLLER_AXIS_RIGHTX:       PadAnalog.RIGHT_X,
    pygame.CONTROLLER_AXIS_RIGHTY:       PadAnalog.RIGHT_Y,
    pygame.CONTROLLER_AXIS_TRIGGERLEFT:  PadAnalog.LEFT_TRIGGER,
    pygame.CONTROLLER_AXIS_TRIGGERRIGHT: PadAnalog.RIGHT_TRIGGER,
}

_FULL_TILT = 32767
_DPAD_CENTERED = (0, 0)

logger = logging.getLogger(__name__)


class PygamePad:
    def __init__(
        self,
        *,
        on_connected: Callable[[PadFamily], None],
        on_frame: Callable[[PadFrame], None],
        on_disconnected: Callable[[], None] = lambda: None,
        on_guide: Callable[[bool], None] = lambda held: None,
    ) -> None:
        self._on_connected = on_connected
        self._on_disconnected = on_disconnected
        self._on_frame = on_frame
        self._on_guide = on_guide
        self._joystick = None
        self._controller = None
        self._hat = _DPAD_CENTERED
        _start_only_what_reads_the_pad()

    def poll(self) -> None:
        for event in pygame.event.get():
            if self._is_from_this_pad(event):
                self._take(event)
        if self._joystick is None and pygame.joystick.get_count() > 0:
            self._adopt_first()

    def _adopt_first(self) -> None:
        try:
            joystick = pygame.joystick.Joystick(0)
            mapped = controller.Controller(0) if controller.is_controller(0) else None
        except pygame.error as exc:
            logger.debug("The controller went away while being opened: %s", exc)
            return
        self._joystick, self._controller, self._hat = joystick, mapped, _DPAD_CENTERED
        self._on_connected(family_from_name(mapped.name if mapped else joystick.get_name()))

    def _is_from_this_pad(self, event: pygame.event.Event) -> bool:
        return self._joystick is not None \
            and getattr(event, "instance_id", None) == self._joystick.get_instance_id()

    def _take(self, event: pygame.event.Event) -> None:
        if event.type == pygame.JOYDEVICEREMOVED:
            self._joystick = self._controller = None
            self._on_disconnected()
        elif self._controller is not None:
            self._take_mapped(event)
        else:
            self._take_unmapped(event)

    def _take_mapped(self, event: pygame.event.Event) -> None:
        if event.type in (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP):
            self._take_mapped_button(event.button, event.type == pygame.CONTROLLERBUTTONDOWN)
        elif event.type == pygame.CONTROLLERAXISMOTION and event.axis in _AXES:
            self._on_frame(PadFrame(analogs={_AXES[event.axis]: max(-1.0, event.value / _FULL_TILT)}))

    def _take_mapped_button(self, button: int, pressed: bool) -> None:
        if button == pygame.CONTROLLER_BUTTON_GUIDE:
            self._on_guide(pressed)
        elif button in _DPAD:
            analog, tilt = _DPAD[button]
            self._on_frame(PadFrame(analogs={analog: tilt if pressed else 0.0}))
        elif button in _BUTTONS:
            self._on_frame(_button_frame(_BUTTONS[button], pressed))

    def _take_unmapped(self, event: pygame.event.Event) -> None:
        if event.type in (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP):
            self._take_unmapped_button(event.button, event.type == pygame.JOYBUTTONDOWN)
        elif event.type == pygame.JOYAXISMOTION and event.axis in PYGAME_STICKS:
            self._on_frame(PadFrame(analogs={PYGAME_STICKS[event.axis]: event.value}))
        elif event.type == pygame.JOYAXISMOTION and event.axis in PYGAME_TRIGGERS:
            self._on_frame(PadFrame(analogs={PYGAME_TRIGGERS[event.axis]: max(0.0, event.value)}))
        elif event.type == pygame.JOYHATMOTION and event.hat == PYGAME_DPAD_HAT:
            self._take_hat(event.value)

    def _take_hat(self, hat: tuple[int, int]) -> None:
        (x, y_up), (was_x, was_y_up) = hat, self._hat
        self._hat = hat
        if x != was_x:
            self._on_frame(PadFrame(analogs={PadAnalog.DPAD_X: float(x)}))
        if y_up != was_y_up:
            self._on_frame(PadFrame(analogs={PadAnalog.DPAD_Y: float(-y_up)}))

    def _take_unmapped_button(self, button: int, pressed: bool) -> None:
        if button == PYGAME_GUIDE:
            self._on_guide(pressed)
        elif button in PYGAME_BUTTONS:
            self._on_frame(_button_frame(PYGAME_BUTTONS[button], pressed))


def _start_only_what_reads_the_pad() -> None:
    pygame.display.init()
    pygame.display.set_allow_screensaver(True)
    pygame.joystick.init()
    controller.init()


def _button_frame(button: PadButton, pressed: bool) -> PadFrame:
    return PadFrame(pressed=[button]) if pressed else PadFrame(released=[button])
