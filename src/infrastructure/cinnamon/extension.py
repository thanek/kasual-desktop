"""Turns the Kasual Helper Cinnamon extension on: Cinnamon loads an enabled extension within the running session."""

from __future__ import annotations

import ast
import logging
import subprocess
import time

from infrastructure.cinnamon.helper import EXTENSION_UUID, bus

logger = logging.getLogger(__name__)

_SCHEMA = "org.cinnamon"
_KEY = "enabled-extensions"
_TYPED_EMPTY_LIST = "@as "
_TIMEOUT_S = 2.0
_LOAD_POLLS = 15
_LOAD_POLL_INTERVAL_S = 0.2


def ensure_helper_running() -> bool:
    if bus.answers():
        return True
    enabled = _enabled_extensions()
    if enabled is None:
        return False
    if EXTENSION_UUID not in enabled:
        logger.info("Enabling the Kasual Helper Cinnamon extension")
        _gsettings("set", _SCHEMA, _KEY, str([*enabled, EXTENSION_UUID]))
    if _helper_answers_soon():
        return True
    logger.warning("The Kasual Helper Cinnamon extension is enabled but does not answer; "
                   "is it installed in /usr/share/cinnamon/extensions/%s?", EXTENSION_UUID)
    return False


def _enabled_extensions() -> list[str] | None:
    raw = _gsettings("get", _SCHEMA, _KEY)
    if raw is None:
        return None
    try:
        return list(ast.literal_eval(raw.removeprefix(_TYPED_EMPTY_LIST)))
    except (ValueError, SyntaxError) as exc:
        logger.warning("Unreadable %s %s: %r (%s)", _SCHEMA, _KEY, raw, exc)
        return None


def _helper_answers_soon() -> bool:
    for _ in range(_LOAD_POLLS):
        if bus.answers():
            return True
        time.sleep(_LOAD_POLL_INTERVAL_S)
    return False


def _gsettings(*args: str) -> str | None:
    try:
        return subprocess.run(
            ["gsettings", *args],
            timeout=_TIMEOUT_S, check=True, capture_output=True, text=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("gsettings %s failed: %s", " ".join(args), exc)
        return None
