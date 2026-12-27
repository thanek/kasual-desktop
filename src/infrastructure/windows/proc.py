"""psutil-backed process-tree reader — parent-PID lookup for Windows.

Used for recall-trigger inheritance: a game window inherits its launcher
tile's BTN_MODE trigger by walking the process-parent chain via ``parent_pid``.
Game detection on Windows uses the RTSS shared-memory signal instead
(see ``infrastructure.windows.hud.rtss_shmem``).
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

_STEAM_EXECUTABLE = "steam.exe"


def parent_pid(pid: int) -> int | None:
    """Parent PID of *pid* via psutil, or None when it can't be read."""
    try:
        import psutil
        return psutil.Process(pid).ppid()
    except Exception:
        return None


def arguments(pid: int) -> list[str]:
    try:
        import psutil
        return psutil.Process(pid).cmdline()[1:]
    except Exception:
        return []


def process_tree(pid: int) -> set[int]:
    try:
        import psutil
        return {pid, *(child.pid for child in psutil.Process(pid).children(recursive=True))}
    except Exception:
        return {pid}


def is_steam(pid: int) -> bool:
    try:
        import psutil
        return psutil.Process(pid).name().lower() == _STEAM_EXECUTABLE
    except Exception:
        return False


def environment(pid: int) -> dict[str, str]:
    try:
        import psutil
        return psutil.Process(pid).environ()
    except Exception:
        return {}


def steam_is_running() -> bool:
    return is_program_running("steam")


def is_program_running(name: str) -> bool:
    executable = f"{name}.exe".lower()
    try:
        import psutil
        return any((process.info["name"] or "").lower() == executable
                   for process in psutil.process_iter(["name"]))
    except Exception:
        return False
