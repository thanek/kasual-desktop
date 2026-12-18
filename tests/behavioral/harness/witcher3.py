"""The Witcher 3 as the one Steam game the scenarios play, started without its RED Launcher."""

from __future__ import annotations

from tests.behavioral.harness import requirements as require
from tests.behavioral.harness.game import SteamGame
from tests.behavioral.harness.session import Session

NAME = 'The Witcher 3: Wild Hunt'
APPID = '292030'
TILE_ID = 'The Witcher 3'
SKIPS_THE_LAUNCHER = '--launcher-skip'


def claim_game(session: Session) -> SteamGame:
    return SteamGame(session, APPID)


def starts_without_its_launcher() -> require.Requirement:
    return require.steam_launch_option(
        APPID, SKIPS_THE_LAUNCHER,
        f'{NAME} starts without its RED Launcher ({SKIPS_THE_LAUNCHER} in its Steam '
        f'launch options) — fake_launcher covers what the launcher used to')
