"""The Witcher 3 as the one Steam game the scenarios play, RED Launcher included."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from tests.behavioral.harness.game import SteamGame, steam_prefixes, windows_program_runs
from tests.behavioral.harness.kd_client import KDClient
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.session import Session

NAME = 'The Witcher 3: Wild Hunt'
APPID = '292030'
TILE_ID = 'The Witcher 3'
LAUNCHER = 'RED Launcher'
EXECUTABLE = 'witcher3.exe'
LAUNCHER_EXECUTABLE = 'REDlauncher.exe'

_LAUNCHER_TAKES_FOCUS_S = 2
_LAUNCHER_LOCK = Path('pfx/drive_c/users/steamuser/AppData/Local/Programs/CD Projekt Red/'
                      'REDlauncher/locks/REDlauncher.exe.lock')


def claim_game(session: Session) -> SteamGame:
    game = SteamGame(session, APPID)
    _drop_the_lock_of_a_killed_launcher()
    return game


def _drop_the_lock_of_a_killed_launcher() -> None:
    if windows_program_runs(LAUNCHER_EXECUTABLE):
        return
    for prefix in steam_prefixes(APPID):
        lock = prefix / _LAUNCHER_LOCK
        if lock.exists():
            lock.unlink()
            report(f'no leftover {LAUNCHER} lock', 'WARN',
                   'a killed launcher left one behind — removed, or the next launcher '
                   'would take it for a live instance and start the game twice')


def get_past_the_launcher(session: Session, game: SteamGame,
                          judge_kd: Callable[[KDClient, str], None],
                          timeout_s: float | None = None) -> None:
    launcher = game.wait_plain_window(LAUNCHER, timeout_s)
    if launcher is None:
        raise ScenarioAborted(f'the {LAUNCHER} never mapped')
    judge_kd(session.kd, LAUNCHER)
    time.sleep(_LAUNCHER_TAKES_FOCUS_S)
    game.activate_launcher(LAUNCHER, launcher, EXECUTABLE)
