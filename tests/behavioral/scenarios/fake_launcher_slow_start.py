"""Tile → a launcher that maps only after KD stopped waiting for a window → the pad on it → a gap with no window while the game loads → the fullscreen game → the Home menu → Close."""

from tests.behavioral.fake_game import SLOW_START, TILE_ID
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.session import Scenario, Session


def _body(session: Session) -> None:
    kd, pad = session.kd, session.pad
    game = FakeGame(session, mode=SLOW_START)

    shell.launch_tile(kd, pad, TILE_ID)
    game.get_past_the_launcher()
    game.check_kd_stays_away_while_loading()

    game.wait_fullscreen()
    shell.check_kd_ceded(kd)
    shell.expect_foreground(kd, game.name)
    shell.check_home_menu_over_game(kd, pad, game)
    game.close_from_the_home_menu()


SCENARIO = Scenario(
    name='fake_launcher_slow_start',
    title='launch the fake game whose launcher maps eight seconds late, past the five KD '
          'waits for a window, and whose game loads three seconds with no window at all: '
          'KD sunk under the late launcher, A on it with the focus, KD off the screen '
          'through the gap, then the fullscreen game, the Home Menu over it, and Close',
    body=_body,
    requires=(
        require.window_source(),
        require.tile(TILE_ID),
    ),
)
