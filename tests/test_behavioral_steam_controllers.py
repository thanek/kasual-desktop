from datetime import datetime

import pytest

pytest.importorskip('evdev')

from tests.behavioral.harness.steam_controllers import controllers_found, lines_since  # noqa: E402

LOG = """\
[2026-12-28 18:40:00] Local Device Found
  type: 045e 028e
  path: sdl://1
[2026-12-28 18:40:00]   Manufacturer:
[2026-12-28 18:40:00]   Product:      Xbox 360 Controller

[2026-12-28 18:52:37] Local Device Found
  type: 0001 0001
  path: sdl://2
[2026-12-28 18:52:37]   Manufacturer:
[2026-12-28 18:52:37]   Product:      kasual-vpad
"""


def _at(clock: str) -> float:
    return datetime.fromisoformat(f'2026-12-28 {clock}').timestamp()


def test_an_earlier_start_of_steam_does_not_count():
    assert controllers_found(lines_since(LOG, _at('18:51:47'))) == ['kasual-vpad']


def test_a_controller_found_within_the_starting_second_counts():
    assert controllers_found(lines_since(LOG, _at('18:52:37') + 0.9)) == ['kasual-vpad']


def test_a_log_silent_since_steam_started_names_no_controller():
    assert controllers_found(lines_since(LOG, _at('18:55:00'))) == []
