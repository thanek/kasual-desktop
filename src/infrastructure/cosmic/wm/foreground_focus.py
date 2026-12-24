"""Gives focus back to the app in front, which cosmic-comp leaves on the ceding
Desktop surface while showing its panels over the app's unfocused fullscreen."""

from __future__ import annotations

import logging
import time

from collections.abc import Callable, Sequence

from infrastructure.cosmic.wm.toplevels import Toplevel

logger = logging.getLogger(__name__)

_HANDOVER_S = 3.0
_RETRY_S = 0.3
_ATTEMPTS = 5


class ForegroundFocus:
    def __init__(self, activate: Callable[[str], None],
                 recheck_later: Callable[[], None],
                 ceded_surface_keeps_the_keyboard: Callable[[], bool]) -> None:
        self._activate = activate
        self._recheck_later = recheck_later
        self._ceded_surface_keeps_the_keyboard = ceded_surface_keeps_the_keyboard
        self._in_handover = False
        self._menu_has_keyboard = False
        self._handed_over_at = 0.0
        self._last_focused: str | None = None
        self._asks = 0
        self._last_ask_at = 0.0

    def screen_given_to_app(self) -> None:
        self._last_focused = None
        self._start_handover()

    def screen_taken_back(self) -> None:
        self._in_handover = False
        self._menu_has_keyboard = False

    def keyboard_lent_to_menu(self) -> None:
        self._menu_has_keyboard = True

    def keyboard_back_from_menu(self) -> None:
        if self._menu_has_keyboard:
            self._menu_has_keyboard = False
            self._start_handover()

    def _start_handover(self) -> None:
        self._in_handover = True
        self._handed_over_at = time.monotonic()
        self._asks = 0
        self._recheck_later()

    def apply(self, toplevels: Sequence[Toplevel]) -> None:
        focused = _focused_toplevel(toplevels)
        if focused is not None:
            self._last_focused = focused.identifier
            if not self._ceded_surface_keeps_the_keyboard():
                return
        if self._menu_has_keyboard or not self._in_handover:
            return
        window = self._window_owed_focus(toplevels)
        if window is None or not self._ask_is_due():
            return
        logger.info("%r (%s) lost keyboard focus to Kasual Desktop's surface — "
                    "giving it back", window.title, window.app_id)
        self._activate(window.identifier)
        self._recheck_later()

    def _window_owed_focus(self, toplevels: Sequence[Toplevel]) -> Toplevel | None:
        shown = [t for t in toplevels if not t.minimized]
        last_focused = next((t for t in shown if t.identifier == self._last_focused), None)
        if last_focused is not None:
            return last_focused
        fullscreen = [t for t in shown if t.fullscreen]
        return fullscreen[0] if len(fullscreen) == 1 else None

    def _ask_is_due(self) -> bool:
        now = time.monotonic()
        handover_over = now - self._handed_over_at > _HANDOVER_S
        too_soon = self._asks and now - self._last_ask_at < _RETRY_S
        if handover_over or too_soon or self._asks >= _ATTEMPTS:
            return False
        self._asks += 1
        self._last_ask_at = now
        return True


def _focused_toplevel(toplevels: Sequence[Toplevel]) -> Toplevel | None:
    return next((t for t in toplevels if t.activated), None)
