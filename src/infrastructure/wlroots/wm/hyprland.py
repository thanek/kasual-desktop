"""WindowManager over ``hyprctl``, in the Lua dispatch syntax of a ``hyprland.lua``
config or the legacy one of a ``hyprland.conf``; minimize parks windows on a
special workspace, as Hyprland has none."""

from __future__ import annotations

import logging

from domain.catalog.window import Window
from infrastructure.wlroots.wm.base import WlrootsWindowManager

logger = logging.getLogger(__name__)

_SPECIAL_WORKSPACE = "special:kasual"
_LUA_ACCEPTED = "ok"
_LUA_ACCEPTED_BUT_MISSED = "warning:"


class HyprlandWindowManager(WlrootsWindowManager):
    def __init__(self) -> None:
        super().__init__()
        self._speaks_lua: bool | None = None

    def _enum_windows(self) -> list[Window]:
        clients = self._run_json(["hyprctl", "-j", "clients"])
        if clients is None:
            return []
        active = self._run_json(["hyprctl", "-j", "activewindow"]) or {}
        active_address = active.get("address")
        windows: list[Window] = []
        for client in clients:
            window = self._to_window(client, active_address)
            if window is not None:
                windows.append(window)
        return windows

    def _to_window(self, client: dict, active_address: str | None) -> Window | None:
        pid = client.get("pid")
        if not pid or pid == self._our_pid:
            return None
        resource_class = client.get("class")
        if not resource_class:
            return None
        address = client.get("address")
        return Window(
            id=str(address),
            title=client.get("title") or "",
            pid=pid,
            active=bool(address) and address == active_address,
            fullscreen=client.get("fullscreen") == 2,
            resource_class=resource_class,
        )

    def activate_window(self, window_id: str) -> None:
        self._focus_fullscreen(window_id)

    def close_window(self, window_id: str) -> None:
        target = _target(window_id)
        if not self._dispatched_in_lua(f'hl.dsp.window.close({{ window = "{target}" }})'):
            self._dispatch_legacy(f"closewindow {target}")

    def minimize_windows_for_pids(self, pids: set[int]) -> None:
        for w in self._windows_for_pids(pids):
            self._park_on_special_workspace(w.id)

    def activate_windows_for_pids(self, pids: set[int]) -> None:
        for w in self._windows_for_pids(pids):
            self._focus_fullscreen(w.id)

    def raise_windows_for_pid_exact(self, pid: int) -> None:
        for w in self._cache.values():
            if w.pid == pid:
                self._focus(w.id)

    def _park_on_special_workspace(self, address: str) -> None:
        target = _target(address)
        if not self._dispatched_in_lua(
                f'hl.dsp.window.move({{ window = "{target}", '
                f'workspace = "{_SPECIAL_WORKSPACE}", follow = false }})'):
            self._dispatch_legacy(f"movetoworkspacesilent {_SPECIAL_WORKSPACE},{target}")

    def _focus(self, address: str) -> None:
        target = _target(address)
        if not self._dispatched_in_lua(_lua_focus(target)):
            self._dispatch_legacy(f"focuswindow {target}")

    # Hyprland drops the fullscreen request of a window that maps unfocused.
    def _focus_fullscreen(self, address: str) -> None:
        target = _target(address)
        if self._dispatched_in_lua(
                _lua_focus(target),
                f'hl.dsp.window.fullscreen({{ window = "{target}", action = "set" }})'):
            return
        if self._is_fullscreen(address):
            self._dispatch_legacy(f"focuswindow {target}")
        else:
            self._dispatch_legacy(f"focuswindow {target}", "fullscreen 0")

    def _is_fullscreen(self, address: str) -> bool:
        clients = self._run_json(["hyprctl", "-j", "clients"]) or []
        return any(c.get("address") == address and c.get("fullscreen") == 2
                   for c in clients)

    def _dispatched_in_lua(self, *dispatchers: str) -> bool:
        if self._speaks_lua is False:
            return False
        reply = self._run_reply(_hyprctl_dispatch(dispatchers))
        if self._speaks_lua is None and reply:
            self._speaks_lua = _lua_accepted(reply)
            logger.info("Hyprland dispatch syntax: %s", "Lua" if self._speaks_lua else "legacy")
        if self._speaks_lua and _reply_lines(reply) != [_LUA_ACCEPTED] * len(dispatchers):
            logger.warning("hyprctl dispatch %s: %s", dispatchers, reply)
        return bool(self._speaks_lua)

    def _dispatch_legacy(self, *dispatchers: str) -> None:
        self._run(_hyprctl_dispatch(dispatchers))


def _target(address: str) -> str:
    return f"address:{address}"


def _lua_focus(target: str) -> str:
    return f'hl.dsp.focus({{ window = "{target}" }})'


def _hyprctl_dispatch(dispatchers: tuple[str, ...]) -> list[str]:
    if len(dispatchers) == 1:
        return ["hyprctl", "dispatch", dispatchers[0]]
    return ["hyprctl", "--batch", " ; ".join(f"dispatch {d}" for d in dispatchers)]


def _reply_lines(reply: str) -> list[str]:
    return [line for line in reply.splitlines() if line]


def _lua_accepted(reply: str) -> bool:
    return all(line == _LUA_ACCEPTED or line.startswith(_LUA_ACCEPTED_BUT_MISSED)
               for line in _reply_lines(reply))
