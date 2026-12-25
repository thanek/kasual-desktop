"""Fake game tile → the game over its launcher → back to the launcher → both closed."""

from tests.behavioral.fake_game import LAUNCHER_STAYS, LAUNCHER_TITLE
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.fake_game_scenario import fake_game_scenario
from tests.behavioral.harness.session import Session


def _play(session: Session, game: FakeGame) -> None:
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


SCENARIO = fake_game_scenario(
    name='fake_game_launcher_stays',
    title='launch the fake game whose launcher stays under it, quit back to the launcher, '
          'then close that from the Home Menu',
    mode=LAUNCHER_STAYS,
    play=_play,
)
