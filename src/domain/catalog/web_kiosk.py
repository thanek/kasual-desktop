import re
from collections.abc import Callable, Mapping
from pathlib import PureWindowsPath
from urllib.parse import urlsplit

WEB_BROWSER_WINDOW_CLASS = "kasual-web"
SERVICE_WINDOW_CLASS_PREFIX = "kasual-web-"
WINDOW_CLASS_VARIABLE = "KASUAL_DESKTOP_WINDOW_CLASS"
WALLPAPER_VARIABLE = "KASUAL_DESKTOP_WALLPAPER"
PAD_EXTENSION_VARIABLE = "KASUAL_DESKTOP_PAD_EXTENSION"

_NOT_A_CLASS_CHARACTER = re.compile(r"[^a-z0-9]+")


WEB_KIOSK_LAUNCHER = "web.sh"
_WINDOWS_SCRIPT = "web.py"
_WINDOWS_INTERPRETERS = frozenset({"python.exe", "pythonw.exe"})


def runs_windows_python(command: str) -> bool:
    return PureWindowsPath(command).name.lower() in _WINDOWS_INTERPRETERS


def kiosk_arguments(command: str, args: tuple[str, ...]) -> tuple[str, ...] | None:
    """What the tile hands the web kiosk, or None when it opens something else."""
    if PureWindowsPath(command).name.lower() == WEB_KIOSK_LAUNCHER:
        return args
    if runs_windows_python(command) and args and PureWindowsPath(args[0]).name == _WINDOWS_SCRIPT:
        return args[1:]
    return None


def kiosk_window_class(args: tuple[str, ...]) -> str:
    if not args:
        return WEB_BROWSER_WINDOW_CLASS
    address = args[0].strip().lower()
    host = urlsplit(address).hostname or address
    return SERVICE_WINDOW_CLASS_PREFIX + _NOT_A_CLASS_CHARACTER.sub("-", host.removeprefix("www.")).strip("-")


def kiosk_launch_env(window_class: str | None,
                     save_wallpaper: Callable[[], str | None] = lambda: None,
                     pad_extension_for_the_profile: Callable[[], str | None] = lambda: None,
                     ) -> Mapping[str, str]:
    if not window_class:
        return {}
    handed_over = {
        WINDOW_CLASS_VARIABLE: window_class,
        WALLPAPER_VARIABLE: save_wallpaper(),
        PAD_EXTENSION_VARIABLE: pad_extension_for_the_profile(),
    }
    return {variable: value for variable, value in handed_over.items() if value}
