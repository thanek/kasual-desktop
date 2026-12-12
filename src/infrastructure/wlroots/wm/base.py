"""Window managers for wlroots compositors that speak a JSON IPC CLI (Sway, Hyprland)."""

from __future__ import annotations

import json
import logging
import subprocess

from infrastructure.linux.wm.base import LinuxPollingWindowManager

logger = logging.getLogger(__name__)

_CLI_TIMEOUT_S = 2.0


class WlrootsWindowManager(LinuxPollingWindowManager):
    def _run(self, args: list[str]) -> None:
        try:
            subprocess.run(
                args, timeout=_CLI_TIMEOUT_S, check=False,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            logger.warning("%s failed: %s", args[0], exc)

    def _run_reply(self, args: list[str]) -> str:
        try:
            return subprocess.run(
                args, timeout=_CLI_TIMEOUT_S, check=False,
                capture_output=True, text=True,
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError) as exc:
            logger.warning("%s failed: %s", args[0], exc)
            return ""

    def _run_json(self, args: list[str]):
        try:
            out = subprocess.run(
                args, timeout=_CLI_TIMEOUT_S, check=True,
                capture_output=True, text=True,
            ).stdout
            return json.loads(out)
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
            logger.warning("%s query failed: %s", args[0], exc)
            return None
