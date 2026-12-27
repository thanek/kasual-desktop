import sys

from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell, steam_games, steam_guide
from tests.behavioral.harness.game import SteamGame, hud_configured, warm_up_steam
from tests.behavioral.harness.report import report
from tests.behavioral.harness.session import Scenario, Session

GAME = steam_games.chosen()


def _check_the_hud_reaches_the_game(game: SteamGame, window: dict) -> None:
    game.check_hud_attached(window)
    if sys.platform != 'win32':
        game.check_hud_not_overridden(window)


def _step_the_hud_level_and_back(session: Session) -> None:
    step = -1 if shell.hud_level(session.kd) else +1
    shell.step_hud_level(session.kd, session.pad, step)
    shell.step_hud_level(session.kd, session.pad, -step)


def _note_the_hud_left_unchecked() -> None:
    report('the HUD', 'INFO',
           'not checked: no HUD to read: MangoHud is not configured (Linux), RTSS is not running (Windows)')


def _body(session: Session) -> None:
    game = GAME.claim(session)
    hud = hud_configured()

    warm_up_steam(hud)
    shell.expect_home_view(session.kd)
    shell.launch_tile(session.kd, session.pad, GAME.tile_id)

    window = game.wait_fullscreen()
    game.check_process(window)
    if hud:
        _check_the_hud_reaches_the_game(game, window)
    shell.check_kd_ceded(session.kd)

    shell.check_home_menu_over_game(session.kd, session.pad, game)
    if hud:
        _step_the_hud_level_and_back(session)
    else:
        _note_the_hud_left_unchecked()
        shell.expect_no_hud_card(session.kd, 'game')
    if sys.platform == 'win32':
        steam_guide.expect_each_hold_to_open_one_menu(session.kd, session.pad)


SCENARIO = Scenario(
    name='steam_game',
    title=f'launch {GAME.name} from its tile (Steam warmed in the background first); '
          'recall the Home Menu over it and step the HUD where there is one (MangoHud, RTSS)',
    body=_body,
    requires=(
        require.window_source(),
        require.steam_client(),
        GAME.installed(),
        *GAME.needs,
        require.tile(GAME.tile_id),
    ),
)
