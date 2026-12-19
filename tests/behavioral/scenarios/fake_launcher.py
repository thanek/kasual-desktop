"""Tile → a launcher window from outside KD's process tree → the pad on it → a fullscreen game → the Home menu → Close."""

from tests.behavioral.fake_game import TILE_ID
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.session import Scenario, Session


def _body(session: Session) -> None:
    kd, pad = session.kd, session.pad
    game = FakeGame(session)

    shell.launch_tile(kd, pad, TILE_ID)
    game.get_past_the_launcher()

    game.wait_fullscreen()
    shell.check_kd_ceded(kd)
    shell.expect_foreground(kd, game.name)
    shell.check_home_menu_over_game(kd, pad, game)
    game.close_from_the_home_menu()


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
