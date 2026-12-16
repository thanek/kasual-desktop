"""What the clock on the home screen shows, as the user sets it. Worn at once."""

from collections.abc import Callable
from enum import StrEnum
from typing import Protocol

from domain.shared.i18n import translate


class ClockOption(StrEnum):
    TWENTY_FOUR_HOURS = "24_hours"
    SECONDS = "seconds"
    DATE = "date"
    WEEKDAY = "weekday"


def clock_option_label(option: ClockOption) -> str:
    return {
        ClockOption.TWENTY_FOUR_HOURS: translate("Kasual Desktop", "24-hour time"),
        ClockOption.SECONDS: translate("Kasual Desktop", "Show seconds"),
        ClockOption.DATE: translate("Kasual Desktop", "Show date"),
        ClockOption.WEEKDAY: translate("Kasual Desktop", "Show day of the week"),
    }[option]


class ClockPreference(Protocol):
    def is_on(self, option: ClockOption) -> bool: ...
    def set_on(self, option: ClockOption, on: bool) -> None: ...


class UnsavedClockPreference(ClockPreference):
    def is_on(self, option: ClockOption) -> bool:
        return True

    def set_on(self, option: ClockOption, on: bool) -> None:
        pass


class ClockDisplay:
    def __init__(self, preference: ClockPreference) -> None:
        self._preference = preference
        self._on = {option for option in ClockOption if preference.is_on(option)}
        self._listeners: list[Callable[[], None]] = []

    def is_on(self, option: ClockOption) -> bool:
        return option in self._on

    def flip(self, option: ClockOption) -> None:
        self._on ^= {option}
        self._preference.set_on(option, self.is_on(option))
        for changed in self._listeners:
            changed()

    def on_change(self, listener: Callable[[], None]) -> None:
        self._listeners.append(listener)
