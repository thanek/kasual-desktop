"""Tile → a borderless splash → the launcher that replaces it, a window KD did not see when the app first showed up → the pad on it → the fullscreen game → the Home menu → Close."""

from tests.behavioral.fake_game import SPLASH_FIRST, SPLASH_TITLE, TILE_ID
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.session import Scenario, Session


def _body(session: Session) -> None:
    kd, pad = session.kd, session.pad
    game = FakeGame(session, mode=SPLASH_FIRST)

    shell.launch_tile(kd, pad, TILE_ID)
    game.wait_splash()
    shell.check_kd_sunk_below(kd, SPLASH_TITLE)
    game.get_past_the_launcher()

    game.wait_fullscreen()
    shell.check_kd_ceded(kd)
    shell.expect_foreground(kd, game.name)
    shell.check_home_menu_over_game(kd, pad, game)
    game.close_from_the_home_menu()


SCENARIO = Scenario(
    name='fake_launcher_splash',
    title='launch the fake game that shows a borderless splash for three seconds before its '
          'launcher: KD sunk under the splash, then under the launcher that replaces it, A '
          'on the launcher with the focus, the game fullscreen, the Home Menu over it, Close',
    body=_body,
    requires=(
        require.window_source(),
        require.tile(TILE_ID),
    ),
)
