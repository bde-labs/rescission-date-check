from datetime import date, timedelta
from typing import Dict, List

from .model import InputError, FIRST_DAY, LAST_DAY, shown

JUNETEENTH_FROM = date(2021, 6, 18)


def nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def last_weekday(year: int, month: int, weekday: int) -> date:
    last = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def holidays(year: int) -> List[date]:
    """The 11 legal public holidays of 5 U.S.C. 6103(a) on their actual dates (observed weekdays are not holidays here)."""
    return [date(year, 1, 1), nth_weekday(year, 1, 0, 3), nth_weekday(year, 2, 0, 3), last_weekday(year, 5, 0), date(year, 6, 19), date(year, 7, 4),
            nth_weekday(year, 9, 0, 1), nth_weekday(year, 10, 0, 2), date(year, 11, 11), nth_weekday(year, 11, 3, 4), date(year, 12, 25)]


def is_business_day(day: date, start: date, cache: Dict[int, List[date]]) -> bool:
    """A specific business day (12 CFR 1026.2(a)(6)): every day but Sundays and the holidays. Juneteenth counts only for periods starting on or after 2021-06-18."""
    if day.weekday() == 6:
        return False
    if day.year not in cache:
        cache[day.year] = holidays(day.year)
    if day == date(day.year, 6, 19) and start < JUNETEENTH_FROM:
        return True
    return day not in cache[day.year]


def expiry(start: date) -> date:
    """Midnight of the third business day after the start."""
    cache: Dict[int, List[date]] = {}
    day, found = start, 0
    while found < 3:
        day += timedelta(days=1)
        if is_business_day(day, start, cache):
            found += 1
    if not FIRST_DAY <= day <= LAST_DAY:
        raise InputError("the last day to cancel, %s, is outside %s to %s" % (shown(day), FIRST_DAY.isoformat(), LAST_DAY.isoformat()))
    return day


def three_years(day: date) -> date:
    """Consummation plus three years; February 29 maps to February 28."""
    if day.month == 2 and day.day == 29:
        return date(day.year + 3, 2, 28)
    return date(day.year + 3, day.month, day.day)
