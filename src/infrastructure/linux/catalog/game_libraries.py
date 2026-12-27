"""Where Steam and Heroic keep their games on Linux."""

from pathlib import Path

from infrastructure.common.catalog.heroic_library import HeroicConfig, HeroicLibrary
from infrastructure.common.catalog.steam_library import SteamLibrary

_STEAM_ROOTS = (
    ".local/share/Steam",
    ".steam/steam",
    ".var/app/com.valvesoftware.Steam/.local/share/Steam",
    "snap/steam/common/.local/share/Steam",
)
_NATIVE_HEROIC = HeroicConfig(Path.home() / ".config" / "heroic", ("heroic",))
_FLATPAK_HEROIC = HeroicConfig(
    Path.home() / ".var" / "app" / "com.heroicgameslauncher.hgl" / "config" / "heroic",
    ("flatpak", "run", "com.heroicgameslauncher.hgl"),
)


def steam_library() -> SteamLibrary:
    return SteamLibrary([Path.home() / root for root in _STEAM_ROOTS])


def heroic_library() -> HeroicLibrary:
    return HeroicLibrary((_NATIVE_HEROIC, _FLATPAK_HEROIC))
