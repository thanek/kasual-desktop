from collections.abc import Callable, Iterable
from string import ascii_lowercase
from typing import Protocol

from evdev import UInput, ecodes

DEVICE_NAME = "Kasual Desktop access keys"
NEUTRAL_VENDOR = 0x0001
NEUTRAL_PRODUCT = 0x0002
SETTLE_MS = 400
UNPLUG_AFTER_MS = 1000
PRESSED = 1
RELEASED = 0


class Keyboard(Protocol):
    def write(self, event_type: int, code: int, value: int) -> None: ...
    def syn(self) -> None: ...
    def close(self) -> None: ...


KeyboardFactory = Callable[[list[int]], Keyboard]
Later = Callable[[int, Callable[[], None]], None]


def evdev_keyboard(codes: list[int]) -> Keyboard:
    return UInput({ecodes.EV_KEY: codes}, name=DEVICE_NAME, vendor=NEUTRAL_VENDOR, product=NEUTRAL_PRODUCT)


def key_codes_of(requested: Iterable[str]) -> list[int]:
    return [getattr(ecodes, f"KEY_{letter.upper()}") for letter in requested
            if isinstance(letter, str) and len(letter) == 1 and letter.lower() in ascii_lowercase]


class AccessKeys:
    def __init__(self, keyboard_for: KeyboardFactory, later: Later) -> None:
        self._keyboard_for = keyboard_for
        self._later = later

    def press(self, requested: Iterable[str]) -> None:
        codes = key_codes_of(requested)
        if not codes:
            return
        keyboard = self._keyboard_for(sorted({ecodes.KEY_LEFTALT, *codes}))
        self._later(SETTLE_MS, lambda: self._type_then_unplug(keyboard, codes))

    def _type_then_unplug(self, keyboard: Keyboard, codes: list[int]) -> None:
        try:
            for code in codes:
                self._press_with_alt(keyboard, code)
        finally:
            self._later(UNPLUG_AFTER_MS, keyboard.close)

    def _press_with_alt(self, keyboard: Keyboard, code: int) -> None:
        for key, value in ((ecodes.KEY_LEFTALT, PRESSED), (code, PRESSED), (code, RELEASED), (ecodes.KEY_LEFTALT, RELEASED)):
            keyboard.write(ecodes.EV_KEY, key, value)
            keyboard.syn()
