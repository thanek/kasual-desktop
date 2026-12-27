"""NotificationPopups for Windows: ordinary toasts leave on their own whoever holds what, so
only the lasting ones are to be moved to the Action Center."""

import logging
import threading
import time
from collections.abc import Callable, Sequence
from typing import Protocol

from domain.notifications.popups import NotificationPopups
from infrastructure.windows.notifications.toasts import toast_windows

logger = logging.getLogger(__name__)

_NEXT_IN_LINE_COMES_WITHIN_S = 1.0
_GIVE_UP_AFTER_S = 15.0
_CHECK_EVERY_S = 0.1


class ToastsOnScreen(Protocol):
    def move_first_to_action_center(self) -> bool: ...


class WindowsNotificationPopups(NotificationPopups):
    def __init__(self, on_screen: Callable[[], Sequence[ToastsOnScreen]] = toast_windows) -> None:
        self._on_screen = on_screen
        self._dismissing = threading.Lock()

    def expire_without_keyboard_or_mouse(self) -> None:
        pass

    def wait_for_keyboard_or_mouse(self) -> None:
        pass

    def dismiss_all(self) -> None:
        threading.Thread(target=self._dismiss, daemon=True, name="notification-popups").start()

    def _dismiss(self) -> None:
        if not self._dismissing.acquire(blocking=False):
            return
        import comtypes
        comtypes.CoInitialize()
        try:
            self.dismiss_until_none_is_left()
        finally:
            comtypes.CoUninitialize()
            self._dismissing.release()

    def dismiss_until_none_is_left(self) -> None:
        give_up_at = time.monotonic() + _GIVE_UP_AFTER_S
        none_since = time.monotonic()
        dismissed_any = False
        while time.monotonic() < give_up_at:
            moved = [window.move_first_to_action_center() for window in self._on_screen()]
            if any(moved):
                dismissed_any = True
                none_since = time.monotonic()
            elif time.monotonic() - none_since > _NEXT_IN_LINE_COMES_WITHIN_S:
                break
            time.sleep(_CHECK_EVERY_S)
        if dismissed_any:
            logger.info("Moved the notification popups to the Action Center")
