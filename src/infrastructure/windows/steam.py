"""Where Steam is installed on Windows, and which of its games an executable belongs to."""

import logging
from pathlib import Path, PureWindowsPath

from infrastructure.common.catalog.vdf import parse_vdf

logger = logging.getLogger(__name__)

STEAM_COMMAND = "steam"

_STEAM_KEY = r"Software\Valve\Steam"
_LIBRARY_LAYOUT = ("steamapps", "common")

_known_games: dict[PureWindowsPath, str] = {}


def steam_dir() -> Path | None:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _STEAM_KEY) as key:
            return Path(winreg.QueryValueEx(key, "SteamPath")[0])
    except OSError:
        return None


def steam_client() -> str | None:
    folder = steam_dir()
    if folder is None:
        return None
    client = folder / "steam.exe"
    return str(client) if client.is_file() else None


def steam_app_id_of(exe_path: str) -> str | None:
    game_dir = _game_dir(PureWindowsPath(exe_path))
    if game_dir is None:
        return None
    if game_dir not in _known_games:
        app_id = _app_id_installed_in(game_dir)
        if app_id is None:
            return None
        _known_games[game_dir] = app_id
    return _known_games[game_dir]


def _game_dir(exe: PureWindowsPath) -> PureWindowsPath | None:
    folders = [part.lower() for part in exe.parts[:-1]]
    for at in range(len(folders) - len(_LIBRARY_LAYOUT)):
        after_layout = at + len(_LIBRARY_LAYOUT)
        if tuple(folders[at:after_layout]) == _LIBRARY_LAYOUT:
            return PureWindowsPath(*exe.parts[:after_layout + 1])
    return None


def _app_id_installed_in(game_dir: PureWindowsPath) -> str | None:
    for manifest in Path(game_dir.parent.parent).glob("appmanifest_*.acf"):
        try:
            state = parse_vdf(manifest.read_text(encoding="utf-8", errors="replace")).get("AppState")
        except (OSError, ValueError) as exc:
            logger.warning("Reading %s failed: %s", manifest, exc)
            continue
        if not isinstance(state, dict):
            continue
        app_id, folder = state.get("appid"), state.get("installdir")
        if isinstance(app_id, str) and isinstance(folder, str) and folder.lower() == game_dir.name.lower():
            return app_id
    return None
