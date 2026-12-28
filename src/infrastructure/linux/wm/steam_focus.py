from __future__ import annotations

import logging

from collections.abc import Callable
from typing import Protocol, TypeVar

from PyQt6.QtCore import QObject, QTimer

from domain.catalog.window import Window

logger = logging.getLogger(__name__)

_STEAM_CLASS = 'steam'

_CHECK_EVERY_MS = 500
_CHECKS_PER_HANDOVER = 20
_CHECKS_BEFORE_IT_COUNTS_AS_STUCK = 2
_COMPOSITOR_GIVES_IT_BACK_MS = 200

T = TypeVar('T')


class SteamFocus(Protocol):
    def is_stuck_outside_the_interface(self) -> bool: ...
    def take_away(self) -> None: ...
    def give_back_if_nobody_did(self) -> None: ...


class SteamFocusRecovery(QObject):
    def __init__(self, windows: Callable[[], list[Window]], focus: SteamFocus,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._windows = windows
        self._focus = focus
        self._checks_left = 0
        self._stuck_checks = 0
        self._timer = QTimer(self)
        self._timer.setInterval(_CHECK_EVERY_MS)
        self._timer.timeout.connect(self.check)
        self._giving_back = QTimer(self)
        self._giving_back.setSingleShot(True)
        self._giving_back.setInterval(_COMPOSITOR_GIVES_IT_BACK_MS)
        self._giving_back.timeout.connect(focus.give_back_if_nobody_did)

    def start(self) -> None:
        self._checks_left = _CHECKS_PER_HANDOVER
        self._stuck_checks = 0
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self._giving_back.stop()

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
            self._make_steam_pass_it_on()

    def _steam_is_open(self) -> bool:
        return any(window.resource_class.lower() == _STEAM_CLASS for window in self._windows())

    def _make_steam_pass_it_on(self) -> None:
        self.stop()
        self._focus.take_away()
        self._giving_back.start()


class XWaylandSteamFocus(SteamFocus):
    def __init__(self) -> None:
        self._taken_from: int | None = None

    def is_stuck_outside_the_interface(self) -> bool:
        return _ask_xwayland(_steam_holds_the_focus_outside_its_interface, otherwise=False)

    def take_away(self) -> None:
        self._taken_from = _ask_xwayland(_take_the_focus_away, otherwise=None)

    def give_back_if_nobody_did(self) -> None:
        window_id, self._taken_from = self._taken_from, None
        if window_id is not None:
            _ask_xwayland(lambda connection: _focus_if_nothing_is(connection, window_id), otherwise=None)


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
            and not _has_the_pointer_over_a_child(focused))


def _active_window_id(connection) -> int | None:
    from Xlib import X
    active = connection.screen().root.get_full_property(
        connection.intern_atom('_NET_ACTIVE_WINDOW'), X.AnyPropertyType)
    return active.value[0] if active and len(active.value) else None


def _belongs_to_steam(window) -> bool:
    names = window.get_wm_class()
    return bool(names) and names[1].lower() == _STEAM_CLASS


def _has_a_visible_child(window) -> bool:
    from Xlib import X
    return any(child.get_attributes().map_state == X.IsViewable
               for child in window.query_tree().children)


def _has_the_pointer_over_a_child(window) -> bool:
    return bool(window.query_pointer().child)


def _take_the_focus_away(connection) -> int | None:
    from Xlib import X
    focused = connection.get_input_focus().focus
    if isinstance(focused, int):
        return None
    _set_focus(connection, X.NONE)
    return focused.id


def _focus_if_nothing_is(connection, window_id: int) -> None:
    from Xlib import X
    if connection.get_input_focus().focus == X.NONE:
        _set_focus(connection, connection.create_resource_object('window', window_id))


def _set_focus(connection, target) -> None:
    from Xlib import X
    connection.set_input_focus(target, X.RevertToParent, X.CurrentTime)
    connection.sync()
