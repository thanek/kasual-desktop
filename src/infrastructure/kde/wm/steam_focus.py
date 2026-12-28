from __future__ import annotations

import logging

from collections.abc import Callable
from typing import Protocol, TypeVar

from PyQt6.QtCore import QObject, QTimer

logger = logging.getLogger(__name__)

STEAM_CLASS = 'steam'

_CHECK_EVERY_MS = 500
_CHECKS_PER_HANDOVER = 20
_CHECKS_BEFORE_IT_COUNTS_AS_STUCK = 2

T = TypeVar('T')


class SteamFocus(Protocol):
    def is_stuck_outside_the_interface(self) -> bool: ...
    def make_steam_pass_it_on(self) -> None: ...


class SteamFocusRecovery(QObject):
    def __init__(self, steam_is_open: Callable[[], bool], focus: SteamFocus,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._steam_is_open = steam_is_open
        self._focus = focus
        self._checks_left = 0
        self._stuck_checks = 0
        self._timer = QTimer(self)
        self._timer.setInterval(_CHECK_EVERY_MS)
        self._timer.timeout.connect(self.check)

    def start(self) -> None:
        self._checks_left = _CHECKS_PER_HANDOVER
        self._stuck_checks = 0
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def is_watching(self) -> bool:
        return self._timer.isActive()

    def check(self) -> None:
        self._checks_left -= 1
        if self._checks_left <= 0:
            self.stop()
        if not self._steam_is_open() or not self._focus.is_stuck_outside_the_interface():
            self._stuck_checks = 0
            return
        self._stuck_checks += 1
        if self._stuck_checks == _CHECKS_BEFORE_IT_COUNTS_AS_STUCK:
            logger.info('Steam kept the focus from its own interface; making it pass it on')
            self._focus.make_steam_pass_it_on()
            self.stop()


class XWaylandSteamFocus(SteamFocus):
    def is_stuck_outside_the_interface(self) -> bool:
        return _ask_xwayland(_steam_holds_the_focus_outside_its_interface, otherwise=False)

    def make_steam_pass_it_on(self) -> None:
        _ask_xwayland(_drop_the_focus_for_kwin_to_give_back, otherwise=None)


def _ask_xwayland(question: Callable[[object], T], otherwise: T) -> T:
    try:
        from Xlib import display
        connection = display.Display()
    except Exception as exc:
        logger.debug('XWayland unavailable: %s', exc)
        return otherwise
    try:
        return question(connection)
    except Exception as exc:
        logger.debug('XWayland focus query failed: %s', exc)
        return otherwise
    finally:
        connection.close()


def _steam_holds_the_focus_outside_its_interface(connection) -> bool:
    focused = connection.get_input_focus().focus
    if isinstance(focused, int) or focused.id != _active_window_id(connection):
        return False
    return (_belongs_to_steam(focused)
            and _has_a_visible_child(focused)
            and not _is_under_the_pointer(focused, connection))


def _active_window_id(connection) -> int | None:
    from Xlib import X
    active = connection.screen().root.get_full_property(
        connection.intern_atom('_NET_ACTIVE_WINDOW'), X.AnyPropertyType)
    return active.value[0] if active and len(active.value) else None


def _belongs_to_steam(window) -> bool:
    names = window.get_wm_class()
    return bool(names) and names[1].lower() == STEAM_CLASS


def _has_a_visible_child(window) -> bool:
    from Xlib import X
    return any(child.get_attributes().map_state == X.IsViewable
               for child in window.query_tree().children)


def _is_under_the_pointer(window, connection) -> bool:
    beneath = connection.screen().root.query_pointer().child
    return bool(beneath) and beneath.id == window.id


def _drop_the_focus_for_kwin_to_give_back(connection) -> None:
    from Xlib import X
    connection.set_input_focus(X.NONE, X.RevertToParent, X.CurrentTime)
    connection.sync()
