"""Kasual Desktop → The Witcher 3 tile → a warm Steam → the RED Launcher → the game → the HUD."""

from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell, timeouts, witcher3
from tests.behavioral.harness.game import SteamGame, warm_up_steam
from tests.behavioral.harness.session import Scenario, Session


def _check_the_hud_reaches_the_game(game: SteamGame, window: dict) -> None:
    game.check_hud_attached(window)
    game.check_hud_not_overridden(window)


def _step_the_hud_level_and_back(session: Session, game: SteamGame) -> None:
    shell.check_home_menu_over_game(session.kd, session.pad, game)
    step = -1 if shell.hud_level(session.kd) else +1
    shell.step_hud_level(session.kd, session.pad, step)
    shell.step_hud_level(session.kd, session.pad, -step)


def _body(session: Session) -> None:
    game = SteamGame(session, witcher3.APPID)

    warm_up_steam()
    shell.expect_home_view(session.kd)
    shell.launch_tile(session.kd, session.pad, witcher3.TILE_ID)
    witcher3.get_past_the_launcher(session, game, shell.check_kd_below,
                                   timeouts.GAME_LAUNCH)

    window = game.wait_fullscreen()
    game.check_process(window)
    _check_the_hud_reaches_the_game(game, window)
    shell.check_kd_ceded(session.kd)

    _step_the_hud_level_and_back(session, game)


SCENARIO = Scenario(
    name='w3',
    title='launch The Witcher 3 from its tile (Steam warmed in the background first), past '
          'the RED Launcher; recall the Home Menu over it and step the HUD',
    body=_body,
    requires=(
        require.window_source(),
        require.command('steam'),
        require.mangohud_configured(),
        require.manual(f'Steam is logged in, and {witcher3.NAME} is installed'),
        require.tile(witcher3.TILE_ID),
    ),
)
