"""Hyprland's options over hyprctl, set in Lua where the config is Lua and by keyword elsewhere."""

import json
import logging

from infrastructure.linux import cli

ACCEPTED = "ok"


def option(name: str, *, log_level: int = logging.WARNING) -> dict:
    answer = cli.output(["hyprctl", "-j", "getoption", name], log_level=log_level)
    try:
        value = json.loads(answer or "{}")
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def configure(lua: str, keyword: str, value: str) -> bool:
    return (cli.reply(["hyprctl", "eval", lua]) == ACCEPTED
            or set_keyword(keyword, value) == ACCEPTED)


def set_keyword(keyword: str, value: str) -> str:
    return cli.reply(["hyprctl", "keyword", keyword, value])
