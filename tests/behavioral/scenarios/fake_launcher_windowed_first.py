"""Tile → the launcher → a game that opens in a plain window and takes the whole screen by itself a while later → the Home menu → Close."""

from tests.behavioral.fake_game import GAME_TITLE, TILE_ID, WINDOWED_FIRST
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.session import Scenario, Session


def _body(session: Session) -> None:
    kd, pad = session.kd, session.pad
    game = FakeGame(session, mode=WINDOWED_FIRST)

    shell.launch_tile(kd, pad, TILE_ID)
    game.get_past_the_launcher()

    game.wait_windowed_game()
    shell.check_kd_sunk_below(kd, f'plain {GAME_TITLE} window')
    game.check_windowed_game_focused()

    game.wait_fullscreen()
    shell.check_kd_ceded(kd)
    shell.expect_foreground(kd, game.name)
    shell.check_home_menu_over_game(kd, pad, game)
    game.close_from_the_home_menu()


SCENARIO = Scenario(
    name='fake_launcher_windowed_first',
    title='launch the fake game whose title screen opens in a plain window and goes '
          'fullscreen by itself: KD stays sunk under the plain window, which gets the focus, '
          'then cedes the screen to the fullscreen game; the Home Menu over it, then Close',
    body=_body,
    requires=(
        require.window_source(),
        require.tile(TILE_ID),
    ),
)
