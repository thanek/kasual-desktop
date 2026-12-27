"""Where Steam and Heroic keep their games on Windows."""

import os
from pathlib import Path

from infrastructure.common.catalog.heroic_library import HeroicConfig, HeroicLibrary
from infrastructure.common.catalog.steam_library import SteamLibrary
from infrastructure.windows.steam import steam_dir


def steam_library() -> SteamLibrary:
    root = steam_dir()
    return SteamLibrary([root] if root is not None else [])


def heroic_library() -> HeroicLibrary:
    roaming = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    return HeroicLibrary([HeroicConfig(roaming / "heroic", ("heroic",))])
