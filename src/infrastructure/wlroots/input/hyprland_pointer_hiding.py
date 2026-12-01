"""PointerHiding for Hyprland: cursor:inactive_timeout, unless the user already set one."""

import json
import logging
import os
import subprocess
from pathlib import Path
from typing import Protocol

from domain.input.pointer_hiding import PointerHiding

logger = logging.getLogger(__name__)

IDLE_S = 1
NEVER = 0

_OPTION = "cursor:inactive_timeout"
_LUA_ACCEPTED = "ok"
_CLI_TIMEOUT_S = 2.0


class HyprlandCursor(Protocol):
    def inactive_timeout(self) -> float | None: ...
    def set_inactive_timeout(self, seconds: int) -> None: ...


def _hyprctl(*args: str) -> str:
    try:
        return subprocess.run(["hyprctl", *args], capture_output=True, text=True,
                              timeout=_CLI_TIMEOUT_S).stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("hyprctl %s failed: %s", args[0], exc)
        return ""


class HyprctlCursor(HyprlandCursor):
    def inactive_timeout(self) -> float | None:
        try:
            option = json.loads(_hyprctl("getoption", _OPTION, "-j"))
        except ValueError:
            return None
        return option.get("float", option.get("int"))

    def set_inactive_timeout(self, seconds: int) -> None:
        lua = f"hl.config({{ cursor = {{ inactive_timeout = {seconds} }} }})"
        if _hyprctl("eval", lua) != _LUA_ACCEPTED:
            _hyprctl("keyword", _OPTION, str(seconds))


def _marker_while_kasual_desktop_holds_the_timeout() -> Path:
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    return Path(runtime_dir) / "kasual-desktop" / "hyprland-cursor-inactive-timeout"


class HyprlandPointerHiding(PointerHiding):
    def __init__(self, cursor: HyprlandCursor | None = None, marker: Path | None = None) -> None:
        self._cursor = cursor or HyprctlCursor()
        self._marker = marker or _marker_while_kasual_desktop_holds_the_timeout()
        self._hiding = False
        if self._marker.exists():
            logger.info("Hyprland: cleaning up the pointer hiding left by an earlier run")
            self._release_the_timeout()

    def hide_while_idle(self) -> None:
        if self._hiding:
            return
        self._hiding = True
        if self._cursor.inactive_timeout():
            return
        self._marker.parent.mkdir(parents=True, exist_ok=True)
        self._marker.touch()
        self._cursor.set_inactive_timeout(IDLE_S)
        logger.info("Hyprland: the idle pointer hides after %d s", IDLE_S)

    def keep_visible(self) -> None:
        if not self._hiding:
            return
        self._hiding = False
        if self._marker.exists():
            self._release_the_timeout()

    def _release_the_timeout(self) -> None:
        self._cursor.set_inactive_timeout(NEVER)
        self._marker.unlink(missing_ok=True)
