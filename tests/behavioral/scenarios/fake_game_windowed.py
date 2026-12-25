"""Fake game tile → launcher → a plain game window, KD beneath it → fullscreen → closed."""

from tests.behavioral.fake_game import GAME_TITLE, WINDOWED_FIRST
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.fake_game_scenario import fake_game_scenario, play_then_close
from tests.behavioral.harness.session import Session


def _play(session: Session, game: FakeGame) -> None:
    game.get_past_the_launcher()
    game.wait_windowed_game()
    shell.check_kd_sunk_below(session.kd, f'plain {GAME_TITLE} window')
    game.check_windowed_game_focused()
    play_then_close(session, game)


SCENARIO = fake_game_scenario(
    name='fake_game_windowed',
    title='launch the fake game that opens in a plain window and goes fullscreen later',
    mode=WINDOWED_FIRST,
    play=_play,
)
