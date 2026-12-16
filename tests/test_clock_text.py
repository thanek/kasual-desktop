"""How the date and the time read in different locales and with parts turned off."""

import pytest
from PyQt6.QtCore import QDate, QLocale, QTime

from domain.system.clock_display import ClockDisplay, ClockOption, UnsavedClockPreference
from infrastructure.common.qt.ui.clock_text import date_text, time_text

_AFTERNOON = QTime(15, 4, 5)
_WEDNESDAY = QDate(2026, 12, 16)


def _clock_without(*options):
    clock = ClockDisplay(UnsavedClockPreference())
    for option in options:
        clock.flip(option)
    return clock


@pytest.mark.parametrize("locale, text", [
    ("pl_PL", "16 gru. 2026"),
    ("en_US", "Dec. 16th, 2026"),
    ("en_GB", "16th Dec. 2026"),
    ("de_DE", "16. Dez. 2026"),
    ("fr_FR", "16 déc. 2026"),
    ("hu_HU", "2026. dec. 16."),
    ("ja_JP", "2026年12月16日"),
])
def test_the_date_follows_the_locale(locale, text):
    assert date_text(_WEDNESDAY, QLocale(locale), _clock_without(ClockOption.WEEKDAY)) == text


@pytest.mark.parametrize("locale, text", [("pl_PL", "3 maja 2026"), ("en_US", "May 3rd, 2026")])
def test_a_month_too_short_to_abbreviate_is_written_in_full(locale, text):
    assert date_text(QDate(2026, 5, 3), QLocale(locale), _clock_without(ClockOption.WEEKDAY)) == text


@pytest.mark.parametrize("day, text", [
    (1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"), (11, "11th"), (12, "12th"), (13, "13th"),
    (21, "21st"), (22, "22nd"), (23, "23rd"), (31, "31st"),
])
def test_english_days_are_ordinal(day, text):
    date = QDate(2026, 12, day)
    assert date_text(date, QLocale("en_US"), _clock_without(ClockOption.WEEKDAY)) == f"Dec. {text}, 2026"


@pytest.mark.parametrize("hidden, text", [
    ((), "środa  16 gru. 2026"),
    ((ClockOption.DATE,), "środa"),
    ((ClockOption.DATE, ClockOption.WEEKDAY), ""),
])
def test_the_date_and_the_weekday_hide_apart(hidden, text):
    assert date_text(_WEDNESDAY, QLocale("pl_PL"), _clock_without(*hidden)) == text


@pytest.mark.parametrize("off, text", [
    ((), "15:04:05"),
    ((ClockOption.SECONDS,), "15:04"),
    ((ClockOption.TWENTY_FOUR_HOURS,), "3:04:05 PM"),
    ((ClockOption.TWENTY_FOUR_HOURS, ClockOption.SECONDS), "3:04 PM"),
])
def test_the_time_follows_the_options(off, text):
    assert time_text(_AFTERNOON, QLocale("en_US"), _clock_without(*off)) == text


def test_the_header_follows_the_options_at_once(qapp):
    from infrastructure.common.qt.overlays.home_header import HomeHeader
    clock = _clock_without()
    header = HomeHeader(lambda _action: None, 1000, clock=clock)
    assert not header._date_lbl.isHidden()
    clock.flip(ClockOption.DATE)
    clock.flip(ClockOption.WEEKDAY)
    assert header._date_lbl.isHidden()
