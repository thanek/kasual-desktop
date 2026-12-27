import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if sys.platform == "win32":
    pytest.skip("the web kiosk is Linux-only", allow_module_level=True)

from evdev import ecodes

from access_keys import SETTLE_MS, UNPLUG_AFTER_MS, AccessKeys

ALT = ecodes.KEY_LEFTALT


class FakeKeyboard:
    def __init__(self, codes):
        self.codes = codes
        self.events = []
        self.closed = False

    def write(self, event_type, code, value):
        self.events.append((code, value))

    def syn(self):
        pass

    def close(self):
        self.closed = True


class Plugged:
    def __init__(self):
        self.keyboards = []

    def __call__(self, codes):
        keyboard = FakeKeyboard(codes)
        self.keyboards.append(keyboard)
        return keyboard


class Later:
    def __init__(self):
        self.waiting = []

    def __call__(self, ms, run):
        self.waiting.append((ms, run))

    def run_all(self):
        for _, run in self.waiting:
            run()


def pressing(requested, apart_ms=0):
    plugged, later = Plugged(), Later()
    AccessKeys(plugged, later).press(requested, apart_ms)
    return plugged, later


def test_each_letter_is_pressed_with_alt_once_the_keyboard_has_settled():
    plugged, later = pressing(["z", "A"])

    assert [ms for ms, _ in later.waiting[:-1]] == [SETTLE_MS, SETTLE_MS]
    assert plugged.keyboards[0].events == []
    later.run_all()
    assert plugged.keyboards[0].events == [
        (ALT, 1), (ecodes.KEY_Z, 1), (ecodes.KEY_Z, 0), (ALT, 0),
        (ALT, 1), (ecodes.KEY_A, 1), (ecodes.KEY_A, 0), (ALT, 0),
    ]


def test_the_keyboard_has_only_alt_and_the_letters_asked_for():
    plugged, _ = pressing(["n"])

    assert plugged.keyboards[0].codes == sorted([ALT, ecodes.KEY_N])


def test_the_keyboard_stays_plugged_until_the_compositor_has_read_the_keys():
    plugged, later = pressing(["n"])

    press, unplug = later.waiting
    press[1]()

    assert not plugged.keyboards[0].closed
    assert unplug[0] == SETTLE_MS + UNPLUG_AFTER_MS


def test_letters_for_successive_prompts_are_pressed_apart():
    _, later = pressing(["a", "a", "a"], apart_ms=800)

    assert [ms - SETTLE_MS for ms, _ in later.waiting] == [0, 800, 1600, 1600 + UNPLUG_AFTER_MS]


def test_the_keyboard_is_unplugged_after_typing():
    plugged, later = pressing(["n"])

    later.run_all()

    assert plugged.keyboards[0].closed


def test_anything_but_single_letters_plugs_in_nothing():
    plugged, later = pressing(["Enter", "1", "", None, "ź"])

    assert plugged.keyboards == []
    assert later.waiting == []
