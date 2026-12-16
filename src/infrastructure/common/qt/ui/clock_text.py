"""The date and the time as text, in the order and punctuation of the given locale."""

import re

from PyQt6.QtCore import QDate, QLocale, QTime

from domain.system.clock_display import ClockDisplay, ClockOption

_LONG = QLocale.FormatType.LongFormat
_SHORT = QLocale.FormatType.ShortFormat
_ENGLISH = QLocale(QLocale.Language.English)
_WEEKDAY_WITH_SEPARATORS = re.compile(r"[\s,،፡፣፥]*d{3,4}[\s,،፡፣፥]*")
_QUOTED_OR_FIELD = re.compile(r"'[^']*'|d+|M+")
_GAP_AFTER_WEEKDAY = "  "


def time_text(time: QTime, locale: QLocale, clock: ClockDisplay) -> str:
    seconds = ":ss" if clock.is_on(ClockOption.SECONDS) else ""
    if clock.is_on(ClockOption.TWENTY_FOUR_HOURS):
        return locale.toString(time, f"HH:mm{seconds}")
    return locale.toString(time, f"h:mm{seconds} Ap")


def date_text(date: QDate, locale: QLocale, clock: ClockDisplay) -> str:
    parts = []
    if clock.is_on(ClockOption.WEEKDAY):
        parts.append(locale.dayName(date.dayOfWeek(), _LONG))
    if clock.is_on(ClockOption.DATE):
        parts.append(_medium_date(date, locale))
    return _GAP_AFTER_WEEKDAY.join(parts)


def _medium_date(date: QDate, locale: QLocale) -> str:
    fields = {"MMMM": _short_month(date, locale), "d": _day(date, locale)}
    without_weekday = _WEEKDAY_WITH_SEPARATORS.sub(" ", locale.dateFormat(_LONG)).strip()
    layout = _QUOTED_OR_FIELD.sub(
        lambda found: fields.get(found.group(), found.group()), without_weekday)
    return locale.toString(date, layout)


def _short_month(date: QDate, locale: QLocale) -> str:
    short = locale.monthName(date.month(), _SHORT)
    full_names = (locale.monthName(date.month(), _LONG), locale.standaloneMonthName(date.month(), _LONG))
    if short in full_names:
        return "MMMM"
    return "MMM'.'" if short[-1:].isalpha() else "MMM"


def _day(date: QDate, locale: QLocale) -> str:
    return f"d'{_english_ordinal_suffix(date.day())}'" if _names_dates_in_english(locale) else "d"


def _names_dates_in_english(locale: QLocale) -> bool:
    january = 1
    return locale.monthName(january, _LONG) == _ENGLISH.monthName(january, _LONG)


def _english_ordinal_suffix(day: int) -> str:
    if day in (11, 12, 13):
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
