"""Domain model for a configured, launchable application, and the rules for
turning a freedesktop ``[Desktop Entry]`` into one."""

import os
import re
import shlex
from dataclasses import dataclass, field
from collections.abc import Mapping, Sequence
from pathlib import PureWindowsPath
from urllib.parse import parse_qs, unquote, urlsplit

from domain.catalog.web_kiosk import kiosk_arguments, kiosk_window_class
from domain.input.vocabulary import GlobalTrigger, TileTrigger, Trigger, tile_trigger_from

# freedesktop Exec field codes — we pass no files/URLs, so they are stripped.
_FIELD_CODES = {
    "%f", "%F", "%u", "%U", "%i", "%c", "%k",
    "%d", "%D", "%n", "%N", "%v", "%m",
}

# Apps without X-Kasual-Order sort after explicitly-ordered ones (ties: filename).
ORDER_DEFAULT = 10_000

# A Steam game's own window has resourceClass `steam_app_<id>`; the id lets each
# game tile match its window rather than the shared `steam` client.
_STEAM_RUNGAMEID = re.compile(r"steam://rungameid/(\d+)")
_HEROIC_LAUNCH_URL = "heroic://launch"
_LUTRIS_LAUNCH_URL = "lutris:rungameid/"
_EPIC_LAUNCH_URL = "com.epicgames.launcher://apps/"
_GAME_URLS_WITHOUT_A_KNOWN_WINDOW = (_HEROIC_LAUNCH_URL, _LUTRIS_LAUNCH_URL, _EPIC_LAUNCH_URL)
HEROIC_CLIENT = "heroic"
EPIC_CLIENT = "epicgameslauncher"
RECALL_TRIGGER_KEY = "X-Kasual-RecallMenuTrigger"
_CLIENT_WITH_ITS_OWN_HOME_MENU = "steam"
MINIMIZES_ON_LAUNCH_KEY = "X-Kasual-MinimizeOnLaunch"
_STORE_CLIENT_WINDOW_KEYS = (
    ("steam://", ("steam",)),
    (_HEROIC_LAUNCH_URL, (HEROIC_CLIENT, "com.heroicgameslauncher.hgl")),
    (_LUTRIS_LAUNCH_URL, ("lutris", "net.lutris.lutris")),
    (_EPIC_LAUNCH_URL, (EPIC_CLIENT,)),
)


def steam_game_identity(app_id: str) -> str:
    return f"steam_app_{app_id}"


def heroic_game_identity(app_name: str) -> str:
    return f"heroic_app_{app_name}".lower()


def epic_game_identity(app_name: str) -> str:
    return f"epic_app_{app_name}".lower()


def lutris_game_identity(game_name: str) -> str:
    return f"lutris_game_{game_name.strip()}".lower()


