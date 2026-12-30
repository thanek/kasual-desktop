"""The stores a game is opened through: how each addresses its games and marks their windows."""

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from urllib.parse import parse_qs, unquote, urlsplit

HEROIC_CLIENT = "heroic"
EPIC_CLIENT = "epicgameslauncher"


@dataclass(frozen=True)
class GameStore:
    name:               str
    glyph:              str
    color:              str
    game_url:           str
    client_window_keys: tuple[str, ...]
    identity_prefix:    str
    game_at:            Callable[[str, str], str | None]
    launch_client:      str | None = None

    @property
    def scheme(self) -> str:
        return self.game_url.partition(":")[0]

    def game_identity(self, game: str) -> str:
        return f"{self.identity_prefix}_{game.strip()}".lower()

    def game_address(self, args: Iterable[str]) -> str | None:
        return next((arg for arg in args if arg.startswith(self.game_url)), None)

    def game_opened_by(self, args: Iterable[str], tile_name: str) -> str | None:
        address = self.game_address(args)
        return self.game_at(address, tile_name) if address is not None else None

    def is_addressed_by(self, args: Iterable[str]) -> bool:
        return any(arg.startswith(f"{self.scheme}:") for arg in args)


def _steam_app_id(url: str, _tile_name: str) -> str | None:
    found = re.search(r"rungameid/(\d+)", url)
    return found[1] if found else None


def _heroic_app_name(url: str, _tile_name: str) -> str | None:
    return next(iter(parse_qs(urlsplit(url).query).get("appName", ())), None)


def _epic_app_name(url: str, _tile_name: str) -> str | None:
    return unquote(urlsplit(url).path).rpartition(":")[2].strip("/") or None


def _lutris_game_name(_url: str, tile_name: str) -> str:
    return tile_name


STEAM = GameStore(
    "Steam", "fa5b.steam", "#1b2838", "steam://rungameid/",
    client_window_keys=("steam",),
    identity_prefix="steam_app", game_at=_steam_app_id)
HEROIC = GameStore(
    "Heroic", "fa5s.gamepad", "#191409", "heroic://launch",
    client_window_keys=(HEROIC_CLIENT, "com.heroicgameslauncher.hgl"),
    identity_prefix="heroic_app", game_at=_heroic_app_name, launch_client=HEROIC_CLIENT)
LUTRIS = GameStore(
    "Lutris", "fa5s.otter", "#d67d00", "lutris:rungameid/",
    client_window_keys=("lutris", "net.lutris.lutris"),
    identity_prefix="lutris_game", game_at=_lutris_game_name)
EPIC = GameStore(
    "Epic Games", "fa5s.store", "#2a2a2a", "com.epicgames.launcher://apps/",
    client_window_keys=(EPIC_CLIENT,),
    identity_prefix="epic_app", game_at=_epic_app_name, launch_client=EPIC_CLIENT)
GAME_STORES = (STEAM, HEROIC, LUTRIS, EPIC)
