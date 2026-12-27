import re
from collections.abc import Callable, Mapping
from pathlib import PureWindowsPath
from urllib.parse import urlsplit

WEB_BROWSER_WINDOW_CLASS = "kasual-web"
SERVICE_WINDOW_CLASS_PREFIX = "kasual-web-"
WINDOW_CLASS_VARIABLE = "KASUAL_DESKTOP_WINDOW_CLASS"
WALLPAPER_VARIABLE = "KASUAL_DESKTOP_WALLPAPER"

_NOT_A_CLASS_CHARACTER = re.compile(r"[^a-z0-9]+")


_LAUNCHER = "web.sh"
_WINDOWS_SCRIPT = "web.py"
_WINDOWS_INTERPRETERS = frozenset({"python.exe", "pythonw.exe"})


def kiosk_arguments(command: str, args: tuple[str, ...]) -> tuple[str, ...] | None:
    """What the tile hands the web kiosk, or None when it opens something else."""
    program = PureWindowsPath(command).name.lower()
    if program == _LAUNCHER:
        return args
    if program in _WINDOWS_INTERPRETERS and args and PureWindowsPath(args[0]).name == _WINDOWS_SCRIPT:
        return args[1:]
    return None


def kiosk_window_class(args: tuple[str, ...]) -> str:
    if not args:
        return WEB_BROWSER_WINDOW_CLASS
    address = args[0].strip().lower()
    host = urlsplit(address).hostname or address
    return SERVICE_WINDOW_CLASS_PREFIX + _NOT_A_CLASS_CHARACTER.sub("-", host.removeprefix("www.")).strip("-")


def kiosk_launch_env(window_class: str | None,
                     save_wallpaper: Callable[[], str | None] = lambda: None) -> Mapping[str, str]:
    if not window_class:
        return {}
    wallpaper = save_wallpaper()
    return {WINDOW_CLASS_VARIABLE: window_class,
            **({WALLPAPER_VARIABLE: wallpaper} if wallpaper else {})}
