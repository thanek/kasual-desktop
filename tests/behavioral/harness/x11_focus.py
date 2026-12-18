"""Which X11 window XWayland gives the keyboard to — what an X11 app such as Steam reads as its focus."""

from __future__ import annotations

_NO_WINDOW = 0
_POINTER_ROOT = 1


def _name_of(window) -> str:
    try:
        wm_class = window.get_wm_class()
        title = window.get_wm_name()
    except Exception as exc:
        return f'unreadable ({exc})'
    if wm_class or title:
        return f'"{title or ""}" ({wm_class[1] if wm_class else "no class"}, 0x{window.id:x})'
    return ''


def _named_ancestor(window) -> str:
    unnamed = f'unnamed 0x{window.id:x} (no X11 window of an app — a Wayland one, then)'
    while window is not None:
        name = _name_of(window)
        if name:
            return name
        parent = window.query_tree().parent
        window = parent if parent and parent.id else None
    return unnamed


def describe() -> str:
    try:
        from Xlib import X, display
    except ImportError:
        return 'X11 focus unknown: python-xlib is not installed'
    try:
        connection = display.Display()
    except Exception as exc:
        return f'X11 focus unknown: {exc}'
    try:
        focus = connection.get_input_focus().focus
        root = connection.screen().root
        active = root.get_full_property(
            connection.intern_atom('_NET_ACTIVE_WINDOW'), X.AnyPropertyType)
        active_id = active.value[0] if active and len(active.value) else _NO_WINDOW
        if isinstance(focus, int):
            input_focus = {_NO_WINDOW: 'none', _POINTER_ROOT: 'PointerRoot'}.get(focus, str(focus))
        else:
            input_focus = _named_ancestor(focus)
        active_name = (_named_ancestor(connection.create_resource_object('window', active_id))
                       if active_id else 'none')
        return f'X11 input focus: {input_focus}; _NET_ACTIVE_WINDOW: {active_name}'
    finally:
        connection.close()
