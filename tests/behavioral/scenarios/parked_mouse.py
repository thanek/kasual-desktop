"""A mouse left resting over a library shelf must not steer the pad's focus: KD's own surfaces coming and going under it are no hover."""

from __future__ import annotations

from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell, timeouts
from tests.behavioral.harness.kd_client import KasualDesktopUnavailable, KDClient
from tests.behavioral.harness.navigation import focus_the_tiles
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.session import Scenario, Session
from tests.behavioral.harness.virtual_mouse import VirtualMouse
from tests.behavioral.harness.virtual_pad import VirtualPad

_SWEEP_XS = tuple(round(0.05 + 0.1 * column, 2) for column in range(10))
_SWEEP_YS = tuple(round(0.95 - 0.05 * row, 2) for row in range(14))
_HOVER_SETTLES_S = 0.3
_FOCUS_HOLDS_S = 1.5


def _no_shelf_to_park_over() -> str:
    try:
        shelves = KDClient().snapshot().get('shelves')
    except KasualDesktopUnavailable:
        return ''
    if shelves == 0:
        return 'Kasual Desktop shows no library shelf — no installed Steam, Heroic or Lutris game'
    return ''


def _park_over_a_shelf(kd: KDClient, mouse: VirtualMouse) -> None:
    for y in _SWEEP_YS:
        for x in _SWEEP_XS:
            mouse.place(x, y)
            try:
                snapshot = kd.wait_until(lambda s: s['focus']['zone'] == 'library',
                                         _HOVER_SETTLES_S, 'the hover to reach a shelf')
            except TimeoutError:
                continue
            report('mouse parked over a library shelf', 'PASS',
                   f'at ({x}, {y}) of the whole desktop, over {snapshot["focus"]["game"]!r}')
            return
    report('mouse parked over a library shelf', 'FAIL',
           f'swept {len(_SWEEP_XS)}×{len(_SWEEP_YS)} points over the lower two thirds of '
           'the whole desktop and the hover never reached a shelf')
    raise ScenarioAborted('nowhere to park the mouse')


def _pad_back_to_the_tiles(kd: KDClient, pad: VirtualPad) -> None:
    try:
        focus_the_tiles(kd, pad)
    except TimeoutError as exc:
        report('the pad brought the focus back to the tiles', 'FAIL', str(exc))
        raise ScenarioAborted('the focus never left the shelves') from exc
    report('the pad brought the focus back to the tiles', 'PASS')


def _expect_focus_stays_on_the_tiles(kd: KDClient, after: str) -> None:
    what = f'the focus stays on the tiles after {after}'
    try:
        moved = kd.wait_until(lambda s: s['focus']['zone'] != 'tiles', _FOCUS_HOLDS_S,
                              'the focus to leave the tiles')
    except TimeoutError:
        report(what, 'PASS')
        return
    focus = moved['focus']
    report(what, 'FAIL', f'it went to {focus["zone"]!r} (shelf {focus["shelf"]!r}, '
                         f'{focus["game"]!r}) — the resting mouse steered it')


def _open_and_close_the_tile_menu(kd: KDClient, pad: VirtualPad) -> None:
    pad.tile_menu()
    kd.wait_until(lambda s: s['tile_menu']['open'], timeouts.HOME_MENU, 'the tile popover')
    pad.back()
    kd.wait_until(lambda s: not s['tile_menu']['open'], timeouts.HOME_MENU,
                  'the tile popover to close')


def _unplug_and_plug_the_pad_back(session: Session) -> None:
    profile = session.pad.profile
    session.pad.close()
    shell.expect_minimized(session.kd)
    _expect_focus_stays_on_the_tiles(session.kd, 'KD hid with the pad gone')
    session.pad = VirtualPad(profile)
    shell.expect_home_view(session.kd)


def _body(session: Session) -> None:
    kd = session.kd
    mouse = VirtualMouse()
    session.add_cleanup(mouse.close)

    _park_over_a_shelf(kd, mouse)
    _pad_back_to_the_tiles(kd, session.pad)

    _unplug_and_plug_the_pad_back(session)
    _expect_focus_stays_on_the_tiles(kd, 'KD came back with the pad')

    _open_and_close_the_tile_menu(kd, session.pad)
    _expect_focus_stays_on_the_tiles(kd, 'the tile menu closed')

    _unplug_and_plug_the_pad_back(session)
    _expect_focus_stays_on_the_tiles(kd, 'KD came back with the pad again')


SCENARIO = Scenario(
    name='parked_mouse',
    title='a mouse resting over a library shelf leaves the pad focus on the tiles while KD '
          'hides with its pad gone and comes back with it, and while the tile menu of the '
          'shown-again Desktop opens and closes',
    body=_body,
    unsupported_when=_no_shelf_to_park_over,
    requires=(
        require.tiles(at_least=1),
        require.manual('nobody touches the mouse during the run — in a virtual machine, '
                       'keep the host pointer off its window'),
    ),
)
