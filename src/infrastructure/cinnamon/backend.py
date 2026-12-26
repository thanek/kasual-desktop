import logging

from domain.input.pointer_hiding import PointerHiding
from domain.lifecycle.window_manager import WindowManager
from domain.notifications.popups import NotificationPopups
from domain.shell.wallpaper import SystemWallpaper
from infrastructure.cinnamon import extension
from infrastructure.cinnamon.display.wallpaper import CinnamonSystemWallpaper
from infrastructure.cinnamon.wm.window_manager import CinnamonWindowManager
from infrastructure.linux.backend import CompositorBackend, NullWindowManager
from infrastructure.linux.input.extension_pointer_hiding import ExtensionPointerHiding
from infrastructure.linux.notifications.popups import FreedesktopNotificationPopups
from infrastructure.linux.wayland.layer_shell import Keyboard

logger = logging.getLogger(__name__)

_LAYER_ROLE_IS_NEVER_GIVEN_TWICE = True


class CinnamonBackend(CompositorBackend):
    layer_surfaces_stay_mapped = _LAYER_ROLE_IS_NEVER_GIVEN_TWICE
    keyboard_in_front = Keyboard.EXCLUSIVE

    def window_manager(self) -> WindowManager:
        if extension.ensure_helper_running():
            return CinnamonWindowManager()
        logger.warning(
            "Cinnamon session without the Kasual Helper extension; window switching disabled")
        return NullWindowManager()

    def system_wallpaper(self) -> SystemWallpaper:
        return CinnamonSystemWallpaper()

    def notification_popups(self) -> NotificationPopups:
        return FreedesktopNotificationPopups()

    def pointer_hiding(self) -> PointerHiding:
        return ExtensionPointerHiding()

    def _session_runs_autostart_entries(self) -> bool:
        return True
