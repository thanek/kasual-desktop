"""Games a launcher has installed, offered as a shelf of their own when adding apps."""

from collections.abc import Iterable
from dataclasses import dataclass

from domain.catalog.app import App, ORDER_DEFAULT
from domain.provisioning.candidate import CandidateApp


@dataclass(frozen=True)
class GameShelf:
    launcher: str
    games:    list[CandidateApp]


@dataclass(frozen=True)
class Launcher:
    name:     str
    glyph:    str
    color:    str
    game_url: str


@dataclass(frozen=True)
class InstalledGame:
    key:     str
    name:    str
    command: str
    args:    tuple[str, ...]
    artwork: str | None = None


def game_shelf(launcher: Launcher, games: Iterable[InstalledGame]) -> GameShelf:
    alphabetically = sorted(games, key=lambda game: game.name.casefold())
    return GameShelf(launcher.name, [game_tile(launcher, game) for game in alphabetically])


def game_tile(launcher: Launcher, game: InstalledGame) -> CandidateApp:
    return CandidateApp(
        key=game.key,
        app=App(
            name=game.name,
            command=game.command,
            args=game.args,
            icon=launcher.glyph,
            icon_theme=game.artwork,
            color=launcher.color,
            categories=("Game",),
        ),
        order=ORDER_DEFAULT,
        default_selected=False,
    )
