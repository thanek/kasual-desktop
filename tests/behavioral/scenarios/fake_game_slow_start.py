"""Fake game tile → a late launcher → a gap with no window, KD staying away → the game → closed."""

from tests.behavioral.fake_game import SLOW_START
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.fake_game_scenario import fake_game_scenario, play_then_close
from tests.behavioral.harness.session import Session


def _play(session: Session, game: FakeGame) -> None:
    game.get_past_the_launcher()
    game.check_kd_stays_away_while_loading()
    play_then_close(session, game)


SCENARIO = fake_game_scenario(
    name='fake_game_slow_start',
    title='launch the fake game whose launcher comes late and leaves a gap with no window',
    mode=SLOW_START,
    play=_play,
)
