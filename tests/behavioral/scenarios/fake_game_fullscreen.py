"""Fake game tile → launcher → straight to fullscreen → the Home Menu over it → closed."""

from tests.behavioral.fake_game import STRAIGHT_TO_FULLSCREEN
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.fake_game_scenario import fake_game_scenario, play_then_close
from tests.behavioral.harness.session import Session


def _play(session: Session, game: FakeGame) -> None:
    game.get_past_the_launcher()
    play_then_close(session, game)


SCENARIO = fake_game_scenario(
    name='fake_game_fullscreen',
    title='launch the fake game that goes from its launcher straight to fullscreen',
    mode=STRAIGHT_TO_FULLSCREEN,
    play=_play,
)
