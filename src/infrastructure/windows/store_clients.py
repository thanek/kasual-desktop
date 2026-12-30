"""Which program stands behind the name a tile calls a game store's client by."""

import re

from domain.catalog.game_store import GAME_STORES
from infrastructure.windows.steam import STEAM_COMMAND, steam_client

_PROTOCOLS = {store.launch_client: store.scheme for store in GAME_STORES if store.launch_client}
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
