"""WindowManager over ``hyprctl``, in the Lua dispatch syntax of a ``hyprland.lua``
config or the legacy one of a ``hyprland.conf``; minimize parks windows on a
special workspace, as Hyprland has none."""

from __future__ import annotations

import logging

from domain.catalog.window import Window
from infrastructure.wlroots.hyprctl import ACCEPTED
from infrastructure.wlroots.wm.base import WlrootsWindowManager

logger = logging.getLogger(__name__)

_SPECIAL_WORKSPACE = "special:kasual"
_LUA_ACCEPTED_BUT_MISSED = "warning:"
_FULLSCREEN = 2
_NOT_FULLSCREEN = 0
_ROTATED_TRANSFORMS = frozenset({1, 3, 5, 7})


class HyprlandWindowManager(WlrootsWindowManager):
    def __init__(self) -> None:
        super().__init__()
        self._speaks_lua: bool | None = None
        self._workspaces: dict[str, str] = {}
        self._put_away_from: dict[str, str] = {}
        self._borderless_to_fullscreen: list[str] = []
        self._fullscreened_for_wine: set[str] = set()

    def _enum_windows(self) -> list[Window]:
        clients = self._run_json(["hyprctl", "-j", "clients"])
        if clients is None:
            return []
        active = self._run_json(["hyprctl", "-j", "activewindow"]) or {}
        active_address = active.get("address")
        monitors = self._run_json(["hyprctl", "-j", "monitors"]) or []
        shown_workspaces = _shown_workspaces(monitors)
        monitor_rects = _monitor_rects(monitors)
        windows: list[Window] = []
        self._workspaces = {}
        self._borderless_to_fullscreen = []
        for client in clients:
            window = self._to_window(client, active_address, shown_workspaces, monitor_rects)
            if window is not None:
                windows.append(window)
                self._workspaces[window.id] = _workspace_of(client)
                if window.active and _asked_xwayland_for_no_fullscreen(client) \
                        and window.covers_screen:
                    self._borderless_to_fullscreen.append(window.id)
        return windows

    def _after_refresh(self) -> None:
        self._fullscreened_for_wine &= self._cache.keys()
        for address in self._borderless_to_fullscreen:
            if address not in self._fullscreened_for_wine:
                self._fullscreened_for_wine.add(address)
                self._fullscreen_the_active_window(address)

    def _fullscreen_the_active_window(self, address: str) -> None:
        logger.info("Hyprland: fullscreen for borderless XWayland window %s", address)
        if not self._dispatched_in_lua(
                f'hl.dsp.window.fullscreen({{ window = "{_target(address)}", action = "set" }})'):
            self._dispatch_legacy("fullscreen 0")

    def _to_window(self, client: dict, active_address: str | None,
                   shown_workspaces: frozenset[str],
                   monitor_rects: frozenset[tuple[int, int, int, int]]) -> Window | None:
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
            fullscreen=client.get("fullscreen") == _FULLSCREEN,
            covers_screen=_rect_of(client) in monitor_rects,
            resource_class=resource_class,
            in_sight=_workspace_of(client) in shown_workspaces,
        )

    def activate_window(self, window_id: str) -> None:
        self._focus(window_id)

    def close_window(self, window_id: str) -> None:
        target = _target(window_id)
        if not self._dispatched_in_lua(f'hl.dsp.window.close({{ window = "{target}" }})'):
            self._dispatch_legacy(f"closewindow {target}")

    def minimize_windows_for_pids(self, pids: set[int]) -> None:
        for w in self._windows_for_pids(pids):
            self._park_on_special_workspace(w.id)

    def activate_windows_for_pids(self, pids: set[int]) -> None:
        for w in self._windows_for_pids(pids):
            self._refullscreen_what_hyprland_mapped_unfocused(w.id)

    def raise_windows_for_pid_exact(self, pid: int) -> None:
        for w in self._cache.values():
            if w.pid == pid:
                self._focus(w.id)

    def put_away_window(self, window_id: str) -> None:
        workspace = self._workspaces.get(window_id)
        if workspace:
            self._put_away_from[window_id] = workspace
        self._park_on_special_workspace(window_id)

    def bring_back_window(self, window_id: str) -> None:
        workspace = self._put_away_from.pop(window_id, None)
        if workspace:
            self._move_silently(window_id, workspace)

    def _park_on_special_workspace(self, address: str) -> None:
        self._move_silently(address, _SPECIAL_WORKSPACE)

    def _move_silently(self, address: str, workspace: str) -> None:
        target = _target(address)
        if not self._dispatched_in_lua(
                f'hl.dsp.window.move({{ window = "{target}", '
                f'workspace = "{workspace}", follow = false }})'):
            self._dispatch_legacy(f"movetoworkspacesilent {workspace},{target}")

    def _focus(self, address: str) -> None:
        target = _target(address)
        if not self._dispatched_in_lua(_lua_focus(target)):
            self._dispatch_legacy(f"focuswindow {target}")

    def _refullscreen_what_hyprland_mapped_unfocused(self, address: str) -> None:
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
        return any(c.get("address") == address and c.get("fullscreen") == _FULLSCREEN
                   for c in clients)

    def _dispatched_in_lua(self, *dispatchers: str) -> bool:
        if self._speaks_lua is False:
            return False
        reply = self._run_reply(_hyprctl_dispatch(dispatchers))
        if self._speaks_lua is None and reply:
            self._speaks_lua = _lua_accepted(reply)
            logger.info("Hyprland dispatch syntax: %s", "Lua" if self._speaks_lua else "legacy")
        if self._speaks_lua and _reply_lines(reply) != [ACCEPTED] * len(dispatchers):
            logger.warning("hyprctl dispatch %s: %s", dispatchers, reply)
        return bool(self._speaks_lua)

    def _dispatch_legacy(self, *dispatchers: str) -> None:
        self._run(_hyprctl_dispatch(dispatchers))


def _workspace_of(client: dict) -> str:
    return str((client.get("workspace") or {}).get("id", ""))


def _asked_xwayland_for_no_fullscreen(client: dict) -> bool:
    return (bool(client.get("xwayland"))
            and bool(client.get("floating"))
            and client.get("fullscreen") == _NOT_FULLSCREEN
            and client.get("fullscreenClient") == _NOT_FULLSCREEN)


def _rect_of(client: dict) -> tuple[int, int, int, int] | None:
    at, size = client.get("at"), client.get("size")
    if not at or not size:
        return None
    return (at[0], at[1], size[0], size[1])


def _monitor_rects(monitors: list[dict]) -> frozenset[tuple[int, int, int, int]]:
    return frozenset(_logical_rect(m) for m in monitors if m.get("width") and m.get("height"))


def _logical_rect(monitor: dict) -> tuple[int, int, int, int]:
    scale = monitor.get("scale") or 1
    width, height = round(monitor["width"] / scale), round(monitor["height"] / scale)
    if monitor.get("transform") in _ROTATED_TRANSFORMS:
        width, height = height, width
    return (monitor.get("x", 0), monitor.get("y", 0), width, height)


def _shown_workspaces(monitors: list[dict]) -> frozenset[str]:
    return frozenset(str((monitor.get("activeWorkspace") or {}).get("id", ""))
                     for monitor in monitors)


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
    return all(line == ACCEPTED or line.startswith(_LUA_ACCEPTED_BUT_MISSED)
               for line in _reply_lines(reply))
