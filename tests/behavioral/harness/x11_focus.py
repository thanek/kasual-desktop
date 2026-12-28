"""Which X11 window XWayland gives the keyboard to — what an X11 app such as Steam reads as its focus."""

from __future__ import annotations

import time

from collections.abc import Callable

_NO_WINDOW = 0
_POINTER_ROOT = 1
_SOURCE_PAGER = 2
_REFOCUS_GAP_S = 0.3


def _name_of(window) -> str:
    try:
        wm_class = window.get_wm_class()
        title = _net_wm_name(window) or window.get_wm_name()
    except Exception as exc:
        return f'unreadable ({exc})'
    if wm_class or title:
        return f'"{title or ""}" ({wm_class[1] if wm_class else "no class"}, 0x{window.id:x})'
    return ''


def _net_wm_name(window) -> str:
    connection = window.display
    name = window.get_full_property(connection.get_atom('_NET_WM_NAME'),
                                    connection.get_atom('UTF8_STRING'))
    return name.value.decode('utf-8', 'replace') if name else ''


def _named_ancestor(window) -> str:
    unnamed = f'unnamed 0x{window.id:x} (no X11 window of an app — a Wayland one, then)'
    while window is not None:
        name = _name_of(window)
        if name:
            return name
        parent = window.query_tree().parent
        window = parent if parent and parent.id else None
    return unnamed


def _active_id(connection) -> int:
    from Xlib import X
    active = connection.screen().root.get_full_property(
        connection.intern_atom('_NET_ACTIVE_WINDOW'), X.AnyPropertyType)
    return active.value[0] if active and len(active.value) else _NO_WINDOW


def _with_display(act: Callable[[object], str], unavailable: str) -> str:
    try:
        from Xlib import display
    except ImportError:
        return f'{unavailable}: python-xlib is not installed'
    try:
        connection = display.Display()
    except Exception as exc:
        return f'{unavailable}: {exc}'
    try:
        return act(connection)
    except Exception as exc:
        return f'{unavailable}: {exc}'
    finally:
        connection.close()


def describe() -> str:
    return _with_display(_describe, 'X11 focus unknown')


def ask_the_window_manager_to_activate_the_active_window() -> str:
    return _with_display(_request_activation, 'no activation request')


def take_the_input_focus_away() -> str:
    return _with_display(_refocus, 'no refocus')


def _request_activation(connection) -> str:
    from Xlib import X
    from Xlib.protocol import event
    active_id = _active_id(connection)
    if not active_id:
        return 'no activation request: no _NET_ACTIVE_WINDOW'
    root = connection.screen().root
    request = event.ClientMessage(
        window=connection.create_resource_object('window', active_id),
        client_type=connection.intern_atom('_NET_ACTIVE_WINDOW'),
        data=(32, [_SOURCE_PAGER, X.CurrentTime, _NO_WINDOW, 0, 0]))
    root.send_event(request, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
    connection.sync()
    return f'_NET_ACTIVE_WINDOW requested for 0x{active_id:x}'


def _refocus(connection) -> str:
    from Xlib import X
    focus = connection.get_input_focus().focus
    if isinstance(focus, int):
        return f'no refocus: the input focus is {focus}, no window'
    connection.set_input_focus(X.NONE, X.RevertToParent, X.CurrentTime)
    connection.sync()
    time.sleep(_REFOCUS_GAP_S)
    if connection.get_input_focus().focus != _NO_WINDOW:
        return f'the input focus went from 0x{focus.id:x} to None, the compositor gave it back'
    connection.set_input_focus(focus, X.RevertToParent, X.CurrentTime)
    connection.sync()
    return f'the input focus went to None and back to 0x{focus.id:x}, given back by the harness'


def _describe(connection) -> str:
    focus = connection.get_input_focus().focus
    active_id = _active_id(connection)
    if isinstance(focus, int):
        input_focus = {_NO_WINDOW: 'none', _POINTER_ROOT: 'PointerRoot'}.get(focus, str(focus))
    else:
        input_focus = _named_ancestor(focus)
    active_name = (_named_ancestor(connection.create_resource_object('window', active_id))
                   if active_id else 'none')
    return f'X11 input focus: {input_focus}; _NET_ACTIVE_WINDOW: {active_name}'
