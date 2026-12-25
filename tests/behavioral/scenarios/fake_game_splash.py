"""Fake game tile → a splash → the launcher that replaces it → the game → closed."""

from tests.behavioral.fake_game import SPLASH_FIRST, SPLASH_TITLE
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.fake_game_scenario import fake_game_scenario, play_then_close
from tests.behavioral.harness.session import Session


def _play(session: Session, game: FakeGame) -> None:
    game.wait_splash()
    shell.check_kd_sunk_below(session.kd, SPLASH_TITLE)
    game.get_past_the_launcher()
    play_then_close(session, game)


SCENARIO = fake_game_scenario(
    name='fake_game_splash',
    title='launch the fake game that shows a splash before its launcher',
    mode=SPLASH_FIRST,
    play=_play,
)