@dataclass(frozen=True)
class App:
    """An app tile definition. Immutable; one per ``.desktop`` entry."""

    name:                 str
    command:              str
    args:                 tuple[str, ...]   = ()
    id:                   str               = ""     # stable identity (.desktop filename stem)
    icon:                 str | None        = None   # X-Kasual-Icon
    icon_theme:           str | None        = None   # freedesktop Icon
    color:                str               = "#2e3440"
    recall_menu_trigger:  TileTrigger       = GlobalTrigger.NOT_CHOSEN
    launch_hide_grace_ms: int               = 0
    env:                  Mapping[str, str] = field(default_factory=dict)
    categories:           tuple[str, ...]   = ()      # freedesktop Categories
    wm_class:             str | None        = None    # freedesktop StartupWMClass
    minimizes_on_launch: bool              = False

    @property
    def command_basename(self) -> str:
        return os.path.basename(self.command).lower()

    @property
    def is_web_kiosk(self) -> bool:
        return kiosk_arguments(self.command, self.args) is not None

    @property
    def kiosk_window_class(self) -> str | None:
        arguments = kiosk_arguments(self.command, self.args)
        return None if arguments is None else kiosk_window_class(arguments)

    @property
    def launches_through_steam(self) -> bool:
        """A running Steam client takes the launch over, so the `steam` process exits
        before whatever it opens has mapped a window."""
        return self.command_basename == "steam"

    @property
    def steam_app_id(self) -> str | None:
        """The Steam AppID, if this is a `steam://rungameid/<id>` forwarder tile —
        every game shares the `steam` command, so the AppID tells them apart."""
        if not self.launches_through_steam:
            return None
        for token in self.args:
            match = _STEAM_RUNGAMEID.search(token)
            if match:
                return match.group(1)
        return None

    @property
    def is_steam_client(self) -> bool:
        return self.launches_through_steam and self.steam_app_id is None

    @property
    def heroic_app_name(self) -> str | None:
        url = next((token for token in self.args if token.startswith(_HEROIC_LAUNCH_URL)), None)
        if url is None:
            return None
        return next(iter(parse_qs(urlsplit(url).query).get("appName", ())), None)

    @property
    def epic_app_name(self) -> str | None:
        url = next((token for token in self.args if token.startswith(_EPIC_LAUNCH_URL)), None)
        if url is None:
            return None
        return unquote(urlsplit(url).path).rpartition(":")[2].strip("/") or None

    @property
    def launches_through_lutris(self) -> bool:
        return any(token.startswith(_LUTRIS_LAUNCH_URL) for token in self.args)

    @property
    def launch_client(self) -> str | None:
        if self.heroic_app_name is not None:
            return HEROIC_CLIENT
        return EPIC_CLIENT if self.epic_app_name is not None else None

    @property
    def opens_a_game_without_a_known_window(self) -> bool:
        return any(token.startswith(_GAME_URLS_WITHOUT_A_KNOWN_WINDOW) for token in self.args)

    @property
    def store_client_window_keys(self) -> tuple[str, ...]:
        return next((keys for url, keys in _STORE_CLIENT_WINDOW_KEYS
                     if any(token.startswith(url) for token in self.args)), ())

    @property
    def window_match_keys(self) -> tuple[str, ...]:
        """Identity strings a window is matched against to attribute it to this app.

        The command basename plus ``StartupWMClass`` when set (a window's class
        often differs from the command, e.g. ``org.kde.konsole`` vs ``konsole``).
        A Steam game matches only its own ``steam_app_<id>`` window — matching the
        shared ``steam`` basename would light up every Steam tile at once."""
        appid = self.steam_app_id
        if appid is not None:
            return (steam_game_identity(appid),)
        if self.heroic_app_name is not None:
            return (heroic_game_identity(self.heroic_app_name),)
        if self.epic_app_name is not None:
            return (epic_game_identity(self.epic_app_name),)
        if self.launches_through_lutris:
            return (lutris_game_identity(self.name),)
        if self.opens_a_game_without_a_known_window:
            return ()
        if self.kiosk_window_class is not None:
            return (self.kiosk_window_class,)
        keys = [self.command_basename]
        if self.wm_class:
            keys.append(self.wm_class.lower())
        return tuple(dict.fromkeys(keys))

    @property
    def is_game(self) -> bool:
        """Carries the freedesktop ``Game`` category — gates the in-game HUD toggle
        before the MangoHud layer is detected."""
        return "Game" in self.categories

    @classmethod
    def from_desktop_entry(cls, entry: Mapping[str, str]) -> "tuple[int, App] | None":
        """Returns ``(order, app)``, ``None`` for entries that are not tiles
        (``Type`` ≠ Application, ``NoDisplay`` / ``Hidden``), or raises
        ``ValueError`` for a malformed entry (no usable ``Name`` / ``Exec``)."""
        if entry.get("Type", "Application") != "Application":
            return None
        if _bool_entry(entry, "NoDisplay"):
            return None
        if _bool_entry(entry, "Hidden"):
            return None

        name     = (entry.get("Name") or "").strip()
        exec_str = (entry.get("Exec") or "").strip()
        if not name or not exec_str:
            raise ValueError("missing Name or Exec")

        command, args = _parse_exec(exec_str)
        if command is None:
            raise ValueError("empty Exec after parsing")

        app = cls(
            name=name,
            command=command,
            args=tuple(args),
            icon=_str_entry(entry, "X-Kasual-Icon"),
            icon_theme=_str_entry(entry, "Icon"),
            color=_str_entry(entry, "X-Kasual-Color") or cls.color,
            recall_menu_trigger=tile_trigger_from(
                _str_entry(entry, RECALL_TRIGGER_KEY), former_home_hold=_former_home_hold(command, args)),
            launch_hide_grace_ms=_parse_int(entry.get("X-Kasual-HideGraceMs"), 0),
            env=_parse_env(entry.get("X-Kasual-Env")),
            categories=_parse_categories(entry.get("Categories")),
            wm_class=_str_entry(entry, "StartupWMClass"),
            minimizes_on_launch=_bool_entry(entry, MINIMIZES_ON_LAUNCH_KEY),
        )
        order = _parse_int(entry.get("X-Kasual-Order"), ORDER_DEFAULT)
        return order, app

    def to_desktop_entry(self, order: int) -> dict[str, str]:
        """Inverse of :meth:`from_desktop_entry`. Emits a key only when non-default,
        so a from→to→from round-trip is stable."""
        entry: dict[str, str] = {
            "Type": "Application",
            "Name": self.name,
            "Exec": _join_exec(self.command, self.args),
        }
        if self.icon_theme is not None:
            entry["Icon"] = self.icon_theme
        if self.icon is not None:
            entry["X-Kasual-Icon"] = self.icon
        if self.wm_class is not None:
            entry["StartupWMClass"] = self.wm_class
        if self.color != App.color:
            entry["X-Kasual-Color"] = self.color
        if self.recall_menu_trigger != GlobalTrigger.NOT_CHOSEN:
            entry[RECALL_TRIGGER_KEY] = self.recall_menu_trigger
        if self.minimizes_on_launch:
            entry[MINIMIZES_ON_LAUNCH_KEY] = "true"
        if self.launch_hide_grace_ms:
            entry["X-Kasual-HideGraceMs"] = str(self.launch_hide_grace_ms)
        if self.env:
            entry["X-Kasual-Env"] = ";".join(f"{k}={v}" for k, v in self.env.items())
        if self.categories:
            entry["Categories"] = ";".join(self.categories) + ";"
        entry["X-Kasual-Order"] = str(order)
        return entry

    def entry_changes_since(self, before: "App") -> dict[str, str | None]:
        """What to write into the tile's entry, None standing for a key to drop."""
        old, new = before.to_desktop_entry(ORDER_DEFAULT), self.to_desktop_entry(ORDER_DEFAULT)
        return {key: new.get(key) for key in {**old, **new} if old.get(key) != new.get(key)}


