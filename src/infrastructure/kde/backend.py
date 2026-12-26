from collections.abc import Callable

from PyQt6.QtCore import QCoreApplication

from domain.input.pointer_hiding import PointerHiding
from domain.lifecycle.window_manager import WindowManager
from domain.notifications.popups import NotificationPopups
from domain.shell.wallpaper import SystemWallpaper
from infrastructure.common.qt.ui.glass import Backdrop, NoBackdrop
from infrastructure.common.qt.ui.system_theme import Family
from infrastructure.common.qt.ui.theme import Glass
from infrastructure.kde.display.follow_kasual import KdeWindowsFollowKasual
from infrastructure.kde.display.wallpaper import KdeSystemWallpaper
from infrastructure.kde.input.pointer_hiding import KwinPointerHiding
from infrastructure.kde.wm.window_manager import KWinWindowManager
from infrastructure.linux.backend import CompositorBackend
from infrastructure.linux.display import blur_behind
from infrastructure.linux.notifications.popups import FreedesktopNotificationPopups


class KdeBackend(CompositorBackend):
    look_family = Family.BREEZE

    def window_manager(self) -> WindowManager:
        return KWinWindowManager()

    def system_wallpaper(self) -> SystemWallpaper:
        return KdeSystemWallpaper()

    def let_launched_windows_follow_kasual(
        self, window_manager: WindowManager, paused: Callable[[], bool], owner: QCoreApplication,
    ) -> None:
        follow = KdeWindowsFollowKasual(paused=paused)
        follow.setParent(owner)
        follow.start()
        owner.aboutToQuit.connect(follow.stop)

    def notification_popups(self) -> NotificationPopups:
        return FreedesktopNotificationPopups()

    def pointer_hiding(self) -> PointerHiding:
        return KwinPointerHiding()

    def backdrop(self, look: Glass) -> Backdrop:
        return blur_behind.blur_behind_backdrop() or NoBackdrop()

    def _session_runs_autostart_entries(self) -> bool:
        return True
