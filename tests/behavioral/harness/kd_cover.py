"""Whether Kasual Desktop's own Desktop covers the app it ceded the screen to, which no window list shows."""

from __future__ import annotations

import json
import subprocess

from tests.behavioral.harness import kd_client
from tests.behavioral.harness.kd_client import KDClient
from tests.behavioral.harness.report import report

_HYPRCTL_TIMEOUT_S = 2.0
_HYPRLAND_TOP_LAYER = '2'

Cover = str | None


def check_kd_leaves_the_game_in_sight(kd: KDClient, under: str) -> None:
    what = f'KD keeps its Desktop from over the game under the {under}'
    cover = _cover_known_to_kd(kd.snapshot()) or _cover_known_to_the_compositor()
    report(what, 'FAIL' if cover else 'PASS', cover or '')


def cover_in_kds_state(snapshot: dict, cedes_by_sinking: bool) -> Cover:
    if snapshot['desktop_visible']:
        return 'KD holds its Desktop in front'
    if cedes_by_sinking and snapshot['desktop_mapped'] and not snapshot['desktop_sunk']:
        return 'KD ceded, yet left its Desktop above the windows'
    return None


def cover_in_hyprland_layers(layers: dict, kd_pid: int | None) -> Cover:
    above_windows = [surface for monitor in layers.values()
                     for surface in monitor['levels'].get(_HYPRLAND_TOP_LAYER, [])
                     if surface['pid'] == kd_pid]
    if not above_windows:
        return None
    sizes = ', '.join(f'{surface["w"]}×{surface["h"]}' for surface in above_windows)
    return f'Hyprland has KD on the layer above the windows: {sizes}'


def _cover_known_to_kd(snapshot: dict) -> Cover:
    from infrastructure.linux.backend import backend_for
    from infrastructure.linux.compositor import detect_compositor
    return cover_in_kds_state(snapshot, backend_for(detect_compositor()).desktop_sinks_to_cede)


def _cover_known_to_the_compositor() -> Cover:
    from infrastructure.linux.compositor import Compositor, detect_compositor
    if detect_compositor() is not Compositor.HYPRLAND:
        return None
    return cover_in_hyprland_layers(_hyprland_layers(), kd_client.running_pid())


def _hyprland_layers() -> dict:
    return json.loads(subprocess.run(['hyprctl', '-j', 'layers'], timeout=_HYPRCTL_TIMEOUT_S,
                                     check=True, capture_output=True, text=True).stdout)
