from __future__ import annotations

import logging

from collections.abc import Callable
from typing import TYPE_CHECKING

from PyQt6.QtCore import QCoreApplication

from domain.lifecycle.window_manager import WindowManager
from domain.shell.wallpaper import SystemWallpaper
from infrastructure.common.qt.ui.glass import Backdrop, NoBackdrop
from infrastructure.common.qt.ui.system_theme import Family
from infrastructure.common.qt.ui.theme import Glass
from infrastructure.cosmic.display.wallpaper import CosmicSystemWallpaper
from infrastructure.cosmic.keyboard import (
    CosmicKeyboardRecovery, focus_and_drop_a_bufferless_surface,
)
from infrastructure.cosmic.wm.window_manager import CosmicWindowManager
from infrastructure.linux.backend import CompositorBackend, NullWindowManager
from infrastructure.linux.display import blur_behind
from infrastructure.linux.wayland.client import WaylandError
from infrastructure.linux.wayland.layer_shell import Keyboard
from infrastructure.linux.wayland.surface import KeyboardRecovery

if TYPE_CHECKING:
    from infrastructure.common.qt.ui.tray import TrayIconFor

logger = logging.getLogger(__name__)

_UNMAP_DROPS_THE_CONNECTION = True


class CosmicBackend(CompositorBackend):
    layer_surfaces_stay_mapped = _UNMAP_DROPS_THE_CONNECTION
    desktop_sinks_to_cede = _UNMAP_DROPS_THE_CONNECTION
    keyboard_in_front = Keyboard.EXCLUSIVE
    look_family = Family.COSMIC

    def window_manager(self) -> WindowManager:
        try:
            return CosmicWindowManager()
        except (OSError, WaylandError) as exc:
            logger.warning(
                "COSMIC session without the toplevel protocols (%s); "
                "window switching disabled", exc)
            return NullWindowManager()

    def system_wallpaper(self) -> SystemWallpaper:
        return CosmicSystemWallpaper()

    def tray_icon_source(self) -> TrayIconFor:
        from infrastructure.common.qt.ui.tray import themed_icon
        return themed_icon

    def let_launched_windows_follow_kasual(
        self, window_manager: WindowManager, paused: Callable[[], bool], owner: QCoreApplication,
    ) -> None:
        if isinstance(window_manager, CosmicWindowManager):
            window_manager.follow_kasual(paused=paused)

    def backdrop(self, look: Glass) -> Backdrop:
        return blur_behind.blur_behind_backdrop() or NoBackdrop()

    def _keyboard_recovery(self) -> KeyboardRecovery:
        return CosmicKeyboardRecovery(focus_and_drop_a_bufferless_surface)

    def _session_runs_autostart_entries(self) -> bool:
        return True
