"""Tile → the launcher → the fullscreen game over a launcher that stays → B quits the game back to the launcher, with KD still beneath it → the Home menu closes the whole app."""

from tests.behavioral.fake_game import LAUNCHER_STAYS, LAUNCHER_TITLE, TILE_ID
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.session import Scenario, Session


def _body(session: Session) -> None:
    kd, pad = session.kd, session.pad
    game = FakeGame(session, mode=LAUNCHER_STAYS)

    shell.launch_tile(kd, pad, TILE_ID)
    game.get_past_the_launcher()

    game.wait_fullscreen()
    shell.check_kd_ceded(kd)
    shell.expect_foreground(kd, game.name)

    game.quit_the_game_to_the_launcher()
    game.wait_game_gone_launcher_left()
    shell.check_kd_sunk_below(kd, f'{LAUNCHER_TITLE} left behind')
    game.check_launcher_focused_again()
    shell.expect_foreground(kd, game.name)

    shell.open_home_menu(kd, pad, hold=True)
    game.close_from_the_home_menu()


SCENARIO = Scenario(
    name='fake_launcher_stays',
    title='launch the fake game whose launcher stays under the game: the game fullscreen, '
          'B quits it back to the launcher, which finds KD still beneath it and gets the '
          'focus; then the Home Menu closes the launcher and all',
    body=_body,
    requires=(
        require.window_source(),
        require.tile(TILE_ID),
    ),
)
