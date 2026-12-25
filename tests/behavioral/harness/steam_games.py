from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from tests.behavioral.harness import requirements as require
from tests.behavioral.harness.game import SteamGame

if TYPE_CHECKING:
    from tests.behavioral.harness.session import Session


@dataclass(frozen=True)
class TestGame:
    key: str
    name: str
    appid: str
    tile_id: str
    tile_color: str
    needs: tuple[require.Requirement, ...] = ()

    @property
    def steam_url(self) -> str:
        return f'steam://rungameid/{self.appid}'

    def claim(self, session: Session) -> SteamGame:
        return SteamGame(session, self.appid)

    def installed(self) -> require.Requirement:
        return require.manual(f'Steam is logged in, and {self.name} is installed')

    def among_recent_games_on_big_picture(self) -> require.Requirement:
        return require.manual(f'{self.name} is among the recent games on Big Picture\'s '
                              'home page — the row the run walks')


SHEEPY = TestGame(
    key='sheepy',
    name='Sheepy: A Short Adventure',
    appid='1448600',
    tile_id='Sheepy',
    tile_color='#4D7C0F',
)

_W3_APPID = '292030'
_SKIPS_THE_RED_LAUNCHER = '--launcher-skip'

WITCHER_3 = TestGame(
    key='w3',
    name='The Witcher 3: Wild Hunt',
    appid=_W3_APPID,
    tile_id='The Witcher 3',
    tile_color='#155E75',
    needs=(
        require.steam_launch_option(
            _W3_APPID, _SKIPS_THE_RED_LAUNCHER,
            f'The Witcher 3 starts without its RED Launcher ({_SKIPS_THE_RED_LAUNCHER} '
            'in its Steam launch options) — the fake_game_* scenarios cover what '
            'the launcher used to'),
    ),
)

GAMES = {game.key: game for game in (SHEEPY, WITCHER_3)}

_chosen = SHEEPY


def choose(key: str) -> None:
    global _chosen
    _chosen = GAMES[key]


def chosen() -> TestGame:
    return _chosen
