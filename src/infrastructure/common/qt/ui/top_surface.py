"""How overlays — top-level windows above the Desktop, ordinary windows and fullscreen apps —
get and leave that place. The composition root names the windowing system's way once."""

import math
from typing import Protocol

from PyQt6.QtGui import QScreen
from PyQt6.QtWidgets import QWidget

from .layer_shell import Anchor, Keyboard, Layer
from .target_screen import place_on_target_screen, target_screen
from .tv_scaling import kasual_desktop_scale_on

_TALLEST_DESKTOP_BAR = 32


class Parking(Protocol):
    """Off the screen without unmapping the surface."""

    def park(self) -> None: ...
    def unpark(self) -> None: ...


class OverlaySurfaces:
    """Ordinary top-level windows, as on X11 and offscreen.

    ``sized_by_compositor``: an anchored overlay gets its geometry before it maps;
    elsewhere it must size itself, or it never appears at all.

    ``fullscreen_loses_translucency``: a compositor may put a fullscreen window on the
    scanout plane with nothing behind it to blend — Mutter blends it onto black — so a
    dimming backdrop would hide the screen instead of shading it.

    ``clicks_fall_through_clear_areas``: a click on a fully transparent pixel goes to the
    window below, so an undimmed backdrop would not keep the pointer off the Desktop.

    ``unmap_waits_for_frame_callback``: see :mod:`.surface_hiding`.
    """

    sized_by_compositor = False
    fullscreen_loses_translucency = False
    unmap_waits_for_frame_callback = False
    pad_follows_focus = False
    clicks_fall_through_clear_areas = False

    def lift(self, widget: QWidget, layer: Layer, anchors: Anchor,
             exclusive_zone: int, keyboard: Keyboard) -> None:
        pass

    def take_keyboard(self, widget: QWidget) -> None:
        widget.activateWindow()

    def give_up_keyboard(self, widget: QWidget) -> None:
        pass

    def parking(self, widget: QWidget, anchors: Anchor) -> Parking | None:
        return None


_surfaces = OverlaySurfaces()


def use(surfaces: OverlaySurfaces) -> None:
    global _surfaces
    _surfaces = surfaces


def in_use() -> OverlaySurfaces:
    return _surfaces


def home_chrome_edge_margin(screen: QScreen | None = None) -> int:
    scale = kasual_desktop_scale_on(screen or target_screen())
    return math.ceil(_TALLEST_DESKTOP_BAR / scale)


def promote_overlay_surface(
    widget: QWidget,
    *,
    layer: Layer = Layer.OVERLAY,
    anchors: Anchor = Anchor.ALL,
    exclusive_zone: int = -1,
    keyboard: Keyboard = Keyboard.NONE,
) -> None:
    """Call before the widget is shown."""
    _surfaces.lift(widget, layer, anchors, exclusive_zone, keyboard)
    place_on_target_screen(widget)
