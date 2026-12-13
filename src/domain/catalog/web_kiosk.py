import re
from collections.abc import Mapping
from urllib.parse import urlsplit

WEB_BROWSER_WINDOW_CLASS = "kasual-web"
SERVICE_WINDOW_CLASS_PREFIX = "kasual-web-"
WINDOW_CLASS_VARIABLE = "KASUAL_DESKTOP_WINDOW_CLASS"

_NOT_A_CLASS_CHARACTER = re.compile(r"[^a-z0-9]+")


def kiosk_window_class(args: tuple[str, ...]) -> str:
    if not args:
        return WEB_BROWSER_WINDOW_CLASS
    address = args[0].strip().lower()
    host = urlsplit(address).hostname or address
    return SERVICE_WINDOW_CLASS_PREFIX + _NOT_A_CLASS_CHARACTER.sub("-", host.removeprefix("www.")).strip("-")


def kiosk_launch_env(window_class: str | None) -> Mapping[str, str]:
    return {WINDOW_CLASS_VARIABLE: window_class} if window_class else {}
