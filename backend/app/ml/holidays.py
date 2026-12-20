"""Exact German nationwide public holiday & bridge-day calculator (fixed dates + Gauss Easter)."""

from __future__ import annotations

from datetime import date, timedelta


def _easter_sunday(year: int) -> date:
    """Anonymous Gregorian algorithm for Easter Sunday."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    el = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * el) // 451
    month = (h + el - 7 * m + 114) // 31
    day = ((h + el - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def german_holidays_for_year(year: int) -> set[date]:
    easter = _easter_sunday(year)
    return {
        date(year, 1, 1),                 # Neujahr
        easter - timedelta(days=2),       # Karfreitag
        easter + timedelta(days=1),       # Ostermontag
        date(year, 5, 1),                 # Tag der Arbeit
        easter + timedelta(days=39),      # Christi Himmelfahrt
        easter + timedelta(days=50),      # Pfingstmontag
        date(year, 10, 3),                # Tag der Deutschen Einheit
        date(year, 12, 24),               # Heiligabend (stark reduzierte Industrielast)
        date(year, 12, 25),               # 1. Weihnachtstag
        date(year, 12, 26),               # 2. Weihnachtstag
        date(year, 12, 31),               # Silvester (stark reduzierte Industrielast)
    }


def is_german_holiday(d: date) -> bool:
    return d in german_holidays_for_year(d.year)


def is_german_bridge_day(d: date) -> bool:
    """Detect German Brückentage (Fri after Thu holiday, Mon before Tue holiday, or Dec 27-30)."""
    if is_german_holiday(d) or d.weekday() >= 5:
        return False
    # Friday after a Thursday holiday (e.g. Friday after Christi Himmelfahrt)
    if d.weekday() == 4 and is_german_holiday(d - timedelta(days=1)):
        return True
    # Monday before a Tuesday holiday
    if d.weekday() == 0 and is_german_holiday(d + timedelta(days=1)):
        return True
    # Between Christmas and New Year (Dec 27-30: heavy industrial shutdowns across Germany)
    if d.month == 12 and 27 <= d.day <= 30:
        return True
    return False
