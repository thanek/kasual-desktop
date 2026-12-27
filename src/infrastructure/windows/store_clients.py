"""Which program stands behind the name a tile calls a game store's client by."""

import re

from domain.catalog.app import EPIC_CLIENT, HEROIC_CLIENT
from infrastructure.windows.steam import STEAM_COMMAND, steam_client

_PROTOCOLS = {HEROIC_CLIENT: "heroic", EPIC_CLIENT: "com.epicgames.launcher"}
_PROGRAM_IN_COMMAND_LINE = re.compile(r'\s*(?:"([^"]+)"|(\S+))')


def store_client(command: str) -> str | None:
    name = command.lower()
    if name == STEAM_COMMAND:
        return steam_client()
    protocol = _PROTOCOLS.get(name)
    return _program_opening(protocol) if protocol is not None else None


def _program_opening(protocol: str) -> str | None:
    import winreg
    try:
        command_line = winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, rf"{protocol}\shell\open\command")
    except OSError:
        return None
    found = _PROGRAM_IN_COMMAND_LINE.match(command_line)
    return (found[1] or found[2]) if found else None
