"""Mutter has no layer-shell and shows clients no window list; the Kasual Helper extension
stands in for both. It may be enabled while Kasual Desktop runs, so its presence is asked
anew for every adapter."""

from __future__ import annotations

import logging

from typing import TYPE_CHECKING

from domain.display.display import DisplayPlacement, PrimaryDisplay
from domain.display.relaunch import AnnouncedRelaunch
from domain.input.pointer_hiding import PointerHiding
from domain.lifecycle.window_manager import WindowManager
from domain.notifications.popups import NotificationPopups
from domain.shell.wallpaper import SystemWallpaper
from infrastructure.common.qt.ui.glass import Backdrop
from infrastructure.common.qt.ui.theme import Glass
from infrastructure.common.qt.ui.top_surface import OverlaySurfaces
from infrastructure.gnome import helper
from infrastructure.gnome.display.primary import GnomePrimaryDisplay
from infrastructure.gnome.display.wallpaper import GnomeSystemWallpaper
from infrastructure.gnome.notifications.popups import GnomeNotificationPopups
from infrastructure.gnome.qt.glass import GnomeBackdrop
from infrastructure.gnome.qt.overlay_surfaces import GnomeOverlays
from infrastructure.gnome.qt.placement import GnomePlacement
from infrastructure.gnome.qt.surface import GnomeSurface
from infrastructure.gnome.wm.window_manager import GnomeWindowManager
from infrastructure.linux.backend import CompositorBackend, NullWindowManager
from infrastructure.common.display.screensaver import ScreenSaverWaker
from infrastructure.linux.input.extension_pointer_hiding import ExtensionPointerHiding
from infrastructure.linux.wayland.overlay_surfaces import OrdinaryOverlays

if TYPE_CHECKING:
    from infrastructure.common.qt.desktop.surface import DesktopSurface

logger = logging.getLogger(__name__)


class GnomeBackend(CompositorBackend):
    speaks_layer_shell = False

    def window_manager(self) -> WindowManager:
        if helper.helper_present():
            return GnomeWindowManager()
        logger.warning(
            "GNOME session without the Kasual Helper extension; window switching disabled")
        return NullWindowManager()

    def system_wallpaper(self) -> SystemWallpaper:
        return GnomeSystemWallpaper()

    def screensaver_waker(self) -> ScreenSaverWaker:
        return ScreenSaverWaker(helper.simulate_user_activity)

    def desktop_surface(self) -> DesktopSurface:
        return GnomeSurface() if helper.helper_present() else super().desktop_surface()

    def overlay_surfaces(self) -> OverlaySurfaces:
        surfaces = super().overlay_surfaces()
        return GnomeOverlays() if isinstance(surfaces, OrdinaryOverlays) else surfaces

    def display_placement(self, relaunch: AnnouncedRelaunch) -> DisplayPlacement:
        return GnomePlacement()

    def primary_display(self) -> PrimaryDisplay | None:
        return GnomePrimaryDisplay() if helper.helper_present() else None

    def notification_popups(self) -> NotificationPopups:
        return GnomeNotificationPopups()

    def pointer_hiding(self) -> PointerHiding:
        return ExtensionPointerHiding()

    def backdrop(self, look: Glass) -> Backdrop:
        return GnomeBackdrop(look) if helper.helper_present() else super().backdrop(look)

    def _session_runs_autostart_entries(self) -> bool:
        return True
