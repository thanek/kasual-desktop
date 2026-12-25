"""A scenario made of one way the fake game can behave: its tile, its launch, its way out."""

from collections.abc import Callable

from tests.behavioral.fake_game import tile_for
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.fake_game import FakeGame
from tests.behavioral.harness.session import Scenario, Session


def play_then_close(session: Session, game: FakeGame) -> None:
    game.wait_fullscreen()
    shell.check_kd_ceded(session.kd)
    shell.expect_foreground(session.kd, game.name)
    shell.check_home_menu_over_game(session.kd, session.pad, game)
    game.close_from_the_home_menu()


def fake_game_scenario(name: str, title: str, mode: str,
                       play: Callable[[Session, FakeGame], None]) -> Scenario:
    tile = tile_for(mode)

    def body(session: Session) -> None:
        game = FakeGame(session, tile)
        shell.launch_tile(session.kd, session.pad, tile.tile_id)
        play(session, game)

    return Scenario(
        name=name,
        title=title,
        body=body,
        requires=(require.window_source(), require.tile(tile.tile_id)),
    )
