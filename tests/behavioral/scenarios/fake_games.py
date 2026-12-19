"""Every way the fake game can behave, each from a tile of its own, in one run: a launcher from outside KD's process tree, then the game; a mode that fails is cleaned up and the next one still runs."""

from collections.abc import Callable

from tests.behavioral.fake_game import (
    GAME_TITLE, LAUNCHER_STAYS, LAUNCHER_TITLE, SLOW_START, SPLASH_FIRST, SPLASH_TITLE,
    STRAIGHT_TO_FULLSCREEN, TILES, WINDOWED_FIRST, FakeTile,
)
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.session import Scenario, Session


def _the_game_then_close_it(session: Session, game: FakeGame) -> None:
    game.wait_fullscreen()
    shell.check_kd_ceded(session.kd)
    shell.expect_foreground(session.kd, game.name)
    shell.check_home_menu_over_game(session.kd, session.pad, game)
    game.close_from_the_home_menu()


def _straight_to_fullscreen(session: Session, game: FakeGame) -> None:
    game.get_past_the_launcher()
    _the_game_then_close_it(session, game)


def _windowed_first(session: Session, game: FakeGame) -> None:
    game.get_past_the_launcher()
    game.wait_windowed_game()
    shell.check_kd_sunk_below(session.kd, f'plain {GAME_TITLE} window')
    game.check_windowed_game_focused()
    _the_game_then_close_it(session, game)


def _slow_start(session: Session, game: FakeGame) -> None:
    game.get_past_the_launcher()
    game.check_kd_stays_away_while_loading()
    _the_game_then_close_it(session, game)


def _launcher_stays(session: Session, game: FakeGame) -> None:
    kd = session.kd
    game.get_past_the_launcher()
    game.wait_fullscreen()
    shell.check_kd_ceded(kd)
    shell.expect_foreground(kd, game.name)
    game.quit_the_game_to_the_launcher()
    game.wait_game_gone_launcher_left()
    shell.check_kd_sunk_below(kd, f'{LAUNCHER_TITLE} left behind')
    game.check_launcher_focused_again()
    shell.expect_foreground(kd, game.name)
    shell.open_home_menu(kd, session.pad, hold=True)
    game.close_from_the_home_menu()


def _splash_first(session: Session, game: FakeGame) -> None:
    game.wait_splash()
    shell.check_kd_sunk_below(session.kd, SPLASH_TITLE)
    game.get_past_the_launcher()
    _the_game_then_close_it(session, game)


_PLAYS: dict[str, Callable[[Session, FakeGame], None]] = {
    STRAIGHT_TO_FULLSCREEN: _straight_to_fullscreen,
    WINDOWED_FIRST: _windowed_first,
    SLOW_START: _slow_start,
    LAUNCHER_STAYS: _launcher_stays,
    SPLASH_FIRST: _splash_first,
}


def _play(session: Session, tile: FakeTile) -> None:
    report(f'── {tile.mode}', 'INFO', tile.name)
    game = FakeGame(session, tile)
    try:
        shell.launch_tile(session.kd, session.pad, tile.tile_id)
        _PLAYS[tile.mode](session, game)
    except ScenarioAborted as abort:
        report(f'{tile.mode} abandoned', 'INFO', str(abort))
        _back_home_after(session, game)
    except TimeoutError as exc:
        report(f'{tile.mode} abandoned', 'FAIL', f'a step gave up waiting: {exc}')
        _back_home_after(session, game)


def _back_home_after(session: Session, game: FakeGame) -> None:
    session.pad.back()
    game.shut_down()
    shell.await_no_foreground(session.kd)
    shell.expect_home_view_restored(session.kd)


def _body(session: Session) -> None:
    for tile in TILES:
        _play(session, tile)


SCENARIO = Scenario(
    name='fake_games',
    title='launch the fake game in every way it can behave, one tile each: straight to '
          'fullscreen, a plain window first, a late launcher and a gap with no window, a '
          'launcher that stays under the game, a splash first',
    body=_body,
    requires=(
        require.window_source(),
        *(require.tile(tile.tile_id) for tile in TILES),
    ),
)
