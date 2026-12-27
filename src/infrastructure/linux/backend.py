"""What Kasual Desktop needs from a compositor: the adapters and traits any Wayland session
gets by default, overridden by the compositors that offer more or behave differently.

The restart curtain loads a backend too and must be up at once, so nothing here may pull in
the Desktop's own widgets."""

from __future__ import annotations

import importlib
import logging

from collections.abc import Callable
from typing import TYPE_CHECKING

from PyQt6.QtCore import QCoreApplication
from PyQt6.QtGui import QGuiApplication

from domain.catalog.window import Window
from domain.display.display import DisplayPlacement, PrimaryDisplay
from domain.display.relaunch import AnnouncedRelaunch
from domain.input.pointer_hiding import PointerHiding, UncontrolledPointer
from domain.lifecycle.window_manager import WindowManager
from domain.notifications.popups import NotificationPopups, UncontrolledPopups
from domain.shell.wallpaper import SystemWallpaper
from infrastructure.common.qt.ui.glass import Backdrop, NoBackdrop
from infrastructure.common.qt.ui.screen_placement import (
    RelaunchingPlacement, RemappingPlacement, RepositioningPlacement,
)
from infrastructure.common.qt.ui.system_theme import Family
from infrastructure.common.qt.ui.theme import Glass
from infrastructure.common.qt.ui.top_surface import OverlaySurfaces
from infrastructure.linux import autostart
from infrastructure.linux.compositor import Compositor
from infrastructure.common.display.screensaver import ScreenSaverWaker
from infrastructure.linux.display.screensaver import simulate_freedesktop_activity
from infrastructure.linux.display.wallpaper import PcmanfmWallpaper
from infrastructure.linux.wayland import layer_shell
from infrastructure.linux.wayland.overlay_surfaces import LayerShellOverlays, OrdinaryOverlays
from infrastructure.linux.wayland.surface import (
    KeyboardNeverLost, KeyboardRecovery, LayerShellSurface,
)
from infrastructure.wlroots.wm import foreign_toplevel

if TYPE_CHECKING:
    from infrastructure.common.qt.desktop.surface import DesktopSurface
    from infrastructure.common.qt.ui.tray import TrayIconFor

logger = logging.getLogger(__name__)

_BACKENDS = {
    Compositor.KDE: ("infrastructure.kde.backend", "KdeBackend"),
    Compositor.GNOME: ("infrastructure.gnome.backend", "GnomeBackend"),
    Compositor.CINNAMON: ("infrastructure.cinnamon.backend", "CinnamonBackend"),
    Compositor.COSMIC: ("infrastructure.cosmic.backend", "CosmicBackend"),
    Compositor.SWAY: ("infrastructure.wlroots.backend", "SwayBackend"),
    Compositor.HYPRLAND: ("infrastructure.wlroots.backend", "HyprlandBackend"),
    Compositor.LABWC: ("infrastructure.wlroots.backend", "LabwcBackend"),
    Compositor.WAYFIRE: ("infrastructure.wlroots.backend", "WayfireBackend"),
}


class NullWindowManager(WindowManager):
    """Keeps the app running, without window switching, where no supported backend exists."""

    def cached_windows(self) -> list[Window]:
        return []

    def on_windows_updated(
        self, handler: Callable[[list[Window]], None]
    ) -> Callable[[], None]:
        return lambda: None


class CompositorBackend:
    speaks_layer_shell = True
    layer_surfaces_stay_mapped = False
    desktop_sinks_to_cede = False
    keyboard_in_front = layer_shell.Keyboard.ON_DEMAND
    look_family = Family.ADWAITA

    def layer_shell_available(self) -> bool:
        """Two independent things must hold, and both have bitten: the compositor has to
        implement the protocol, and the LayerShellQt binding for this Qt has to be
        installed. Naming the integration when it cannot load leaves every window
        unmapped."""
        return self.speaks_layer_shell and layer_shell.is_available(
            with_sizing=self.layer_surfaces_stay_mapped)

    def window_manager(self) -> WindowManager:
        window_manager = foreign_toplevel.build()
        if window_manager is not None:
            return window_manager
        logger.warning("No window-manager backend for this compositor; window switching disabled")
        return NullWindowManager()

    def system_wallpaper(self) -> SystemWallpaper:
        return PcmanfmWallpaper()

    def screensaver_waker(self) -> ScreenSaverWaker:
        return ScreenSaverWaker(simulate_freedesktop_activity)

    def tray_icon_source(self) -> TrayIconFor:
        from infrastructure.common.qt.ui.tray import glyph_icon
        return glyph_icon

    def desktop_surface(self) -> DesktopSurface:
        return LayerShellSurface(
            cede_to_bottom=self.desktop_sinks_to_cede,
            keyboard_in_front=self.keyboard_in_front,
            keyboard_recovery=self._keyboard_recovery(),
        )

    def _keyboard_recovery(self) -> KeyboardRecovery:
        return KeyboardNeverLost()

    def overlay_surfaces(self) -> OverlaySurfaces:
        if not _on_wayland():
            return OverlaySurfaces()
        if self.layer_shell_available():
            return LayerShellOverlays(stay_mapped=self.layer_surfaces_stay_mapped)
        return OrdinaryOverlays()

    def display_placement(self, relaunch: AnnouncedRelaunch) -> DisplayPlacement:
        if not (_on_wayland() and self.layer_shell_available()):
            return RepositioningPlacement()
        if self.layer_surfaces_stay_mapped:
            return RelaunchingPlacement(relaunch)
        return RemappingPlacement()

    def primary_display(self) -> PrimaryDisplay | None:
        return None

    def let_launched_windows_follow_kasual(
        self, window_manager: WindowManager, paused: Callable[[], bool], owner: QCoreApplication,
    ) -> None:
        pass

    def notification_popups(self) -> NotificationPopups:
        return UncontrolledPopups()

    def pointer_hiding(self) -> PointerHiding:
        return UncontrolledPointer()

    def backdrop(self, look: Glass) -> Backdrop:
        return NoBackdrop()

    def autostart(self, launcher: str) -> autostart.XdgAutostart | None:
        entry = autostart.XdgAutostart(launcher)
        if entry.is_enabled() or self._session_runs_autostart_entries():
            return entry
        logger.info("This session runs no XDG autostart entries; autostart is not offered")
        return None

    def _session_runs_autostart_entries(self) -> bool:
        return autostart.systemd_runs_autostart_entries()


def _on_wayland() -> bool:
    return QGuiApplication.platformName() == "wayland"


def backend_for(compositor: Compositor) -> CompositorBackend:
    if compositor not in _BACKENDS:
        return CompositorBackend()
    module, backend = _BACKENDS[compositor]
    return getattr(importlib.import_module(module), backend)()
