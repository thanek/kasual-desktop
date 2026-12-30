"""Which Lutris installs belong on its shelf, and the tile that launches one."""

from collections.abc import Iterable
from dataclasses import dataclass

from domain.provisioning.game_library import GameShelf, InstalledGame, Launcher, game_shelf, safe_in_filename

LUTRIS = Launcher("Lutris", "fa5s.otter", "#d67d00", "lutris:rungameid/")

_LISTED_IN_THE_STEAM_LIBRARY = "steam"


@dataclass(frozen=True)
class LutrisInstall:
    game_id: int
    slug:    str
    name:    str
    runner:  str
    lutris:  tuple[str, ...] = ("lutris",)
    hidden:  bool = False
    artwork: str | None = None


def lutris_shelf(installs: Iterable[LutrisInstall]) -> GameShelf:
    return game_shelf(LUTRIS, (_installed_game(install) for install in installs
                               if not install.hidden and install.runner != _LISTED_IN_THE_STEAM_LIBRARY))


def _installed_game(install: LutrisInstall) -> InstalledGame:
    command, *lutris_args = install.lutris
    return InstalledGame(
        key=f"lutris_{safe_in_filename(install.slug)}",
        name=install.name,
        command=command,
        args=(*lutris_args, f"{LUTRIS.game_url}{install.game_id}"),
        artwork=install.artwork,
    )
