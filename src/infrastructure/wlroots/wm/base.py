"""Window managers for wlroots compositors that speak a JSON IPC CLI (Sway, Hyprland)."""

from __future__ import annotations

import json
import logging

from infrastructure.linux import cli
from infrastructure.linux.wm.steam_aware import SteamAwareWindowManager

logger = logging.getLogger(__name__)


class WlrootsWindowManager(SteamAwareWindowManager):
    def _run(self, args: list[str]) -> None:
        cli.run(args)

    def _run_reply(self, args: list[str]) -> str:
        return cli.reply(args)

    def _run_json(self, args: list[str]):
        out = cli.output(args)
        if out is None:
            return None
        try:
            return json.loads(out)
        except json.JSONDecodeError as exc:
            logger.warning("%s query failed: %s", args[0], exc)
            return None
