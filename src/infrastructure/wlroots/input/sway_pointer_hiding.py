"""PointerHiding for Sway: the seat's hide_cursor, handed back to the user's config when the gamepad leaves."""

import glob
import json
import logging
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from domain.input.pointer_hiding import PointerHiding

logger = logging.getLogger(__name__)

IDLE_MS = 1000
NEVER = 0

_SEAT_HIDE_CURSOR = re.compile(r"^\s*seat\s+(\S+)\s+hide_cursor\s+(\d+)\s*$")
_INCLUDE = re.compile(r"^\s*include\s+(.+?)\s*$")
_CLI_TIMEOUT_S = 2.0


class SwayIpc(Protocol):
    def command(self, command: str) -> None: ...
    def config(self) -> str: ...


class SwaymsgIpc(SwayIpc):
    def command(self, command: str) -> None:
        try:
            subprocess.run(["swaymsg", command], capture_output=True, timeout=_CLI_TIMEOUT_S)
        except (OSError, subprocess.SubprocessError) as exc:
            logger.warning("swaymsg %r failed: %s", command, exc)

    def config(self) -> str:
        try:
            reply = subprocess.run(["swaymsg", "-t", "get_config", "-r"], capture_output=True,
                                   text=True, timeout=_CLI_TIMEOUT_S, check=True)
            return json.loads(reply.stdout).get("config", "")
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            logger.warning("swaymsg get_config failed: %s", exc)
            return ""


def _read_file(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _sway_config_dir() -> str:
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                        "sway")


def _included_paths(pattern: str) -> list[str]:
    expanded = os.path.expanduser(pattern.strip("'\""))
    if not os.path.isabs(expanded):
        expanded = os.path.join(_sway_config_dir(), expanded)
    return sorted(glob.glob(expanded))


def users_hide_cursor(config: str, read: Callable[[str], str] = _read_file,
                      seen: frozenset[str] = frozenset()) -> list[tuple[str, str]]:
    settings: list[tuple[str, str]] = []
    for line in config.splitlines():
        if setting := _SEAT_HIDE_CURSOR.match(line):
            settings.append((setting[1], setting[2]))
        elif include := _INCLUDE.match(line):
            for path in _included_paths(include[1]):
                if path not in seen:
                    settings += users_hide_cursor(read(path), read, seen | {path})
    return settings


class SwayPointerHiding(PointerHiding):
    def __init__(self, sway: SwayIpc | None = None,
                 read: Callable[[str], str] = _read_file) -> None:
        self._sway = sway or SwaymsgIpc()
        self._read = read
        self._hiding = False
        self._hand_back_to_the_users_config()

    def hide_while_idle(self) -> None:
        if self._hiding:
            return
        self._hiding = True
        self._sway.command(f"seat * hide_cursor {IDLE_MS}")
        logger.info("Sway: the idle pointer hides after %d ms", IDLE_MS)

    def keep_visible(self) -> None:
        if not self._hiding:
            return
        self._hiding = False
        self._hand_back_to_the_users_config()

    def _hand_back_to_the_users_config(self) -> None:
        self._sway.command(f"seat * hide_cursor {NEVER}")
        for seat, idle_ms in users_hide_cursor(self._sway.config(), self._read):
            self._sway.command(f"seat {seat} hide_cursor {idle_ms}")
