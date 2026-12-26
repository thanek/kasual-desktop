"""Overlays on GNOME: frameless windows the Kasual Helper extension sizes, stacks and focuses,
known to it by their titles."""

from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard, Layer
from infrastructure.gnome import helper
from infrastructure.linux.wayland.overlay_surfaces import OrdinaryOverlays


class GnomeOverlays(OrdinaryOverlays):
    def lift(self, widget: QWidget, layer: Layer, anchors: Anchor,
             exclusive_zone: int, keyboard: Keyboard) -> None:
        # Asking for the screen here would take it from the app underneath.
        if helper.helper_present():
            helper.set_surface_role(widget.windowTitle(), layer, anchors, keyboard)

    def take_keyboard(self, widget: QWidget) -> None:
        helper.activate_surface(widget.windowTitle())
