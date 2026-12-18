"""
Shared North American Equity Market Timezone, Holiday & Early-Close Calendar Utilities (`PL-755`).
Consolidates duplicate US/Eastern timezone and exchange holiday logic across engines.
"""

import datetime
from typing import Any, Dict, List, Optional, Set, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def get_ny_tz() -> datetime.tzinfo:
    """Returns America/New_York tzinfo, falling back to fixed UTC-5 if tzdata is missing."""
    try:
        return ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        return datetime.timezone(datetime.timedelta(hours=-5))


def _observed_date(d: datetime.date) -> datetime.date:
    if d.weekday() == 5:  # Saturday -> Friday
        return d - datetime.timedelta(days=1)
    if d.weekday() == 6:  # Sunday -> Monday
        return d + datetime.timedelta(days=1)
    return d


def _nth_weekday_of_month(year: int, month: int, weekday: int, n: int) -> datetime.date:
    first = datetime.date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + datetime.timedelta(days=offset + (n - 1) * 7)


def _last_weekday_of_month(year: int, month: int, weekday: int) -> datetime.date:
    if month == 12:
        last = datetime.date(year, 12, 31)
    else:
        last = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
    offset = (last.weekday() - weekday) % 7
    return last - datetime.timedelta(days=offset)


def _easter_sunday(year: int) -> datetime.date:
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
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return datetime.date(year, month, day)


def get_us_market_holidays(year: int) -> Set[datetime.date]:
    """Returns full NYSE/NASDAQ market holidays for the given calendar year."""
    return {
        _observed_date(datetime.date(year, 1, 1)),          # New Year's Day
        _nth_weekday_of_month(year, 1, 0, 3),               # MLK Jr. Day
        _nth_weekday_of_month(year, 2, 0, 3),               # Presidents' Day
        _easter_sunday(year) - datetime.timedelta(days=2),  # Good Friday
        _last_weekday_of_month(year, 5, 0),                 # Memorial Day
        _observed_date(datetime.date(year, 6, 19)),         # Juneteenth
        _observed_date(datetime.date(year, 7, 4)),          # Independence Day
        _nth_weekday_of_month(year, 9, 0, 1),               # Labor Day
        _nth_weekday_of_month(year, 11, 3, 4),              # Thanksgiving Day
        _observed_date(datetime.date(year, 12, 25)),        # Christmas Day
    }


def is_us_market_holiday(target_date: datetime.date) -> bool:
    """Returns True if `target_date` is an observed NYSE/NASDAQ full market holiday."""
    return target_date in get_us_market_holidays(target_date.year)


def get_ca_market_holidays(year: int) -> Set[datetime.date]:
    """Returns TSX observed full market holidays for the given calendar year."""
    victoria_anchor = datetime.date(year, 5, 24)
    victoria_day = victoria_anchor - datetime.timedelta(days=(victoria_anchor.weekday() - 0) % 7)
    return {
        _observed_date(datetime.date(year, 1, 1)),          # New Year's Day
        _nth_weekday_of_month(year, 2, 0, 3),               # Family Day (Ontario)
        _easter_sunday(year) - datetime.timedelta(days=2),  # Good Friday
        victoria_day,                                       # Victoria Day
        _observed_date(datetime.date(year, 7, 1)),          # Canada Day
        _nth_weekday_of_month(year, 8, 0, 1),               # Civic Holiday
        _nth_weekday_of_month(year, 9, 0, 1),               # Labour Day
        _nth_weekday_of_month(year, 10, 0, 2),              # Thanksgiving (2nd Mon Oct)
        _observed_date(datetime.date(year, 12, 25)),        # Christmas Day
        _observed_date(datetime.date(year, 12, 26)),        # Boxing Day
    }


def is_ca_market_holiday(target_date: datetime.date) -> bool:
    """Returns True if `target_date` is a TSX full market holiday."""
    return target_date in get_ca_market_holidays(target_date.year)


def is_us_early_close_day(dt_et: datetime.datetime | datetime.date) -> bool:
    """Returns True on standard US equity 13:00 ET early-close sessions (Jul 3, Black Friday, Christmas Eve)."""
    d = dt_et.date() if isinstance(dt_et, datetime.datetime) else dt_et
    if d.month == 7 and d.day == 3 and d.weekday() < 5:
        return True
    if d.month == 12 and d.day == 24 and d.weekday() < 5:
        return True
    if d.month == 11 and d.weekday() == 4 and 22 <= d.day <= 29:
        thanksgiving = _nth_weekday_of_month(d.year, 11, 3, 4)
        return d == (thanksgiving + datetime.timedelta(days=1))
    return False


def get_next_trading_day(ref_date: datetime.date) -> datetime.date:
    """Advances ref_date forward to the next non-weekend, non-holiday US market session."""
    d = ref_date + datetime.timedelta(days=1)
    while d.weekday() >= 5 or is_us_market_holiday(d):
        d += datetime.timedelta(days=1)
    return d


def get_monthly_opex_date(year: int, month: int) -> datetime.date:
    """Returns the monthly US equity OPEX date (3rd Friday, shifted back to Thursday if a US market holiday)."""
    d = _nth_weekday_of_month(year, month, 4, 3)
    while d.weekday() >= 5 or is_us_market_holiday(d):
        d -= datetime.timedelta(days=1)
    return d


def is_opex_day(target_date: datetime.date) -> Tuple[bool, bool]:
    """Returns (is_monthly_opex, is_triple_witching) for 3rd Friday of the month (holiday-adjusted)."""
    is_opex = target_date == get_monthly_opex_date(target_date.year, target_date.month)
    is_triple = is_opex and target_date.month in (3, 6, 9, 12)
    return is_opex, is_triple


def get_market_structure_events(
    target_date: datetime.date,
    today_str: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Returns deterministic market-structure high-risk events for `target_date` (zero external API deps):
      - 3rd Friday of Dec (holiday-adjusted): Nasdaq-100 Annual Reconstitution (final MOC session)
      - 3rd Friday of Mar/Jun/Sep/Dec (holiday-adjusted): Quadruple Witching & S&P 500 / NDX Quarterly Rebalance
    """
    _, is_triple = is_opex_day(target_date)
    if not is_triple:
        return []
    date_iso = target_date.isoformat()
    is_today_flag = bool(today_str and date_iso == today_str)
    events: List[Dict[str, Any]] = []
    if target_date.month == 12:
        events.append({
            "title": "Nasdaq-100 Annual Reconstitution (MOC Rebalance)",
            "event_code": "NDX_ANNUAL_RECONSTITUTION",
            "category": "MARKET_STRUCTURE",
            "country": "USD",
            "impact": "High",
            "date_et": date_iso,
            "time_et": "15:50",
            "window_scope": "CLOSE_MOC",
            "forecast": "",
            "previous": "",
            "is_today": is_today_flag,
            "is_high_risk_event": True,
        })
    qtr_num = target_date.month // 3
    events.append({
        "title": f"Q{qtr_num} Quadruple Witching & S&P 500 / NDX Quarterly Rebalance",
        "event_code": "TRIPLE_WITCHING_QUARTERLY_REBALANCE",
        "category": "MARKET_STRUCTURE",
        "country": "USD",
        "impact": "High",
        "date_et": date_iso,
        "time_et": "15:50",
        "window_scope": "CLOSE_MOC",
        "forecast": "",
        "previous": "",
        "is_today": is_today_flag,
        "is_high_risk_event": True,
    })
    return events
