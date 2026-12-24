"""Wins back the keyboard that cosmic-comp leaves with nobody."""

from __future__ import annotations

import logging

from collections.abc import Callable

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtGui import QGuiApplication

from infrastructure.common.qt.ui.layer_shell import Keyboard, Layer
from infrastructure.common.qt.ui.target_screen import target_screen
from infrastructure.cosmic.wm import protocol
from infrastructure.linux.wayland import wire
from infrastructure.linux.wayland.client import WaylandClient, WaylandError
from infrastructure.linux.wayland.layer_shell import has_given_up_the_keyboard

logger = logging.getLogger(__name__)

COMPOSITOR = "wl_compositor"
LAYER_SHELL = "zwlr_layer_shell_v1"
LAYER_SHELL_VERSION = 4

COMPOSITOR_CREATE_SURFACE = 0
SURFACE_DESTROY = 0
SURFACE_COMMIT = 6
LAYER_SHELL_GET_LAYER_SURFACE = 0
LAYER_SURFACE_SET_SIZE = 0
LAYER_SURFACE_SET_KEYBOARD_INTERACTIVITY = 4
LAYER_SURFACE_DESTROY = 7

_ANY_OUTPUT = 0
_NAMESPACE = "kasual-desktop-keyboard"

_INTERACTIVITY_COMMITTED_MS = 300
_ATTEMPTS = 5


class CosmicKeyboardRecovery(QObject):
    def __init__(self, make_compositor_refocus: Callable[[], None],
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._make_compositor_refocus = make_compositor_refocus
        self._attempts_left = 0
        self._timer = QTimer(self)
        self._timer.setInterval(_INTERACTIVITY_COMMITTED_MS)
        self._timer.timeout.connect(self._recover)

    def start(self) -> None:
        self._attempts_left = _ATTEMPTS
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def _recover(self) -> None:
        if _kasual_desktop_has_the_keyboard() or not self._attempts_left:
            self.stop()
            return
        self._attempts_left -= 1
        logger.info("cosmic-comp left the keyboard with nobody — making it choose again")
        self._make_compositor_refocus()


def _kasual_desktop_has_the_keyboard() -> bool:
    return QGuiApplication.focusWindow() is not None


def ceded_surface_keeps_the_keyboard() -> bool:
    window = QGuiApplication.focusWindow()
    return window is not None and has_given_up_the_keyboard(window)


def focus_and_drop_a_bufferless_surface() -> None:
    # cosmic-comp's refresh_focus skips exclusive layers while nothing is focused and no
    # window is open; losing a focused surface is what makes it look at them again.
    try:
        client = WaylandClient()
    except (OSError, WaylandError) as exc:
        logger.warning("Cannot win the keyboard back: %s", exc)
        return
    try:
        _focus_then_destroy_a_surface(client)
    except WaylandError as exc:
        logger.warning("Cannot win the keyboard back: %s", exc)
    finally:
        client.close()


def _focus_then_destroy_a_surface(client: WaylandClient) -> None:
    compositor = client.bind(COMPOSITOR, 1)
    layer_shell = client.bind(LAYER_SHELL, LAYER_SHELL_VERSION)
    output = _output_of_kasual_desktop(client)

    surface = client.allocate_id()
    client.send(compositor, COMPOSITOR_CREATE_SURFACE, wire.new_id(surface))
    layer_surface = client.allocate_id()
    client.send(layer_shell, LAYER_SHELL_GET_LAYER_SURFACE,
                wire.new_id(layer_surface), wire.object_id(surface), wire.object_id(output),
                wire.uint(Layer.OVERLAY), wire.string(_NAMESPACE))
    client.send(layer_surface, LAYER_SURFACE_SET_SIZE, wire.uint(1), wire.uint(1))
    client.send(layer_surface, LAYER_SURFACE_SET_KEYBOARD_INTERACTIVITY,
                wire.uint(Keyboard.ON_DEMAND))
    client.send(surface, SURFACE_COMMIT)
    client.roundtrip()

    client.send(layer_surface, LAYER_SURFACE_DESTROY)
    client.send(surface, SURFACE_DESTROY)
    client.roundtrip()


def _output_of_kasual_desktop(client: WaylandClient) -> int:
    screen = target_screen()
    if screen is None:
        return _ANY_OUTPUT
    names: dict[int, str] = {}

    def remember_name(output: int):
        def on_event(opcode: int, reader: wire.Reader) -> None:
            if opcode == protocol.OUTPUT_EVENT_NAME:
                names[output] = reader.string()
        return on_event

    client.bind_all(protocol.OUTPUT, protocol.OUTPUT_VERSION, remember_name)
    client.roundtrip()
    return next((output for output, name in names.items() if name == screen.name()),
                _ANY_OUTPUT)
