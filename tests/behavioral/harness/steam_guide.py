"""What Steam made of the Guide button, by its own log (Windows, where nobody can grab the pad)."""

import os

from tests.behavioral.harness import shell
from tests.behavioral.harness.game import STEAM_DIR, _await
from tests.behavioral.harness.kd_client import KDClient
from tests.behavioral.harness.pads import VirtualPad
from tests.behavioral.harness.report import report

_LOG = STEAM_DIR / 'logs' / 'controller_ui.txt'
_ANSWERED = 'Guide button sent to JS'
_IGNORED = 'Guide button skipped due to length'
_STEAM_WRITES_ITS_LOG_S = 5.0
_HOLD_STEAM_STILL_ANSWERS_S = 1.1


class GuideLog:
    def __init__(self) -> None:
        self._offset = os.path.getsize(_LOG)

    def _appended(self) -> str:
        with open(_LOG, 'rb') as log:
            log.seek(self._offset)
            return log.read().decode('utf-8', 'replace')

    def answered(self) -> bool:
        return _ANSWERED in self._appended()

    def ignored(self) -> bool:
        return _IGNORED in self._appended()


def expect_each_hold_to_open_one_menu(kd: KDClient, pad: VirtualPad) -> None:
    """Not for the first Guide press in a game since Steam started: Steam answers that one
    as it goes down, however long it is then held, and KD closes the menu it opened."""
    shell.pick_menu_action(kd, pad, shell.RETURN_TO_APP)
    _expect_only_steam_answers_a_shorter_hold(kd, pad)
    _expect_only_kd_answers_the_hold(kd, pad)


def _expect_only_steam_answers_a_shorter_hold(kd: KDClient, pad: VirtualPad) -> None:
    log = GuideLog()
    pad.hold_home(_HOLD_STEAM_STILL_ANSWERS_S)
    answered = _await(log.answered, _STEAM_WRITES_ITS_LOG_S)
    menu_open = kd.snapshot()['home_menu']['open']
    report('a shorter hold is for Steam alone', 'PASS' if answered and not menu_open else 'FAIL',
           f'{_HOLD_STEAM_STILL_ANSWERS_S} s: Steam {"answered" if answered else "did not answer"}, '
           f'the Home menu is {"open" if menu_open else "closed"}')


def _expect_only_kd_answers_the_hold(kd: KDClient, pad: VirtualPad) -> None:
    log = GuideLog()
    shell.open_home_menu(kd, pad, hold=True)
    ignored = _await(log.ignored, _STEAM_WRITES_ITS_LOG_S) and not log.answered()
    report('the Home hold is for KD alone', 'PASS' if ignored else 'FAIL',
           'Steam skipped it due to its length' if ignored else 'Steam did not log it as skipped')