def _former_home_hold(command: str, args: Sequence[str]) -> TileTrigger:
    if PureWindowsPath(command).stem.lower() != _CLIENT_WITH_ITS_OWN_HOME_MENU:
        return Trigger.HOME_HOLD
    opens_a_game = any(_STEAM_RUNGAMEID.search(token) for token in args)
    return GlobalTrigger.NOT_CHOSEN if opens_a_game else GlobalTrigger.LEAVING_HOME


def _bool_entry(entry: Mapping[str, str], key: str) -> bool:
    return (entry.get(key) or "").strip().lower() == "true"


def _str_entry(entry: Mapping[str, str], key: str) -> str | None:
    return (entry.get(key) or "").strip() or None


def _parse_exec(exec_str: str) -> "tuple[str | None, list[str]]":
    """Split a desktop ``Exec`` value into (command, args), dropping field codes."""
    cleaned: list[str] = []
    for token in shlex.split(exec_str):
        if token in _FIELD_CODES:
            continue
        cleaned.append(token.replace("%%", "%"))
    if not cleaned:
        return None, []
    return cleaned[0], cleaned[1:]


def _join_exec(command: str, args: tuple[str, ...]) -> str:
    """Inverse of :func:`_parse_exec`; quotes each token to survive its shlex.split."""
    return " ".join(shlex.quote(token) for token in (command, *args))


def _parse_env(raw: str | None) -> dict:
    """Parse ``X-Kasual-Env`` (``KEY1=val1;KEY2=val2``) into a dict."""
    env: dict[str, str] = {}
    if not raw:
        return env
    for part in raw.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        key, _, value = part.partition("=")
        key = key.strip()
        if key:
            env[key] = value
    return env


def _parse_categories(raw: str | None) -> tuple[str, ...]:
    """Parse a freedesktop ``Categories`` value, dropping the trailing empty field."""
    if not raw:
        return ()
    return tuple(part for part in (p.strip() for p in raw.split(";")) if part)


def _parse_int(raw: str | None, default: int) -> int:
    try:
        return int(raw.strip())
    except (ValueError, AttributeError):
        return default
