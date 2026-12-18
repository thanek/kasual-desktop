"""Tile → a launcher window from outside KD's process tree → the pad on it → a fullscreen game → the Home menu → Close."""

from tests.behavioral.fake_game import LAUNCHER_TITLE, TILE_ID
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.session import Scenario, Session


def _get_past_the_launcher(session: Session, game: FakeGame) -> None:
    launcher = game.wait_launcher()
    game.check_outside_kd_process_tree(launcher)
    shell.check_kd_sunk_below(session.kd, LAUNCHER_TITLE)
    game.press_play()


def _close_it_from_the_home_menu(session: Session, game: FakeGame, name: str) -> None:
    shell.close_from_open_menu(session.kd, session.pad, about=name)
    game.expect_gone()
    shell.expect_home_view_restored(session.kd)


def _body(session: Session) -> None:
    kd, pad = session.kd, session.pad
    name = kd.tile_name(TILE_ID)
    game = FakeGame(session)

    shell.launch_tile(kd, pad, TILE_ID)
    _get_past_the_launcher(session, game)

    game.wait_fullscreen()
    shell.check_kd_ceded(kd)
    shell.expect_foreground(kd, name)
    shell.check_home_menu_over_game(kd, pad, game)
    _close_it_from_the_home_menu(session, game, name)


SCENARIO = Scenario(
    name='fake_launcher',
    title='launch the fake game from its tile: KD under its launcher window, A on the '
          'launcher, the game fullscreen, the Home Menu over it, then close it from there',
    body=_body,
    requires=(
        require.window_source(),
        require.tile(TILE_ID),
    ),
)
