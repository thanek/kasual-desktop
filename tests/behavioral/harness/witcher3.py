"""The Witcher 3 as the one Steam game the scenarios play, RED Launcher included."""

from __future__ import annotations

import time
from collections.abc import Callable

from tests.behavioral.harness.game import SteamGame
from tests.behavioral.harness.kd_client import KDClient
from tests.behavioral.harness.report import ScenarioAborted
from tests.behavioral.harness.session import Session

NAME = 'The Witcher 3: Wild Hunt'
APPID = '292030'
TILE_ID = 'The Witcher 3'
LAUNCHER = 'RED Launcher'
EXECUTABLE = 'witcher3.exe'

_LAUNCHER_TAKES_FOCUS_S = 2


def get_past_the_launcher(session: Session, game: SteamGame,
                          judge_kd: Callable[[KDClient, str], None],
                          timeout_s: float | None = None) -> None:
    launcher = game.wait_plain_window(LAUNCHER, timeout_s)
    if launcher is None:
        raise ScenarioAborted(f'the {LAUNCHER} never mapped')
    judge_kd(session.kd, LAUNCHER)
    time.sleep(_LAUNCHER_TAKES_FOCUS_S)
    game.activate_launcher(LAUNCHER, launcher, EXECUTABLE)
