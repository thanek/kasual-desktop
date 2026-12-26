from domain.input.pointer_hiding import PointerHiding
from domain.lifecycle.window_manager import WindowManager
from domain.notifications.popups import NotificationPopups
from domain.shell.wallpaper import SystemWallpaper
from infrastructure.common.qt.ui.glass import Backdrop
from infrastructure.common.qt.ui.theme import Glass
from infrastructure.linux import autostart
from infrastructure.linux.backend import CompositorBackend
from infrastructure.linux.notifications.popups import FreedesktopNotificationPopups
from infrastructure.linux.wayland.layer_shell import Keyboard
from infrastructure.wlroots.display.glass import (
    LayerRuleBackdrop, blur_on_hyprland, blur_on_swayfx,
)
from infrastructure.wlroots.display.wallpaper import (
    HyprlandWallpaper, SwayWallpaper, WayfireWallpaper,
)
from infrastructure.wlroots.input.hyprland_pointer_hiding import HyprlandPointerHiding
from infrastructure.wlroots.input.sway_pointer_hiding import SwayPointerHiding
from infrastructure.wlroots.wm.hyprland import HyprlandWindowManager
from infrastructure.wlroots.wm.sway import SwayWindowManager

_LAYER_TOP_IS_ABOVE_EVERY_WINDOW = True
_DAEMONS_KEEP_ORDINARY_POPUPS_OPEN_PAST_S = 5.0


class WlrootsBackend(CompositorBackend):
    desktop_sinks_to_cede = _LAYER_TOP_IS_ABOVE_EVERY_WINDOW

    def notification_popups(self) -> NotificationPopups:
        return FreedesktopNotificationPopups(
            closes_ordinary_after_s=_DAEMONS_KEEP_ORDINARY_POPUPS_OPEN_PAST_S)


class SwayBackend(WlrootsBackend):
    keyboard_in_front = Keyboard.EXCLUSIVE

    def window_manager(self) -> WindowManager:
        return SwayWindowManager()

    def system_wallpaper(self) -> SystemWallpaper:
        return SwayWallpaper()

    def pointer_hiding(self) -> PointerHiding:
        return SwayPointerHiding()

    def backdrop(self, look: Glass) -> Backdrop:
        return LayerRuleBackdrop() if blur_on_swayfx() else super().backdrop(look)


class HyprlandBackend(WlrootsBackend):
    def window_manager(self) -> WindowManager:
        return HyprlandWindowManager()

    def system_wallpaper(self) -> SystemWallpaper:
        return HyprlandWallpaper()

    def pointer_hiding(self) -> PointerHiding:
        return HyprlandPointerHiding()

    def backdrop(self, look: Glass) -> Backdrop:
        blur_on_hyprland()
        return LayerRuleBackdrop()


class _RaspberryPiOsBackend(WlrootsBackend):
    def _session_runs_autostart_entries(self) -> bool:
        return (autostart.lxsession_runs_autostart_entries()
                or super()._session_runs_autostart_entries())


class LabwcBackend(_RaspberryPiOsBackend):
    keyboard_in_front = Keyboard.EXCLUSIVE


class WayfireBackend(_RaspberryPiOsBackend):
    def system_wallpaper(self) -> SystemWallpaper:
        return WayfireWallpaper()
