"""Whether the launched app holds the screen as the compositor sees it, not as KD does."""

from __future__ import annotations

import time
from collections.abc import Callable

from tests.behavioral.harness import timeouts
from tests.behavioral.harness.report import report
from tests.behavioral.harness.window_source import WindowSource, find


def _holding_window(stack: list[dict], app_id: str) -> dict | None:
    return next((w for w in find(stack, app_id=app_id, fullscreen=True)
                 if w['focused'] and not w.get('minimized', False)), None)


def _holds(event: dict, app_id: str) -> bool:
    return _holding_window(event['stack'], app_id) is not None


def _holds_beneath_kd(event: dict, app_id: str) -> bool:
    return _holds(event, app_id) or any(
        w.get('right_beneath_kd', False) for w in find(event['stack'], app_id=app_id, fullscreen=True))


def _wait_for_the_app_to_take_the_screen(windows: WindowSource, app_id: str) -> bool:
    windows.catch_up()
    if _holds({'stack': windows.last_stack()}, app_id):
        return True
    try:
        windows.wait_for(lambda e: _holds(e, app_id), timeouts.CEDE,
                         f'{app_id} fullscreen and focused')
    except TimeoutError:
        return False
    return True


def _window_state(stack: list[dict], app_id: str) -> tuple:
    return tuple(sorted((w['id'], w['focused'], bool(w['fullscreen'] or w['covers_screen']),
                         w.get('minimized', False))
                        for w in find(stack, app_id=app_id)))


def wait_until_settled(windows: WindowSource, app_id: str) -> None:
    """Hand the game the Home hold only once its windows stay put: an engine still
    switching modes takes a menu opening over it as a reason to drop the screen."""
    deadline = time.monotonic() + timeouts.GAME_SETTLES
    windows.catch_up()
    while (remaining := deadline - time.monotonic()) > 0:
        stack = windows.last_stack()
        state = _window_state(stack, app_id)
        holding = _holds({'stack': stack}, app_id)
        try:
            windows.wait_for(lambda e: _window_state(e['stack'], app_id) != state,
                             min(timeouts.GAME_QUIET, remaining) if holding else remaining,
                             f'{app_id} to settle on the screen')
        except TimeoutError:
            return


def _keeps_it(windows: WindowSource, app_id: str,
              watched_s: float = timeouts.STILL_ON_SCREEN,
              holds: Callable[[dict, str], bool] = _holds) -> bool:
    try:
        windows.wait_for(lambda e: not holds(e, app_id), watched_s,
                         f'nothing to take the screen from {app_id}')
    except TimeoutError:
        return True
    return False


def _who_has_it(windows: WindowSource, app_id: str) -> str:
    stack = windows.last_stack()
    mine = find(stack, app_id=app_id)
    if not mine:
        return 'its window is gone'
    window = mine[0]
    holder = next((w for w in stack if w['focused']), None)
    focus = (f'{holder["title"]!r} ({holder["app_id"]}) has the focus' if holder
             else 'no window has the focus — a KD surface kept it?')
    return (f'fullscreen={window["fullscreen"] or window["covers_screen"]} '
            f'focused={window["focused"]} minimized={window.get("minimized")}; {focus}')


def check_app_keeps_screen(windows: WindowSource, app_id: str, under: str,
                           watched_s: float = timeouts.STILL_ON_SCREEN) -> None:
    what = f'the game holds the screen under the {under}'
    windows.catch_up()
    if (not _holds_beneath_kd({'stack': windows.last_stack()}, app_id)
            or not _keeps_it(windows, app_id, watched_s, _holds_beneath_kd)):
        report(what, 'FAIL', _who_has_it(windows, app_id))
        return
    report(what, 'PASS')


def check_app_holds_screen(windows: WindowSource, app_id: str) -> None:
    what = f'{app_id} holds the screen, so the DE panels stay hidden'
    if not _wait_for_the_app_to_take_the_screen(windows, app_id):
        report(what, 'FAIL', f'never fullscreen with the focus: {_who_has_it(windows, app_id)}')
        return
    if not _keeps_it(windows, app_id):
        report(what, 'FAIL', f'lost it right after: {_who_has_it(windows, app_id)}')
        return
    report(what, 'PASS')
