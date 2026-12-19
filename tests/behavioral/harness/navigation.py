"""Move the tile focus with the pad, verifying against what KD reports each step.

Never assumes a press landed: the focus is read back from KD, so a dropped or
swallowed pad event fails here rather than silently launching the wrong tile.
"""

from tests.behavioral.harness import timeouts
from tests.behavioral.harness.kd_client import KDClient
from tests.behavioral.harness.virtual_pad import VirtualPad


_MAX_STEPS_TO_THE_TILES = 8


def focus_the_tiles(kd: KDClient, pad: VirtualPad) -> dict:
    """The header is above the tiles and the library shelves below them."""
    snap = kd.snapshot()
    for _ in range(_MAX_STEPS_TO_THE_TILES):
        if snap['focus']['zone'] == 'tiles':
            return snap
        before = snap['focus']
        pad.down() if before['zone'] == 'header' else pad.up()
        snap = kd.wait_until(lambda s, b=before: s['focus'] != b, timeouts.TILE_FOCUS,
                             f'focus to move off the {before["zone"]} towards the tile bar')
    raise TimeoutError(f'{_MAX_STEPS_TO_THE_TILES} steps and the focus is still in '
                       f'the {snap["focus"]["zone"]}')


def focus_tile(kd: KDClient, pad: VirtualPad, app_id: str) -> dict:
    """Bring the pad focus onto the tile for *app_id* and return the snapshot."""
    target = kd.tile_index(app_id)
    snap = focus_the_tiles(kd, pad)

    # Steered by the cursor: tile_index is None outside the app section, which is
    # the leftmost one, so a window tile would send the walk rightwards instead.
    steps_left = snap['focus']['cursor'] + len(snap['tiles']) + 2
    while snap['focus']['tile_index'] != target:
        if steps_left <= 0:
            raise TimeoutError(
                f'focus stuck at cursor {snap["focus"]["cursor"]} '
                f'({snap["focus"]["kind"]}), wanted index {target} for {app_id!r} — '
                'is KD reading the virtual pad?'
            )
        before = snap['focus']['cursor']
        pad.right() if before < target else pad.left()
        snap = kd.wait_until(
            lambda s, b=before: s['focus']['cursor'] != b, timeouts.TILE_FOCUS,
            f'tile cursor to move off {before}',
        )
        steps_left -= 1

    return snap


def focus_header_action(kd: KDClient, pad: VirtualPad, action: str) -> dict:
    snap = kd.snapshot()
    if snap['focus']['zone'] != 'header':
        pad.up()
        snap = kd.wait_until(lambda s: s['focus']['zone'] == 'header',
                             timeouts.TILE_FOCUS, 'focus up on the header')

    first = snap['focus']['header_action']
    while snap['focus']['header_action'] != action:
        before = snap['focus']['header_action']
        pad.left()
        snap = kd.wait_until(
            lambda s, b=before: s['focus']['header_action'] != b, timeouts.TILE_FOCUS,
            f'header cursor to move off {before!r}')
        if snap['focus']['header_action'] == first:
            raise TimeoutError(f'walked the whole header without reaching {action!r}')
    return snap
