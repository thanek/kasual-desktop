"""Pads other than an Xbox one drive the Desktop: byte-range sticks, joystick-style buttons, a d-pad on the stick axes."""

from __future__ import annotations

from collections.abc import Callable

from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell, timeouts
from tests.behavioral.harness.kd_client import KDClient
from tests.behavioral.harness.report import report
from tests.behavioral.harness.session import Scenario, Session
from tests.behavioral.harness.virtual_pad import (
    DUALSHOCK_4, EIGHTBITDO_PRO_2_D_MODE, GENERIC_ANALOG, GENERIC_DIGITAL, LOGITECH_F310_D_MODE,
    PadProfile, VirtualPad,
)

PROFILES = (
    DUALSHOCK_4, GENERIC_ANALOG, GENERIC_DIGITAL, LOGITECH_F310_D_MODE, EIGHTBITDO_PRO_2_D_MODE,
)


def _swap_in(session: Session, profile: PadProfile) -> VirtualPad:
    session.pad.close()
    shell.expect_minimized(session.kd)
    session.pad = VirtualPad(profile)
    report(f'{profile.name} plugged in', 'PASS', session.pad.device_path)
    shell.expect_home_view(session.kd)
    return session.pad


def _focus_the_tiles(kd: KDClient, pad: VirtualPad) -> dict:
    snapshot = kd.snapshot()
    if snapshot['focus']['zone'] == 'tiles':
        return snapshot
    pad.down()
    return kd.wait_until(lambda s: s['focus']['zone'] == 'tiles',
                         timeouts.TILE_FOCUS, 'the pad putting the focus on the tiles')


def _expect_the_cursor_moves(kd: KDClient, pad: VirtualPad, control: str,
                             left: Callable[[], None], right: Callable[[], None]) -> None:
    what = f'{pad.profile.name}: the {control} moves the tile cursor'
    try:
        snapshot = _focus_the_tiles(kd, pad)
    except TimeoutError:
        report(what, 'FAIL', 'the d-pad never put the focus on the tiles')
        return

    before = snapshot['focus']['tile_index']
    on_the_last_tile = before == len(snapshot['tiles']) - 1
    left() if on_the_last_tile else right()

    try:
        moved = kd.wait_until(lambda s: s['focus']['tile_index'] != before,
                              timeouts.TILE_FOCUS, 'the tile cursor to move')
    except TimeoutError:
        report(what, 'FAIL', f'the cursor stayed on tile {before}')
        return
    report(what, 'PASS', f'tile {before} → {moved["focus"]["tile_index"]}')


def _expect_north_opens_and_east_closes_the_tile_menu(kd: KDClient, pad: VirtualPad) -> None:
    first_tile = kd.snapshot()['tiles'][0]['app_id']
    shell.open_tile_menu(kd, pad, first_tile)
    pad.back()
    what = f'{pad.profile.name}: the east button closes the tile menu'
    try:
        kd.wait_until(lambda s: not s['tile_menu']['open'], timeouts.HOME_MENU,
                      'the tile popover to close')
    except TimeoutError:
        report(what, 'FAIL', 'the popover stayed open')
        return
    report(what, 'PASS', 'popover closed')


def _body(session: Session) -> None:
    for profile in PROFILES:
        pad = _swap_in(session, profile)
        _expect_the_cursor_moves(session.kd, pad, 'd-pad', pad.left, pad.right)
        if profile.stick is not None:
            _expect_the_cursor_moves(session.kd, pad, 'left stick',
                                     pad.stick_left, pad.stick_right)
        _expect_north_opens_and_east_closes_the_tile_menu(session.kd, pad)


SCENARIO = Scenario(
    name='pad_layouts',
    title='a DualShock 4, a generic USB pad in both its modes, a Logitech F310 and an 8BitDo Pro 2 drive the Desktop',
    body=_body,
    requires=(
        require.tiles(at_least=2),
    ),
)
