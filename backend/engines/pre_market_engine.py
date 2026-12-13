"""
PreMarketEngine: Deterministic Global Overnight & Pre-Market Kanban Engine (09:20 EST).
100% deterministic (zero LLM API calls), supporting US (TQQQ) and Canada (TQQQ.TO) plus
user HOLDING positions strictly (excluding WATCHLIST and REGULAR buckets).

Distills institutional pre-session preparation:
1. Overnight Global Session Handoff (Asia 6 + Europe 4 + NQ=F 15m Asia/Europe/US Pre-Market slicing & sweep detection)
2. Volume Profile (VAH / POC / VAL) & 5D Anchored VWAP liquidity structure
3. 5-Factor Pre-Market Temperature Gauge (0-100: FREEZE / COOL / NEUTRAL / WARM / HOT)
4. Multi-Model Intraday Range Predictor (Implied ^VXN / RVol + Wilder ATR-14 DPMR + Gap_Sigma + Falsification/Target overlay)
5. Knowable Catalyst Calendar (ForexFactory USD/CAD High/Medium + OPEX + Holdings Earnings Countdown + Last-18h News)
6. Stand-Down / Abnormal Volatility Gate & Deterministic Bilingual Daily Thesis (EN / ZH / Hybrid)
"""

import json
import math
import re
import time
import logging
import datetime
import threading
import urllib.request
import urllib.parse
import concurrent.futures
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)

from backend.core.resilience import BoundedTTLCache, create_ttl_cache, fetch_json_resilient

_PM_LOCK = threading.RLock()
_MARKET_CACHE_TTL_SECONDS = 180.0     # 3-minute live market TTL
_CALENDAR_CACHE_TTL_SECONDS = 1800.0  # 30-minute economic calendar TTL
_EARNINGS_CACHE_TTL_SECONDS = 21600.0 # 6-hour earnings date TTL

_CHART_CACHE: BoundedTTLCache[str, Dict[str, Any]] = BoundedTTLCache(
    "premarket_yahoo_charts", max_size=256, default_ttl=_MARKET_CACHE_TTL_SECONDS
)
_CALENDAR_CACHE: Dict[str, Any] = {"timestamp": 0.0, "events": [], "status": "UNLOADED"}
_EARNINGS_CACHE: BoundedTTLCache[str, Optional[str]] = BoundedTTLCache(
    "premarket_earnings", max_size=128, default_ttl=_EARNINGS_CACHE_TTL_SECONDS
)
_BRIEFING_CACHE: BoundedTTLCache[str, Dict[str, Any]] = create_ttl_cache(
    "premarket_briefing", max_size=16, default_ttl=90.0
)
_BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"

ASIA_INDICES: Tuple[Tuple[str, str, str, float], ...] = (
    ("^TWII", "Taiwan Weighted", "台湾加权", 1.3),
    ("^N225", "Nikkei 225", "日经225", 1.2),
    ("^KS11", "KOSPI", "韩国KOSPI", 1.1),
    ("^HSI", "Hang Seng", "香港恒生", 1.0),
    ("000300.SS", "CSI 300", "沪深300", 0.9),
    ("^AXJO", "ASX 200", "澳洲ASX200", 0.8),
)

EUROPE_INDICES: Tuple[Tuple[str, str, str, float], ...] = (
    ("^STOXX50E", "Euro Stoxx 50", "欧洲斯托克50", 1.3),
    ("^GDAXI", "DAX 40", "德国DAX", 1.2),
    ("^FTSE", "FTSE 100", "英国富时100", 1.0),
    ("^FCHI", "CAC 40", "法国CAC40", 1.0),
)

CROSS_ASSET_SPECS: Tuple[Tuple[str, str, str, str], ...] = (
    ("NQ=F", "Nasdaq-100 Futures", "纳指100期货", "FUTURES"),
    ("ES=F", "S&P 500 Futures", "标普500期货", "FUTURES"),
    ("RTY=F", "Russell 2000 Futures", "罗素2000期货", "FUTURES"),
    ("^VXN", "Nasdaq-100 IV (VXN)", "纳指波动率 VXN", "VOL"),
    ("^VIX", "S&P 500 IV (VIX)", "标普恐慌 VIX", "VOL"),
    ("^VIX3M", "3-Month Vol (VIX3M)", "3月期波动率 VIX3M", "VOL"),
    ("^TNX", "US 10Y Yield", "美债10年收益率", "RATES"),
    ("DX-Y.NYB", "US Dollar Index (DXY)", "美元指数 DXY", "FX"),
    ("JPY=X", "USD / JPY", "美元兑日元", "FX"),
    ("HYG", "High-Yield Credit (HYG)", "高收益信用债 HYG", "CREDIT"),
    ("CL=F", "WTI Crude Oil", "WTI 原油", "COMMODITY"),
    ("GC=F", "Gold Futures", "COMEX 黄金", "COMMODITY"),
    ("BTC-USD", "Bitcoin (24/7 Liquidity)", "比特币流动性", "CRYPTO"),
)

_HIGH_RISK_EVENT_PATTERN = re.compile(
    r"(FOMC|Federal Funds|Interest Rate Decision|Rate Statement|CPI\b|Core CPI|PPI\b|Core PPI|Non-Farm|NFP|Payrolls|PCE Price)",
    re.IGNORECASE,
)


def _get_ny_tz() -> datetime.tzinfo:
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


def is_us_market_holiday(target_date: datetime.date) -> bool:
    """Returns True if `target_date` is an observed NYSE/NASDAQ full market holiday."""
    y = target_date.year
    holidays = {
        _observed_date(datetime.date(y, 1, 1)),          # New Year's Day
        _nth_weekday_of_month(y, 1, 0, 3),               # MLK Jr. Day (3rd Mon Jan)
        _nth_weekday_of_month(y, 2, 0, 3),               # Washington's Birthday (3rd Mon Feb)
        _easter_sunday(y) - datetime.timedelta(days=2),  # Good Friday
        _last_weekday_of_month(y, 5, 0),                 # Memorial Day (Last Mon May)
        _observed_date(datetime.date(y, 6, 19)),         # Juneteenth
        _observed_date(datetime.date(y, 7, 4)),          # Independence Day
        _nth_weekday_of_month(y, 9, 0, 1),               # Labor Day (1st Mon Sep)
        _nth_weekday_of_month(y, 11, 3, 4),              # Thanksgiving (4th Thu Nov)
        _observed_date(datetime.date(y, 12, 25)),        # Christmas Day
    }
    return target_date in holidays


def get_next_trading_day(ref_date: datetime.date) -> datetime.date:
    """Advances ref_date forward to the next non-weekend, non-holiday US market session."""
    d = ref_date + datetime.timedelta(days=1)
    while d.weekday() >= 5 or is_us_market_holiday(d):
        d += datetime.timedelta(days=1)
    return d


def is_opex_day(target_date: datetime.date) -> Tuple[bool, bool]:
    """Returns (is_monthly_opex, is_triple_witching) for 3rd Friday of the month."""
    is_opex = target_date.weekday() == 4 and 15 <= target_date.day <= 21
    is_triple = is_opex and target_date.month in (3, 6, 9, 12)
    return is_opex, is_triple


# Static Tier-1 USD Macro Fallback Schedule (2026-2027) consulted only when
# live ForexFactory fails/returns empty so FOMC/CPI/NFP never fail open silently.
STATIC_TIER1_MACRO_EVENTS_2026_2027: Tuple[Tuple[str, str, str], ...] = (
    ("2026-12-09", "14:00", "FOMC Rate Decision & SEP (Static Schedule)"),
    ("2026-12-10", "08:30", "US CPI m/m (Static Schedule)"),
    ("2026-12-18", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-01-27", "14:00", "FOMC Statement (Static Schedule)"),
    ("2027-03-17", "14:00", "FOMC Statement & SEP (Static Schedule)"),
    ("2027-04-28", "14:00", "FOMC Statement (Static Schedule)"),
    ("2027-06-09", "14:00", "FOMC Statement & SEP (Static Schedule)"),
    ("2027-07-28", "14:00", "FOMC Statement (Static Schedule)"),
    ("2027-09-15", "14:00", "FOMC Statement & SEP (Static Schedule)"),
    ("2027-10-27", "14:00", "FOMC Statement (Static Schedule)"),
    ("2027-11-17", "14:00", "FOMC Statement (Static Schedule)"),
    ("2027-12-08", "14:00", "FOMC Statement & SEP (Static Schedule)"),
    ("2027-01-08", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-02-05", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-03-05", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-04-02", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-05-07", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-06-04", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-07-02", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-08-06", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-09-03", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-10-08", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-11-05", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-12-03", "08:30", "Non-Farm Employment Change (Static Schedule)"),
    ("2027-01-13", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-02-11", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-03-10", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-04-13", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-05-12", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-06-10", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-07-14", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-08-11", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-09-14", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-10-14", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-11-10", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-12-10", "08:30", "US CPI m/m (Static Schedule)"),
    ("2027-01-29", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-02-26", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-03-26", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-04-30", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-05-28", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-06-25", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-07-30", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-08-27", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-09-24", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-10-29", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-11-24", "08:30", "Core PCE Price Index (Static Schedule)"),
    ("2027-12-23", "08:30", "Core PCE Price Index (Static Schedule)"),
)


def get_static_tier1_macro_events(allowed_dates: set[str], today_str: str) -> List[Dict[str, Any]]:
    """Returns fallback Tier-1 USD macro releases matching allowed_dates from static 2026-2027 schedule."""
    matched: List[Dict[str, Any]] = []
    for date_et, time_et, title in STATIC_TIER1_MACRO_EVENTS_2026_2027:
        if date_et not in allowed_dates:
            continue
        matched.append({
            "title": title,
            "country": "USD",
            "impact": "High",
            "date_et": date_et,
            "time_et": time_et,
            "forecast": "",
            "previous": "",
            "is_today": date_et == today_str,
            "is_high_risk_event": True,
        })
    matched.sort(key=lambda e: (e["date_et"], e["time_et"]))
    return matched


class PreMarketEngine:
    """Deterministic Pre-Market Kanban intelligence, temperature, range, and thesis engine."""

    _DETERMINISTIC_QUOTES: Dict[str, Tuple[float, float]] = {
        "^TWII": (23180.0, 23020.0),
        "^N225": (39450.0, 39180.0),
        "^KS11": (2512.0, 2498.0),
        "^HSI": (19850.0, 19720.0),
        "000300.SS": (3960.0, 3948.0),
        "^AXJO": (8420.0, 8395.0),
        "^STOXX50E": (4925.0, 4898.0),
        "^GDAXI": (19880.0, 19790.0),
        "^FTSE": (8310.0, 8288.0),
        "^FCHI": (7380.0, 7352.0),
        "NQ=F": (21420.0, 21310.0),
        "ES=F": (6085.0, 6062.0),
        "RTY=F": (2415.0, 2404.0),
        "^VXN": (20.8, 21.3),
        "^VIX": (14.6, 15.0),
        "^VIX3M": (17.2, 17.5),
        "^TNX": (4.24, 4.26),
        "DX-Y.NYB": (103.10, 103.30),
        "JPY=X": (151.40, 151.10),
        "HYG": (79.40, 79.35),
        "CL=F": (69.50, 69.20),
        "GC=F": (2680.0, 2668.0),
        "BTC-USD": (96400.0, 95200.0),
        "TQQQ": (81.40, 80.20),
        "TQQQ.TO": (27.15, 26.78),
        "QLD": (103.80, 102.50),
        "QQU.TO": (32.15, 31.74),
        "QQQ": (516.80, 514.20),
        "QQC.TO": (47.10, 46.71),
        "GLD": (245.50, 244.00),
        "CGL.TO": (28.60, 28.40),
    }

    @staticmethod
    def _fetch_yahoo_chart(
        symbol: str,
        query_string: str,
        timeout: float = 5.0,
        force_refresh: bool = False,
    ) -> Optional[Dict[str, Any]]:
        cache_key = f"{symbol}|{query_string}"
        buster = f"&_ts={int(time.time() * 1000)}" if force_refresh else ""
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?{query_string}{buster}"

        def _load() -> Optional[Dict[str, Any]]:
            data = fetch_json_resilient(
                url, host_key="yahoo_chart", timeout=timeout, retries=1, force_refresh=force_refresh
            )
            if not isinstance(data, dict):
                return None
            results = data.get("chart", {}).get("result", [])
            return results[0] if results else None

        return _CHART_CACHE.get_or_load(cache_key, _load, ttl=_MARKET_CACHE_TTL_SECONDS, force_refresh=force_refresh)

    @classmethod
    def _fetch_index_snapshot(
        cls,
        symbol: str,
        name_en: str,
        name_zh: str,
        category: str,
        weight: float = 1.0,
        use_live: bool = True,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        if not use_live:
            px, prev = cls._DETERMINISTIC_QUOTES.get(symbol, (100.0, 99.5))
            chg_pct = round(((px - prev) / prev) * 100.0, 2) if prev else 0.0
            return {
                "symbol": symbol,
                "name_en": name_en,
                "name_zh": name_zh,
                "category": category,
                "weight": weight,
                "price": round(px, 2),
                "prev_close": round(prev, 2),
                "change_pct": chg_pct,
                "change_pts": round(px - prev, 2),
                "is_live": False,
            }

        chart = cls._fetch_yahoo_chart(symbol, "interval=1d&range=5d", timeout=4.5, force_refresh=force_refresh)
        if chart:
            meta = chart.get("meta", {})
            closes = [float(c) for c in (chart.get("indicators", {}).get("quote", [{}])[0].get("close") or []) if c is not None]
            px = meta.get("regularMarketPrice")
            if px is None and closes:
                px = closes[-1]
            prev = meta.get("chartPreviousClose") or meta.get("previousClose")
            if len(closes) >= 2:
                # For 5d daily charts, if regularMarketPrice already matches last bar, previous bar is prior close
                if px is not None and abs(float(px) - closes[-1]) < max(0.01, abs(closes[-1]) * 0.0005):
                    prev = closes[-2]
                else:
                    prev = meta.get("previousClose") or closes[-1]
            if px is not None and float(px) > 0:
                px_f = float(px)
                prev_f = float(prev) if prev and float(prev) > 0 else px_f
                chg_pct = round(((px_f - prev_f) / prev_f) * 100.0, 2) if prev_f > 0 else 0.0
                return {
                    "symbol": symbol,
                    "name_en": name_en,
                    "name_zh": name_zh,
                    "category": category,
                    "weight": weight,
                    "price": round(px_f, 2),
                    "prev_close": round(prev_f, 2),
                    "change_pct": chg_pct,
                    "change_pts": round(px_f - prev_f, 2),
                    "is_live": True,
                }

        px, prev = cls._DETERMINISTIC_QUOTES.get(symbol, (100.0, 100.0))
        return {
            "symbol": symbol,
            "name_en": name_en,
            "name_zh": name_zh,
            "category": category,
            "weight": weight,
            "price": round(px, 2),
            "prev_close": round(prev, 2),
            "change_pct": round(((px - prev) / prev) * 100.0, 2) if prev else 0.0,
            "change_pts": round(px - prev, 2),
            "is_live": False,
        }

    @classmethod
    def _parse_intraday_bars(cls, chart: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not chart:
            return []
        ny_tz = _get_ny_tz()
        ts_list = chart.get("timestamp") or []
        q = (chart.get("indicators", {}).get("quote") or [{}])[0]
        opens = q.get("open") or []
        highs = q.get("high") or []
        lows = q.get("low") or []
        closes = q.get("close") or []
        vols = q.get("volume") or []

        bars: List[Dict[str, Any]] = []
        for idx, ts in enumerate(ts_list):
            if idx >= len(closes):
                break
            c = closes[idx]
            h = highs[idx] if idx < len(highs) else c
            l = lows[idx] if idx < len(lows) else c
            o = opens[idx] if idx < len(opens) else c
            v = vols[idx] if idx < len(vols) else 0
            if c is None or h is None or l is None:
                continue
            dt_et = datetime.datetime.fromtimestamp(int(ts), tz=datetime.timezone.utc).astimezone(ny_tz)
            bars.append({
                "ts": int(ts),
                "dt_et": dt_et,
                "open": float(o if o is not None else c),
                "high": float(h),
                "low": float(l),
                "close": float(c),
                "volume": float(v if v is not None and v > 0 else 1.0),
            })
        return bars

    @classmethod
    def generate_deterministic_nq_15m_bars(cls, now_et: Optional[datetime.datetime] = None) -> List[Dict[str, Any]]:
        """Deterministic 5-day 15m NQ=F bar generator for offline/unit-test usage."""
        ny_tz = _get_ny_tz()
        ref = now_et or datetime.datetime(2026, 12, 2, 9, 18, tzinfo=ny_tz)
        if ref.tzinfo is None:
            ref = ref.replace(tzinfo=ny_tz)
        bars: List[Dict[str, Any]] = []
        start_dt = ref - datetime.timedelta(days=5)
        steps = int((ref - start_dt).total_seconds() // 900)
        px = 21240.0
        for i in range(steps + 1):
            dt_i = start_dt + datetime.timedelta(minutes=15 * i)
            if dt_i.weekday() == 5 or (dt_i.weekday() == 6 and dt_i.hour < 18):
                continue
            drift = 0.45 + math.sin(i * 0.17) * 14.0 + math.cos(i * 0.41) * 6.0
            o = px
            c = max(18000.0, px + drift)
            h = max(o, c) + 8.5
            l = min(o, c) - 8.0
            bars.append({
                "ts": int(dt_i.timestamp()),
                "dt_et": dt_i,
                "open": round(o, 2),
                "high": round(h, 2),
                "low": round(l, 2),
                "close": round(c, 2),
                "volume": round(1200.0 + abs(drift) * 45.0, 1),
            })
            px = c
        return bars

    @classmethod
    def slice_nq_sessions_and_profile(
        cls,
        bars_15m: List[Dict[str, Any]],
        ref_now_et: Optional[datetime.datetime] = None,
    ) -> Dict[str, Any]:
        """
        Segments NQ=F 15m bars into Asia (18:00-03:00 ET), Europe (03:00-08:00 ET),
        and US Pre-Market (08:00-09:30 ET), detects overnight sweeps, and computes
        5D Volume Profile (VAH / POC / VAL) & 5D Anchored VWAP.
        """
        ny_tz = _get_ny_tz()
        if not bars_15m:
            return {
                "asia": {"high": None, "low": None, "open": None, "close": None, "change_pct": 0.0, "bar_count": 0},
                "europe": {"high": None, "low": None, "open": None, "close": None, "change_pct": 0.0, "bar_count": 0},
                "us_pre": {"high": None, "low": None, "open": None, "close": None, "change_pct": 0.0, "bar_count": 0},
                "sweep_status": "UNAVAILABLE",
                "sweep_label_en": "Intraday futures bars unavailable",
                "sweep_label_zh": "暂无纳指期货隔夜分时段数据",
                "volume_profile": {"vah": None, "poc": None, "val": None, "vwap_5d": None},
                "overnight_high": None,
                "overnight_low": None,
                "prior_cash_close": None,
            }

        latest_dt = ref_now_et or bars_15m[-1]["dt_et"]
        if latest_dt.tzinfo is None:
            latest_dt = latest_dt.replace(tzinfo=ny_tz)

        # Anchor overnight cycle to the most recent trading morning's 00:00 ET (or current day if >= 18:00 ET)
        if latest_dt.hour >= 18:
            cycle_origin = latest_dt.replace(hour=18, minute=0, second=0, microsecond=0)
            asia_start = cycle_origin
            asia_end = (cycle_origin + datetime.timedelta(days=1)).replace(hour=3, minute=0)
            eu_start = asia_end
            eu_end = eu_start.replace(hour=8, minute=0)
            us_start = eu_end
            us_end = us_start.replace(hour=9, minute=30)
        else:
            today_0 = latest_dt.replace(hour=0, minute=0, second=0, microsecond=0)
            # Step back to previous evening 18:00 ET (if Monday morning, step back over weekend to Friday/Sunday 18:00)
            prev_day = today_0 - datetime.timedelta(days=1)
            asia_start = prev_day.replace(hour=18, minute=0)
            asia_end = today_0.replace(hour=3, minute=0)
            eu_start = asia_end
            eu_end = today_0.replace(hour=8, minute=0)
            us_start = eu_end
            us_end = today_0.replace(hour=9, minute=30)

        asia_bars = [b for b in bars_15m if asia_start <= b["dt_et"] < asia_end]
        eu_bars = [b for b in bars_15m if eu_start <= b["dt_et"] < eu_end]
        us_bars = [b for b in bars_15m if us_start <= b["dt_et"] < us_end]

        # Prior regular close proxy: last bar strictly before asia_start (around 16:00-17:00 ET)
        prior_bars = [b for b in bars_15m if b["dt_et"] < asia_start]
        prior_cash_close = round(prior_bars[-1]["close"], 2) if prior_bars else round(bars_15m[0]["open"], 2)

        def _summarize_session(s_bars: List[Dict[str, Any]], anchor_px: Optional[float]) -> Dict[str, Any]:
            if not s_bars:
                return {"high": None, "low": None, "open": None, "close": None, "change_pct": 0.0, "bar_count": 0}
            o = s_bars[0]["open"]
            c = s_bars[-1]["close"]
            h = max(b["high"] for b in s_bars)
            l = min(b["low"] for b in s_bars)
            ref = anchor_px if anchor_px and anchor_px > 0 else o
            chg = round(((c - ref) / ref) * 100.0, 2) if ref and ref > 0 else 0.0
            return {
                "high": round(h, 2),
                "low": round(l, 2),
                "open": round(o, 2),
                "close": round(c, 2),
                "change_pct": chg,
                "bar_count": len(s_bars),
            }

        asia = _summarize_session(asia_bars, prior_cash_close)
        eu_anchor = asia["close"] if asia["close"] else prior_cash_close
        europe = _summarize_session(eu_bars, eu_anchor)
        us_anchor = europe["close"] if europe["close"] else eu_anchor
        us_pre = _summarize_session(us_bars, us_anchor)

        overnight_all = asia_bars + eu_bars + us_bars
        overnight_high = round(max(b["high"] for b in overnight_all), 2) if overnight_all else None
        overnight_low = round(min(b["low"] for b in overnight_all), 2) if overnight_all else None
        current_nq = overnight_all[-1]["close"] if overnight_all else bars_15m[-1]["close"]

        # Sweep Detection (Asia vs Europe/US Pre-Market)
        sweep_status = "INSIDE_ASIA_RANGE"
        sweep_en = "Range-bound inside Asia highs/lows — wait for 09:30–10:00 ET Clearing Range break."
        sweep_zh = "欧盘及美盘盘前仍处于亚洲高低点区间内震荡 —— 耐心等待 09:30–10:00 ET 清理区间突破。"

        if asia["high"] is not None and europe["high"] is not None:
            broke_high = europe["high"] > asia["high"] or (us_pre["high"] is not None and us_pre["high"] > asia["high"])
            broke_low = europe["low"] < asia["low"] or (us_pre["low"] is not None and us_pre["low"] < asia["low"])
            if broke_high and not broke_low:
                if current_nq >= asia["high"]:
                    sweep_status = "SWEPT_ASIA_HIGH_AND_HELD"
                    sweep_en = f"Europe/Pre-Market swept above Asia High ({asia['high']}) and held — constructive bid."
                    sweep_zh = f"欧盘与盘前上破亚洲高点 ({asia['high']}) 并站稳 —— 隔夜多头承接较强。"
                else:
                    sweep_status = "SWEPT_ASIA_HIGH_REJECTED"
                    sweep_en = f"Europe probed Asia High ({asia['high']}) and rejected back below — bull trap caution."
                    sweep_zh = f"欧盘刺破亚洲高点 ({asia['high']}) 后回落跌回区间 —— 警惕诱多假突破。"
            elif broke_low and not broke_high:
                if current_nq <= asia["low"]:
                    sweep_status = "SWEPT_ASIA_LOW_AND_HELD"
                    sweep_en = f"Europe/Pre-Market broke below Asia Low ({asia['low']}) and stayed weak — bearish pressure."
                    sweep_zh = f"欧盘与盘前跌破亚洲低点 ({asia['low']}) 且未收回 —— 隔夜卖压延续。"
                else:
                    sweep_status = "SWEPT_ASIA_LOW_RECLAIMED"
                    sweep_en = f"Europe swept Asia Low ({asia['low']}) then reclaimed above — bear trap reversal signal."
                    sweep_zh = f"欧盘下杀跌破亚洲低点 ({asia['low']}) 后快速收回 —— 出现空头陷阱反抽信号。"
            elif broke_high and broke_low:
                sweep_status = "OUTSIDE_EXPANSION"
                sweep_en = "Overnight wiped both Asia High and Asia Low — wide two-way volatility."
                sweep_zh = "隔夜同时扫荡亚洲高点与低点 —— 双向宽幅震荡格局。"

        # 5D Volume Profile (24 bins) & 5D Anchored VWAP
        vp_result = cls._compute_volume_profile(bars_15m, num_bins=24)

        return {
            "asia": asia,
            "europe": europe,
            "us_pre": us_pre,
            "sweep_status": sweep_status,
            "sweep_label_en": sweep_en,
            "sweep_label_zh": sweep_zh,
            "volume_profile": vp_result,
            "overnight_high": overnight_high,
            "overnight_low": overnight_low,
            "prior_cash_close": prior_cash_close,
        }

    @staticmethod
    def _compute_volume_profile(bars: List[Dict[str, Any]], num_bins: int = 24) -> Dict[str, Optional[float]]:
        if not bars:
            return {"vah": None, "poc": None, "val": None, "vwap_5d": None}
        min_p = min(b["low"] for b in bars)
        max_p = max(b["high"] for b in bars)
        if max_p <= min_p:
            px = round(bars[-1]["close"], 2)
            return {"vah": px, "poc": px, "val": px, "vwap_5d": px}

        step = (max_p - min_p) / num_bins
        bin_vols = [0.0] * num_bins
        pv_sum = 0.0
        vol_sum = 0.0
        for b in bars:
            tp = (b["high"] + b["low"] + b["close"]) / 3.0
            v = max(1.0, float(b.get("volume", 1.0)))
            pv_sum += tp * v
            vol_sum += v
            idx = min(num_bins - 1, max(0, int((tp - min_p) / step)))
            bin_vols[idx] += v

        poc_idx = max(range(num_bins), key=lambda i: bin_vols[i])
        poc_price = round(min_p + (poc_idx + 0.5) * step, 2)

        # Expand outward from POC until >= 70% of total volume is captured
        target_vol = vol_sum * 0.70
        covered = bin_vols[poc_idx]
        low_idx = poc_idx
        high_idx = poc_idx
        while covered < target_vol and (low_idx > 0 or high_idx < num_bins - 1):
            left_v = bin_vols[low_idx - 1] if low_idx > 0 else -1.0
            right_v = bin_vols[high_idx + 1] if high_idx < num_bins - 1 else -1.0
            if right_v >= left_v and high_idx < num_bins - 1:
                high_idx += 1
                covered += bin_vols[high_idx]
            elif low_idx > 0:
                low_idx -= 1
                covered += bin_vols[low_idx]
            else:
                break

        val_price = round(min_p + low_idx * step, 2)
        vah_price = round(min_p + (high_idx + 1) * step, 2)
        vwap = round(pv_sum / vol_sum, 2) if vol_sum > 0 else poc_price
        return {"vah": vah_price, "poc": poc_price, "val": val_price, "vwap_5d": vwap}

    @classmethod
    def fetch_economic_calendar(
        cls,
        use_live: bool = True,
        force_refresh: bool = False,
        now_override: Optional[datetime.datetime] = None,
    ) -> Tuple[List[Dict[str, Any]], str]:
        """Fetches ForexFactory economic calendar via resilient client (plus nextweek JSON on Fri->Mon rollover)."""
        ny_tz = _get_ny_tz()
        now_et = now_override or datetime.datetime.now(ny_tz)
        if now_et.tzinfo is None:
            now_et = now_et.replace(tzinfo=ny_tz)
        else:
            now_et = now_et.astimezone(ny_tz)

        if not use_live:
            today_iso = now_et.strftime("%Y-%m-%d")
            sample = [
                {
                    "title": "ISM Services PMI",
                    "country": "USD",
                    "impact": "Medium",
                    "date_et": today_iso,
                    "time_et": "10:00",
                    "forecast": "55.5",
                    "previous": "56.0",
                    "is_today": True,
                    "is_high_risk_event": False,
                }
            ]
            return sample, "DETERMINISTIC_OFFLINE"

        now_ts = time.time()
        if now_override is None and not force_refresh:
            with _PM_LOCK:
                if _CALENDAR_CACHE["status"] == "LIVE" and (now_ts - _CALENDAR_CACHE["timestamp"]) < _CALENDAR_CACHE_TTL_SECONDS:
                    return list(_CALENDAR_CACHE["events"]), "FOREXFACTORY_LIVE"

        next_td = get_next_trading_day(now_et.date())
        need_next_week = next_td.isocalendar()[:2] != now_et.date().isocalendar()[:2]
        urls = ["https://nfs.faireconomy.media/ff_calendar_thisweek.json"]
        if need_next_week:
            urls.append("https://nfs.faireconomy.media/ff_calendar_nextweek.json")

        raw_items: List[Dict[str, Any]] = []
        any_success = False
        headers = {"User-Agent": _BROWSER_UA}
        for url in urls:
            payload = fetch_json_resilient(
                url,
                host_key="forexfactory",
                timeout=5.0,
                retries=1,
                extra_headers=headers,
                force_refresh=force_refresh,
            )
            if isinstance(payload, list):
                any_success = True
                raw_items.extend(payload)

        today_str = now_et.strftime("%Y-%m-%d")
        tomorrow_str = (now_et + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        day_after_str = (now_et + datetime.timedelta(days=2)).strftime("%Y-%m-%d")
        next_td_str = next_td.strftime("%Y-%m-%d")
        allowed_dates = {today_str, tomorrow_str, day_after_str, next_td_str}

        if not any_success or not raw_items:
            fallback_events = get_static_tier1_macro_events(allowed_dates, today_str)
            if fallback_events:
                return fallback_events, "STATIC_FALLBACK"
            return [], "UNAVAILABLE"

        seen_keys = set()
        events: List[Dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            country = str(item.get("country") or "").upper()
            impact = str(item.get("impact") or "").title()
            if country not in ("USD", "CAD") or impact not in ("High", "Medium"):
                continue
            date_raw = str(item.get("date") or "")
            title = str(item.get("title") or "Economic Release")
            dedup_key = (country, date_raw, title)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            try:
                dt_parsed = datetime.datetime.fromisoformat(date_raw)
                dt_et = dt_parsed.astimezone(ny_tz) if dt_parsed.tzinfo else dt_parsed.replace(tzinfo=ny_tz)
            except Exception:
                continue
            date_et = dt_et.strftime("%Y-%m-%d")
            if date_et not in allowed_dates:
                continue
            events.append({
                "title": title,
                "country": country,
                "impact": impact,
                "date_et": date_et,
                "time_et": dt_et.strftime("%H:%M"),
                "forecast": str(item.get("forecast") or ""),
                "previous": str(item.get("previous") or ""),
                "is_today": date_et == today_str,
                "is_high_risk_event": impact == "High" and bool(_HIGH_RISK_EVENT_PATTERN.search(title)),
            })

        events.sort(key=lambda e: (e["date_et"], e["time_et"], 0 if e["impact"] == "High" else 1))
        if now_override is None:
            with _PM_LOCK:
                _CALENDAR_CACHE["timestamp"] = now_ts
                _CALENDAR_CACHE["events"] = events
                _CALENDAR_CACHE["status"] = "LIVE"
        return events, "FOREXFACTORY_LIVE"

    @classmethod
    def get_next_session_macro_events(
        cls,
        now_et: Optional[datetime.datetime] = None,
        use_live: bool = True,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        """Returns Tier-1 USD macro releases scheduled for the upcoming cash open / next trading session."""
        ny_tz = _get_ny_tz()
        ref_et = now_et or datetime.datetime.now(ny_tz)
        if ref_et.tzinfo is None:
            ref_et = ref_et.replace(tzinfo=ny_tz)
        else:
            ref_et = ref_et.astimezone(ny_tz)

        hhmm = ref_et.hour * 100 + ref_et.minute
        if ref_et.weekday() < 5 and not is_us_market_holiday(ref_et.date()) and hhmm < 930:
            target_date = ref_et.date()
        else:
            target_date = get_next_trading_day(ref_et.date())
        target_date_str = target_date.strftime("%Y-%m-%d")

        events, cal_src = cls.fetch_economic_calendar(
            use_live=use_live, force_refresh=force_refresh, now_override=ref_et
        )
        matching = [
            e for e in events
            if str(e.get("country") or "").upper() == "USD"
            and bool(e.get("is_high_risk_event"))
            and str(e.get("date_et") or "") == target_date_str
        ]
        return {
            "target_date_et": target_date_str,
            "calendar_source": cal_src,
            "calendar_verified": cal_src == "FOREXFACTORY_LIVE",
            "high_risk_events": matching,
        }

    @classmethod
    def _fetch_next_earnings_date(cls, symbol: str, use_live: bool = True) -> Optional[str]:
        if not use_live:
            return None
        sym = symbol.upper().strip()

        def _load() -> Optional[str]:
            try:
                from backend.data_sources.yahoo_direct import fetch_yahoo_next_earnings_date
                return fetch_yahoo_next_earnings_date(sym)
            except Exception as exc:
                logger.debug("Earnings calendar unavailable for %s: %s", sym, exc)
            return None

        return _EARNINGS_CACHE.get_or_load(sym, _load, ttl=_EARNINGS_CACHE_TTL_SECONDS, cache_none=True)

    @classmethod
    def compute_temperature(
        cls,
        futures_quotes: Dict[str, Dict[str, Any]],
        asia_indices: List[Dict[str, Any]],
        europe_indices: List[Dict[str, Any]],
        nq_sessions: Dict[str, Any],
        calendar_events: List[Dict[str, Any]],
        holdings_ranges: List[Dict[str, Any]],
        overnight_news: List[Dict[str, Any]],
        today_date: datetime.date,
    ) -> Dict[str, Any]:
        """
        5-Factor Deterministic Pre-Market Temperature (0-100):
        1. US Futures & Session Handoff (30%)
        2. Global Equity Breadth Asia+Europe (20%)
        3. Implied Volatility & Vol Stress (20%)
        4. Cross-Asset Liquidity Pulse (15%)
        5. Catalyst & Headline Risk Density (15%)
        """
        def _clamp(v: float, lo: float = 5.0, hi: float = 95.0) -> float:
            return round(max(lo, min(hi, v)), 1)

        nq_chg = float(futures_quotes.get("NQ=F", {}).get("change_pct") or 0.0)
        es_chg = float(futures_quotes.get("ES=F", {}).get("change_pct") or 0.0)
        rty_chg = float(futures_quotes.get("RTY=F", {}).get("change_pct") or 0.0)
        weighted_fut = 0.60 * nq_chg + 0.25 * es_chg + 0.15 * rty_chg

        sweep = nq_sessions.get("sweep_status", "INSIDE_ASIA_RANGE")
        sweep_bonus = 6.0 if sweep in ("SWEPT_ASIA_HIGH_AND_HELD", "SWEPT_ASIA_LOW_RECLAIMED") else (
            -6.0 if sweep in ("SWEPT_ASIA_LOW_AND_HELD", "SWEPT_ASIA_HIGH_REJECTED") else 0.0
        )
        f1_score = _clamp(50.0 + weighted_fut * 25.0 + sweep_bonus)

        def _region_avg(items: List[Dict[str, Any]]) -> Tuple[float, float]:
            if not items:
                return 0.0, 0.5
            w_sum = sum(float(x.get("weight", 1.0)) for x in items)
            avg = sum(float(x.get("change_pct", 0.0)) * float(x.get("weight", 1.0)) for x in items) / max(w_sum, 1.0)
            green = sum(1 for x in items if float(x.get("change_pct", 0.0)) > 0) / len(items)
            return avg, green

        asia_avg, asia_green = _region_avg(asia_indices)
        eu_avg, eu_green = _region_avg(europe_indices)
        global_avg = 0.50 * asia_avg + 0.50 * eu_avg
        global_breadth = 0.50 * asia_green + 0.50 * eu_green
        f2_score = _clamp(50.0 + global_avg * 22.0 + (global_breadth - 0.50) * 20.0)

        vxn_px = float(futures_quotes.get("^VXN", {}).get("price") or 20.0)
        vix_px = float(futures_quotes.get("^VIX", {}).get("price") or 0.0)
        vix3m_px = float(futures_quotes.get("^VIX3M", {}).get("price") or 0.0)
        vix_chg = float(futures_quotes.get("^VIX", {}).get("change_pct") or 0.0)
        vix_term_ratio = round(vix_px / vix3m_px, 3) if (vix_px > 0 and vix3m_px > 0) else None
        if vxn_px < 18.0:
            vxn_base = 78.0
        elif vxn_px < 24.0:
            vxn_base = 62.0
        elif vxn_px < 30.0:
            vxn_base = 45.0
        elif vxn_px < 36.0:
            vxn_base = 28.0
        else:
            vxn_base = 12.0
        vol_adj = max(-20.0, min(20.0, -vix_chg * 2.5))
        if vix_term_ratio is not None and vix_term_ratio >= 1.0:
            vol_adj -= 10.0  # VIX backwardation (acute near-term panic)
        f3_score = _clamp(vxn_base + vol_adj)

        tnx_px = float(futures_quotes.get("^TNX", {}).get("price") or 0.0)
        tnx_chg = float(futures_quotes.get("^TNX", {}).get("change_pct") or 0.0)
        dxy_px = float(futures_quotes.get("DX-Y.NYB", {}).get("price") or 0.0)
        dxy_chg = float(futures_quotes.get("DX-Y.NYB", {}).get("change_pct") or 0.0)
        jpy_chg = float(futures_quotes.get("JPY=X", {}).get("change_pct") or 0.0)
        hyg_chg = float(futures_quotes.get("HYG", {}).get("change_pct") or 0.0)
        btc_chg = float(futures_quotes.get("BTC-USD", {}).get("change_pct") or 0.0)
        f4 = 50.0
        if tnx_chg >= 1.5:
            f4 -= 12.0
        elif tnx_chg <= -1.5:
            f4 += 8.0
        if tnx_px >= 5.0:
            f4 -= 12.0
        elif tnx_px >= 4.75:
            f4 -= 8.0
        if dxy_chg >= 0.5:
            f4 -= 8.0
        elif dxy_chg <= -0.5:
            f4 += 6.0
        if dxy_px >= 105.0:
            f4 -= 6.0
        if jpy_chg <= -0.8:  # Yen strengthening sharply = carry trade unwind stress
            f4 -= 14.0
        if hyg_chg <= -0.45:  # High-yield credit risk-off confirmation
            f4 -= 8.0
        elif hyg_chg >= 0.45:
            f4 += 4.0
        if btc_chg >= 2.5:
            f4 += 7.0
        elif btc_chg <= -2.5:
            f4 -= 7.0
        f4_score = _clamp(f4)

        today_events = [e for e in calendar_events if e.get("is_today")]
        high_cnt = sum(1 for e in today_events if e.get("impact") == "High")
        med_cnt = sum(1 for e in today_events if e.get("impact") == "Medium")
        opex_flag, _ = is_opex_day(today_date)
        earnings_today = any(h.get("days_to_earnings") == 0 for h in holdings_ranges)

        f5 = 65.0 - min(45.0, high_cnt * 18.0) - (8.0 if med_cnt >= 3 else 0.0) - (8.0 if opex_flag else 0.0) - (10.0 if earnings_today else 0.0)
        pos_news = sum(1 for n in overnight_news if str(n.get("sentiment", "")).upper() in ("POSITIVE", "BULLISH"))
        neg_news = sum(1 for n in overnight_news if str(n.get("sentiment", "")).upper() in ("NEGATIVE", "BEARISH"))
        if pos_news > neg_news:
            f5 += 6.0
        elif neg_news > pos_news:
            f5 -= 8.0
        f5_score = _clamp(f5)

        total = round(0.30 * f1_score + 0.20 * f2_score + 0.20 * f3_score + 0.15 * f4_score + 0.15 * f5_score, 1)

        if total < 25.0:
            state, label_en, label_zh = "FREEZE", "Freeze / Risk-Off", "冰点避险"
        elif total < 45.0:
            state, label_en, label_zh = "COOL", "Cool / Cautious", "偏冷谨慎"
        elif total < 60.0:
            state, label_en, label_zh = "NEUTRAL", "Neutral / Balanced", "中性均衡"
        elif total < 80.0:
            state, label_en, label_zh = "WARM", "Warm / Constructive", "温和偏多"
        else:
            state, label_en, label_zh = "HOT", "Hot / Overheated (Do Not Chase)", "过热防追"

        factors = [
            {
                "key": "futures_handoff",
                "weight_pct": 30,
                "score": f1_score,
                "label_en": "US Futures & Session Handoff",
                "label_zh": "美股期指与跨时区交接",
                "summary_en": f"NQ {nq_chg:+.2f}% · ES {es_chg:+.2f}% · RTY {rty_chg:+.2f}% ({sweep.replace('_', ' ').title()})",
                "summary_zh": f"纳指期货 {nq_chg:+.2f}% · 标普 {es_chg:+.2f}% · 罗素 {rty_chg:+.2f}%",
            },
            {
                "key": "global_breadth",
                "weight_pct": 20,
                "score": f2_score,
                "label_en": "Asia & Europe Equity Breadth",
                "label_zh": "亚太与欧洲股市广度",
                "summary_en": f"Asia avg {asia_avg:+.2f}% · Europe avg {eu_avg:+.2f}% ({int(round(global_breadth * 100))}% green)",
                "summary_zh": f"亚太均值 {asia_avg:+.2f}% · 欧洲均值 {eu_avg:+.2f}%（{int(round(global_breadth * 100))}% 上涨）",
            },
            {
                "key": "volatility_regime",
                "weight_pct": 20,
                "score": f3_score,
                "label_en": "Implied Vol & Term Structure (^VXN / ^VIX)",
                "label_zh": "隐含波动率与期限结构 (^VXN / ^VIX)",
                "summary_en": (
                    f"^VXN {vxn_px:.2f} · ^VIX Δ {vix_chg:+.2f}%"
                    + (f" · VIX/VIX3M {vix_term_ratio:.2f}{' (BACKWARDATION)' if vix_term_ratio >= 1.0 else ''}" if vix_term_ratio is not None else "")
                ),
                "summary_zh": (
                    f"纳指波动率 ^VXN {vxn_px:.2f} · VIX 变化 {vix_chg:+.2f}%"
                    + (f" · VIX/VIX3M {vix_term_ratio:.2f}{'（倒挂恐慌）' if vix_term_ratio >= 1.0 else ''}" if vix_term_ratio is not None else "")
                ),
            },
            {
                "key": "cross_asset_pulse",
                "weight_pct": 15,
                "score": f4_score,
                "label_en": "Yields, Dollar, Credit & Liquidity",
                "label_zh": "美债利率、美元、信用债与流动性",
                "summary_en": (
                    f"10Y {f'{tnx_px:.2f}% ' if tnx_px > 0 else ''}({tnx_chg:+.2f}%) · "
                    f"DXY {f'{dxy_px:.1f} ' if dxy_px > 0 else ''}({dxy_chg:+.2f}%) · "
                    f"HYG {hyg_chg:+.2f}% · BTC {btc_chg:+.2f}%"
                ),
                "summary_zh": (
                    f"10Y美债 {f'{tnx_px:.2f}% ' if tnx_px > 0 else ''}({tnx_chg:+.2f}%) · "
                    f"美元 {f'{dxy_px:.1f} ' if dxy_px > 0 else ''}({dxy_chg:+.2f}%) · "
                    f"高收益债 HYG {hyg_chg:+.2f}% · BTC {btc_chg:+.2f}%"
                ),
            },
            {
                "key": "catalyst_risk",
                "weight_pct": 15,
                "score": f5_score,
                "label_en": "Scheduled Catalysts & Headlines",
                "label_zh": "已知宏观日程与隔夜事件",
                "summary_en": f"{high_cnt} High-impact / {med_cnt} Med-impact today" + (" · OPEX" if opex_flag else ""),
                "summary_zh": f"今日 {high_cnt} 项高风险 / {med_cnt} 项中风险数据" + (" · 期权到期日" if opex_flag else ""),
            },
        ]

        return {
            "score": total,
            "state": state,
            "label_en": label_en,
            "label_zh": label_zh,
            "factors": factors,
        }

    @classmethod
    def predict_asset_range(
        cls,
        symbol: str,
        is_leveraged_index: bool = False,
        vxn_price: Optional[float] = None,
        holding_meta: Optional[Dict[str, Any]] = None,
        use_live: bool = True,
        force_refresh: bool = False,
        now_override: Optional[datetime.datetime] = None,
        index_leverage: float = 3.0,
    ) -> Dict[str, Any]:
        """
        Computes After-Hours / 23/5 Overnight / Pre-Market deltas, 1-sigma Implied + ATR-14 DPMR intraday range,
        Volume Profile (VAH/POC/VAL), 5D Anchored VWAP, Gap_Sigma, and Holding Guardrails.
        """
        sym = symbol.upper().strip()
        ny_tz = _get_ny_tz()
        now_et = now_override or datetime.datetime.now(ny_tz)
        if now_et.tzinfo is None:
            now_et = now_et.replace(tzinfo=ny_tz)
        else:
            now_et = now_et.astimezone(ny_tz)

        prior_close = 0.0
        after_hours_px: Optional[float] = None
        overnight_23_5_px: Optional[float] = None
        pre_market_px: Optional[float] = None
        pm_high: Optional[float] = None
        pm_low: Optional[float] = None
        prior_day_high: Optional[float] = None
        prior_day_low: Optional[float] = None
        atr_14 = 0.0
        rvol_20 = 24.0
        sma_50 = 0.0
        sma_200 = 0.0
        currency = "CAD" if sym.endswith(".TO") else "USD"
        company_name = (holding_meta or {}).get("company_name") or sym
        vp = {"vah": None, "poc": None, "val": None, "vwap_5d": None}
        next_earnings_date: Optional[str] = None
        days_to_earnings: Optional[int] = None
        is_live = False

        if use_live:
            prepost_chart = cls._fetch_yahoo_chart(
                sym, "interval=5m&range=2d&includePrePost=true", timeout=5.0, force_refresh=force_refresh
            )
            daily_chart = cls._fetch_yahoo_chart(
                sym, "interval=1d&range=1y", timeout=5.0, force_refresh=force_refresh
            )
            if daily_chart:
                meta = daily_chart.get("meta", {})
                currency = meta.get("currency") or currency
                company_name = meta.get("shortName") or meta.get("longName") or company_name
                q = (daily_chart.get("indicators", {}).get("quote") or [{}])[0]
                closes = [float(x) for x in (q.get("close") or []) if x is not None]
                highs = [float(x) for x in (q.get("high") or []) if x is not None]
                lows = [float(x) for x in (q.get("low") or []) if x is not None]
                if closes:
                    is_live = True
                    reg_px = meta.get("regularMarketPrice")
                    # Most recent completed regular close
                    prior_close = float(closes[-1])
                    if len(closes) >= 2 and reg_px and abs(float(reg_px) - closes[-1]) < 0.0005 * closes[-1]:
                        # Keep latest close as prior regular close when market is closed / pre-market
                        prior_close = float(closes[-1])
                    if highs and lows:
                        prior_day_high = round(float(highs[-1]), 2)
                        prior_day_low = round(float(lows[-1]), 2)
                    if len(closes) >= 16 and len(highs) >= 16 and len(lows) >= 16:
                        trs = []
                        for i in range(1, len(closes)):
                            tr = max(
                                highs[i] - lows[i],
                                abs(highs[i] - closes[i - 1]),
                                abs(lows[i] - closes[i - 1]),
                            )
                            trs.append(tr)
                        if len(trs) >= 14:
                            atr = sum(trs[:14]) / 14.0
                            for tr in trs[14:]:
                                atr = (atr * 13.0 + tr) / 14.0
                            atr_14 = round(atr, 2)
                    if len(closes) >= 21:
                        rets = [math.log(closes[i] / closes[i - 1]) for i in range(-20, 0) if closes[i - 1] > 0]
                        if rets:
                            mean_r = sum(rets) / len(rets)
                            var = sum((r - mean_r) ** 2 for r in rets) / max(1, len(rets) - 1)
                            rvol_20 = round(math.sqrt(var) * math.sqrt(252.0) * 100.0, 2)
                    if len(closes) >= 50:
                        sma_50 = round(sum(closes[-50:]) / 50.0, 2)
                    if len(closes) >= 200:
                        sma_200 = round(sum(closes[-200:]) / 200.0, 2)

            if prepost_chart:
                bars_5m = cls._parse_intraday_bars(prepost_chart)
                if bars_5m:
                    is_live = True
                    last_bar_date = bars_5m[-1]["dt_et"].date()
                    today_et_date = now_et.date()
                    now_hhmm = now_et.hour * 100 + now_et.minute
                    is_post_close_rollover = bool(
                        now_et.weekday() < 5
                        and not is_us_market_holiday(today_et_date)
                        and now_hhmm >= 1600
                    )
                    today_reg_bars = [
                        b for b in bars_5m
                        if b["dt_et"].date() == today_et_date
                        and (b["dt_et"].hour > 9 or (b["dt_et"].hour == 9 and b["dt_et"].minute >= 30))
                        and b["dt_et"].hour < 16
                    ]

                    if is_post_close_rollover and today_reg_bars:
                        # After 16:00 ET on a trading day, roll anchor forward to TODAY's official cash close
                        # and track today's live 16:00-20:00 after-hours / 21:00+ overnight tape (not morning pre-market).
                        prior_close = round(today_reg_bars[-1]["close"], 2)
                        last_reg_date = today_et_date
                        ah_bars = [
                            b for b in bars_5m
                            if b["dt_et"].date() == today_et_date and 16 <= b["dt_et"].hour < 20
                        ]
                        if ah_bars:
                            after_hours_px = round(ah_bars[-1]["close"], 2)
                        overnight_bars = [
                            b for b in bars_5m
                            if b["dt_et"].date() == today_et_date and b["dt_et"].hour >= 21
                        ]
                        if overnight_bars:
                            overnight_23_5_px = round(overnight_bars[-1]["close"], 2)
                        if overnight_bars:
                            pm_high = round(max(b["high"] for b in overnight_bars), 2)
                            pm_low = round(min(b["low"] for b in overnight_bars), 2)
                        elif ah_bars:
                            pm_high = round(max(b["high"] for b in ah_bars), 2)
                            pm_low = round(min(b["low"] for b in ah_bars), 2)
                    else:
                        # Regular close prior to overnight window: last bar with 09:30 <= t < 16:00 on previous trading day
                        reg_bars = [
                            b for b in bars_5m
                            if (b["dt_et"].hour > 9 or (b["dt_et"].hour == 9 and b["dt_et"].minute >= 30))
                            and b["dt_et"].hour < 16
                            and b["dt_et"].date() < today_et_date
                        ]
                        if reg_bars:
                            prior_close = round(reg_bars[-1]["close"], 2)
                            last_reg_date = reg_bars[-1]["dt_et"].date()
                        else:
                            last_reg_date = last_bar_date - datetime.timedelta(days=1)

                        ah_bars = [
                            b for b in bars_5m
                            if b["dt_et"].date() == last_reg_date and 16 <= b["dt_et"].hour < 20
                        ]
                        if ah_bars:
                            after_hours_px = round(ah_bars[-1]["close"], 2)

                        overnight_bars = [
                            b for b in bars_5m
                            if (b["dt_et"].date() == last_reg_date and b["dt_et"].hour >= 21)
                            or (b["dt_et"].date() == today_et_date and b["dt_et"].hour < 4)
                        ]
                        if overnight_bars:
                            overnight_23_5_px = round(overnight_bars[-1]["close"], 2)

                        pm_bars = [
                            b for b in bars_5m
                            if b["dt_et"].date() == today_et_date
                            and (
                                (4 <= b["dt_et"].hour < 9)
                                or (b["dt_et"].hour == 9 and b["dt_et"].minute < 30)
                            )
                        ]
                        if pm_bars:
                            pre_market_px = round(pm_bars[-1]["close"], 2)
                            pm_high = round(max(b["high"] for b in pm_bars), 2)
                            pm_low = round(min(b["low"] for b in pm_bars), 2)
                        elif overnight_bars:
                            pm_high = round(max(b["high"] for b in overnight_bars), 2)
                            pm_low = round(min(b["low"] for b in overnight_bars), 2)
                        elif ah_bars:
                            pm_high = round(max(b["high"] for b in ah_bars), 2)
                            pm_low = round(min(b["low"] for b in ah_bars), 2)

                    vp = cls._compute_volume_profile(bars_5m, num_bins=20)

            if not is_leveraged_index:
                next_earnings_date = cls._fetch_next_earnings_date(sym, use_live=True)
                if next_earnings_date:
                    try:
                        ed_date = datetime.date.fromisoformat(next_earnings_date)
                        days_to_earnings = (ed_date - now_et.date()).days
                    except Exception:
                        days_to_earnings = None

        # Offline / missing-price safe baseline
        if prior_close <= 0:
            default_px, default_prev = cls._DETERMINISTIC_QUOTES.get(
                sym, (float((holding_meta or {}).get("buy_in_price") or 100.0), float((holding_meta or {}).get("buy_in_price") or 99.0))
            )
            prior_close = round(default_prev, 2)
            pre_market_px = round(default_px, 2)
            after_hours_px = round((default_px + default_prev) / 2.0, 2)
            eff_lev_fb = max(1.0, float(index_leverage or 3.0))
            atr_14 = round(prior_close * (0.015 * eff_lev_fb if is_leveraged_index else 0.024), 2)
            rvol_20 = round(21.0 * eff_lev_fb, 1) if is_leveraged_index else 28.0
            sma_50 = round(prior_close * 0.96, 2)
            sma_200 = round(prior_close * 0.89, 2)
            prior_day_high = round(prior_close * 1.015, 2)
            prior_day_low = round(prior_close * 0.985, 2)
            pm_high = round(pre_market_px * 1.006, 2)
            pm_low = round(pre_market_px * 0.994, 2)
            vp = {
                "vah": round(prior_close * 1.012, 2),
                "poc": round(prior_close * 1.001, 2),
                "val": round(prior_close * 0.989, 2),
                "vwap_5d": round(prior_close * 0.998, 2),
            }

        if pre_market_px is not None:
            ref_price = round(pre_market_px, 2)
            ref_price_session = "PRE_MARKET"
        elif overnight_23_5_px is not None:
            ref_price = round(overnight_23_5_px, 2)
            ref_price_session = "OVERNIGHT_23_5"
        elif after_hours_px is not None:
            ref_price = round(after_hours_px, 2)
            ref_price_session = "AFTER_HOURS"
        else:
            ref_price = round(prior_close, 2)
            ref_price_session = "PRIOR_CLOSE"

        ah_change_pct = round(((after_hours_px - prior_close) / prior_close) * 100.0, 2) if (after_hours_px and prior_close > 0) else 0.0
        overnight_anchor = after_hours_px if (after_hours_px and after_hours_px > 0) else prior_close
        overnight_23_5_change_pct = (
            round(((overnight_23_5_px - overnight_anchor) / overnight_anchor) * 100.0, 2)
            if (overnight_23_5_px and overnight_anchor > 0)
            else 0.0
        )
        pm_anchor = (
            overnight_23_5_px if (overnight_23_5_px and overnight_23_5_px > 0)
            else (after_hours_px if (after_hours_px and after_hours_px > 0) else prior_close)
        )
        pm_change_pct = round(((pre_market_px - pm_anchor) / pm_anchor) * 100.0, 2) if (pre_market_px and pm_anchor > 0) else 0.0
        overnight_gap_pct = round(((ref_price - prior_close) / prior_close) * 100.0, 2) if prior_close > 0 else 0.0

        # 1-sigma Daily Move %
        atr_pct = ((atr_14 / prior_close) * 100.0 * 0.85) if (atr_14 > 0 and prior_close > 0) else (4.2 if is_leveraged_index else 2.2)
        if is_leveraged_index:
            eff_lev = max(1.0, float(index_leverage or 3.0))
            if vxn_price and vxn_price > 0:
                vxn_lev_daily = eff_lev * (vxn_price / math.sqrt(252.0))
                em_1sigma_pct = 0.60 * vxn_lev_daily + 0.40 * atr_pct
            else:
                em_1sigma_pct = atr_pct
        else:
            rvol_daily = rvol_20 / math.sqrt(252.0)
            em_1sigma_pct = 0.50 * rvol_daily + 0.50 * atr_pct

        em_1sigma_pct = round(max(0.6, min(15.0, em_1sigma_pct)), 2)

        expected_low = round(ref_price * (1.0 - em_1sigma_pct / 100.0), 2)
        expected_high = round(ref_price * (1.0 + em_1sigma_pct / 100.0), 2)
        stress_low = round(ref_price * (1.0 - 1.5 * em_1sigma_pct / 100.0), 2)
        stretch_high = round(ref_price * (1.0 + 1.5 * em_1sigma_pct / 100.0), 2)
        gap_sigma = round(abs(overnight_gap_pct) / max(em_1sigma_pct, 0.25), 2)

        # Holding Guardrail Overlay
        falsification_floor: Optional[float] = None
        target_sell_price: Optional[float] = None
        buy_in_price: Optional[float] = None
        shares_held: Optional[float] = None
        unrealized_pnl_pct: Optional[float] = None

        if holding_meta:
            buy_in_price = float(holding_meta.get("buy_in_price") or 0.0) or None
            shares_held = float(holding_meta.get("shares_held") or 0.0) or None
            target_sell_price = float(holding_meta.get("target_sell_price") or 0.0) or None
            if buy_in_price and buy_in_price > 0:
                unrealized_pnl_pct = round(((ref_price - buy_in_price) / buy_in_price) * 100.0, 2)
            try:
                from backend.services.alert_engine import PriceAlertEngine
                floor_info = PriceAlertEngine.compute_adaptive_falsification_floor(
                    current_price=ref_price,
                    sma_50=sma_50,
                    sma_200=sma_200,
                    buy_in_price=buy_in_price,
                    atr_14=atr_14,
                )
                falsification_floor = round(float(floor_info.get("falsification_floor") or 0.0), 2) or None
            except Exception:
                if sma_200 > 0:
                    falsification_floor = round(sma_200 * 0.97, 2)

        # Strict Status Flag Precedence
        status_flag = "NORMAL_RANGE"
        status_label_en = "Normal Expected Range"
        status_label_zh = "正常波动区间"
        if falsification_floor and (ref_price <= falsification_floor * 1.015 or expected_low < falsification_floor):
            status_flag = "FLOOR_THREAT"
            status_label_en = "Near Falsification Floor"
            status_label_zh = "逼近证伪底线"
        elif days_to_earnings is not None and 0 <= days_to_earnings <= 2:
            status_flag = "EARNINGS_HOT_ZONE"
            status_label_en = f"Earnings Hot Zone ({days_to_earnings}d)"
            status_label_zh = f"财报窗口预警 ({days_to_earnings}天)"
        elif overnight_gap_pct > 0 and gap_sigma >= 0.70:
            status_flag = "CHASE_TRAP"
            status_label_en = f"Chase Trap (+{gap_sigma:.2f}σ Gap)"
            status_label_zh = f"防追高警告 (+{gap_sigma:.2f}σ 跳空)"
        elif overnight_gap_pct < 0 and gap_sigma >= 0.70:
            status_flag = "GAP_DOWN_SHOCK"
            status_label_en = f"Gap-Down Shock (-{gap_sigma:.2f}σ)"
            status_label_zh = f"低开冲击 (-{gap_sigma:.2f}σ)"
        elif days_to_earnings is not None and 3 <= days_to_earnings <= 10:
            status_flag = "EARNINGS_APPROACHING"
            status_label_en = f"Earnings Watch ({days_to_earnings}d)"
            status_label_zh = f"临近财报窗口 ({days_to_earnings}天)"
        elif target_sell_price and expected_high >= target_sell_price:
            status_flag = "PROFIT_TARGET_TEST"
            status_label_en = "Testing Profit Target"
            status_label_zh = "测试止盈目标"

        return {
            "symbol": sym,
            "company_name": company_name,
            "is_leveraged_index": is_leveraged_index,
            "currency": currency,
            "prior_close": round(prior_close, 2),
            "after_hours_price": after_hours_px,
            "after_hours_change_pct": ah_change_pct,
            "overnight_23_5_price": overnight_23_5_px,
            "overnight_23_5_change_pct": overnight_23_5_change_pct,
            "pre_market_price": pre_market_px,
            "pre_market_change_pct": pm_change_pct,
            "ref_price": ref_price,
            "ref_price_session": ref_price_session,
            "overnight_gap_pct": overnight_gap_pct,
            "gap_sigma": gap_sigma,
            "em_1sigma_pct": em_1sigma_pct,
            "stress_low": stress_low,
            "expected_low": expected_low,
            "expected_high": expected_high,
            "stretch_high": stretch_high,
            "atr_14": atr_14,
            "rvol_20_pct": rvol_20,
            "prior_day_high": prior_day_high,
            "prior_day_low": prior_day_low,
            "pre_market_high": pm_high,
            "pre_market_low": pm_low,
            "vah": vp["vah"],
            "poc": vp["poc"],
            "val": vp["val"],
            "vwap_5d": vp["vwap_5d"],
            "sma_50": sma_50 or None,
            "sma_200": sma_200 or None,
            "buy_in_price": buy_in_price,
            "shares_held": shares_held,
            "unrealized_pnl_pct": unrealized_pnl_pct,
            "falsification_floor": falsification_floor,
            "target_sell_price": target_sell_price,
            "next_earnings_date": next_earnings_date,
            "days_to_earnings": days_to_earnings,
            "status_flag": status_flag,
            "status_label_en": status_label_en,
            "status_label_zh": status_label_zh,
            "is_live": is_live,
        }

    @classmethod
    def evaluate_stand_down(
        cls,
        futures_quotes: Dict[str, Dict[str, Any]],
        tqqq_range: Dict[str, Any],
        calendar_events: List[Dict[str, Any]],
        holdings_ranges: List[Dict[str, Any]],
        today_date: datetime.date,
        leverage: float = 3.0,
    ) -> Dict[str, Any]:
        """Implements Raghee's Abnormal-Volatility / Overlapping-Catalyst Stand-Down Guard."""
        nq_gap = abs(float(futures_quotes.get("NQ=F", {}).get("change_pct") or 0.0))
        vxn = float(futures_quotes.get("^VXN", {}).get("price") or 20.0)
        vix_px = float(futures_quotes.get("^VIX", {}).get("price") or 0.0)
        vix3m_px = float(futures_quotes.get("^VIX3M", {}).get("price") or 0.0)
        vix_term_ratio = round(vix_px / vix3m_px, 3) if (vix_px > 0 and vix3m_px > 0) else None
        vix_chg = float(futures_quotes.get("^VIX", {}).get("change_pct") or 0.0)
        tnx_px = float(futures_quotes.get("^TNX", {}).get("price") or 0.0)
        dxy_px = float(futures_quotes.get("DX-Y.NYB", {}).get("price") or 0.0)
        hyg_chg = float(futures_quotes.get("HYG", {}).get("change_pct") or 0.0)
        primary_sym = str(tqqq_range.get("symbol") or "TQQQ")
        tqqq_gap_sigma = float(tqqq_range.get("gap_sigma") or 0.0)
        tqqq_abs_gap = abs(float(tqqq_range.get("overnight_gap_pct") or 0.0))
        eff_lev = float(leverage or 3.0)
        abs_sd_thresh = 3.0 if eff_lev >= 2.5 else (2.0 if eff_lev >= 1.5 else 1.2)
        abs_ec_thresh = 2.0 if eff_lev >= 2.5 else (1.35 if eff_lev >= 1.5 else 0.8)

        today_events = [e for e in calendar_events if e.get("is_today")]
        high_events = [e for e in today_events if e.get("impact") == "High"]
        major_event = any(e.get("is_high_risk_event") for e in high_events)
        opex_flag, triple_witch = is_opex_day(today_date)

        reasons_en: List[str] = []
        reasons_zh: List[str] = []
        level = "NORMAL"

        if len(high_events) >= 2 or major_event:
            level = "STAND_DOWN"
            titles = ", ".join(e["title"] for e in high_events[:3]) or "Major Macro Release"
            reasons_en.append(f"High-impact scheduled catalyst(s) today: {titles} — avoid blind entries before print.")
            reasons_zh.append(f"今日存在高冲击宏观数据发布 ({titles}) —— 数据落地前严禁盲目追单。")

        if nq_gap >= 1.50 or tqqq_gap_sigma >= 0.85 or tqqq_abs_gap >= abs_sd_thresh:
            level = "STAND_DOWN"
            reasons_en.append(
                f"Abnormal overnight expansion (NQ=F {nq_gap:.2f}%, {primary_sym} {tqqq_abs_gap:.2f}% / {tqqq_gap_sigma:.2f}σ gap) — wait for 09:30–10:00 Clearing Range."
            )
            reasons_zh.append(
                f"隔夜振幅异常扩大 (NQ=F {nq_gap:.2f}%, {primary_sym} 跳空 {tqqq_abs_gap:.2f}% / {tqqq_gap_sigma:.2f}σ) —— 必须等待 09:30–10:00 清理区间确认。"
            )

        if vxn >= 32.0 or vix_chg >= 10.0 or (vix_term_ratio is not None and vix_term_ratio >= 1.05):
            level = "STAND_DOWN"
            term_en = f", VIX/VIX3M {vix_term_ratio:.2f} backwardation" if (vix_term_ratio is not None and vix_term_ratio >= 1.0) else ""
            term_zh = f"，VIX/VIX3M {vix_term_ratio:.2f} 倒挂" if (vix_term_ratio is not None and vix_term_ratio >= 1.0) else ""
            reasons_en.append(f"Elevated implied volatility stress (^VXN {vxn:.1f}, ^VIX {vix_chg:+.1f}%{term_en}).")
            reasons_zh.append(f"隐含波动率处于高压警戒区 (^VXN {vxn:.1f}, ^VIX {vix_chg:+.1f}%{term_zh})。")

        macro_squeeze = bool((tnx_px >= 4.90 and dxy_px >= 105.0) or hyg_chg <= -0.75 or (vix_term_ratio is not None and vix_term_ratio >= 1.0))

        if level == "NORMAL":
            if len(high_events) == 1 or opex_flag or nq_gap >= 0.90 or tqqq_gap_sigma >= 0.65 or tqqq_abs_gap >= abs_ec_thresh or macro_squeeze:
                level = "ELEVATED_CAUTION"
                if len(high_events) == 1:
                    e = high_events[0]
                    reasons_en.append(f"Scheduled High-impact event at {e['time_et']} ET ({e['country']} {e['title']}).")
                    reasons_zh.append(f"今日美东 {e['time_et']} 将发布高影响数据 ({e['country']} {e['title']})。")
                if opex_flag:
                    opex_lbl = "Triple-Witching OPEX" if triple_witch else "Monthly OPEX"
                    reasons_en.append(f"{opex_lbl} Friday — expect pinned gamma & closing-hour swings.")
                    reasons_zh.append(f"今日为{'四巫日' if triple_witch else '月度期权到期日'} —— 留意早盘与尾盘 Gamma 波动。")
                if nq_gap >= 0.90 or tqqq_gap_sigma >= 0.65 or tqqq_abs_gap >= abs_ec_thresh:
                    reasons_en.append(f"Large overnight gap ({tqqq_abs_gap:.2f}% / {tqqq_gap_sigma:.2f}σ) — watch VWAP / POC pullback before adding.")
                    reasons_zh.append(f"盘前跳空幅度偏大 ({tqqq_abs_gap:.2f}% / {tqqq_gap_sigma:.2f}σ) —— 谨防开盘追高，优先观察 VWAP / POC 回踩。")
                if macro_squeeze:
                    reasons_en.append(f"Macro liquidity stress (10Y {tnx_px:.2f}%, DXY {dxy_px:.1f}, HYG {hyg_chg:+.2f}%{f', VIX/VIX3M {vix_term_ratio:.2f}' if vix_term_ratio is not None else ''}) — tighten sizing.")
                    reasons_zh.append(f"宏观流动性承压 (10Y美债 {tnx_px:.2f}%, 美元 {dxy_px:.1f}, HYG {hyg_chg:+.2f}%{f', VIX/VIX3M {vix_term_ratio:.2f}' if vix_term_ratio is not None else ''}) —— 收紧仓位防二次冲击。")

            hot_holdings = [h for h in holdings_ranges if h.get("status_flag") in ("FLOOR_THREAT", "EARNINGS_HOT_ZONE")]
            if hot_holdings:
                level = "ELEVATED_CAUTION"
                syms = ", ".join(h["symbol"] for h in hot_holdings)
                reasons_en.append(f"Holdings requiring pre-bell defense check: {syms}.")
                reasons_zh.append(f"持仓标的出现底线/财报预警，开盘重点核查：{syms}。")

        if not reasons_en:
            reasons_en.append("Normal volatility & clean calendar terrain — execute setups respecting 09:30–10:00 Clearing Range.")
            reasons_zh.append("隔夜波动与日历环境正常 —— 遵循 09:30–10:00 ET 清理区间纪律按计划执行。")

        return {
            "level": level,
            "is_opex": opex_flag,
            "is_triple_witching": triple_witch,
            "reasons_en": reasons_en,
            "reasons_zh": reasons_zh,
        }

    @classmethod
    def build_bilingual_thesis(
        cls,
        market: str,
        temperature: Dict[str, Any],
        nq_sessions: Dict[str, Any],
        tqqq_range: Dict[str, Any],
        holdings_ranges: List[Dict[str, Any]],
        futures_quotes: Dict[str, Dict[str, Any]],
        calendar_events: List[Dict[str, Any]],
        stand_down: Dict[str, Any],
        overnight_news: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """100% deterministic, zero-LLM synthesis of Daily Thesis, Risks, and Opportunities."""
        score = float(temperature["score"])
        state = temperature["state"]
        vp = nq_sessions.get("volume_profile", {})
        poc = vp.get("poc")
        vah = vp.get("vah")
        val = vp.get("val")
        vwap = vp.get("vwap_5d")
        tqqq_sym = tqqq_range["symbol"]

        if stand_down["level"] == "STAND_DOWN":
            bias_en = "DEFENSIVE / STAND-DOWN BEFORE CATALYST"
            bias_zh = "防守观望 / 等待风险落地"
        elif state in ("WARM", "HOT") and tqqq_range["gap_sigma"] < 0.70:
            bias_en = "CONSTRUCTIVE LONG — BUY PULLBACKS TO VWAP / EXPECTED LOW"
            bias_zh = "温和偏多 —— 逢回踩 VWAP 或预期下沿关注承接"
        elif state == "HOT":
            bias_en = "EXTENDED GAP-UP — DO NOT CHASE OPENING BELL"
            bias_zh = "高开过热 —— 严禁在 09:30 开盘瞬间追高"
        elif state in ("FREEZE", "COOL"):
            bias_en = "CAUTIOUS / CAPITAL PRESERVATION — GUARD HOLDING FLOORS"
            bias_zh = "偏冷防守 —— 优先保护持仓证伪底线"
        else:
            bias_en = "BALANCED TWO-WAY — TRADE 09:30–10:00 CLEARING RANGE BREAK"
            bias_zh = "均衡震荡 —— 等待 09:30–10:00 ET 清理区间确立方向"

        asia_chg = nq_sessions.get("asia", {}).get("change_pct", 0.0)
        eu_chg = nq_sessions.get("europe", {}).get("change_pct", 0.0)
        nq_chg = float(futures_quotes.get("NQ=F", {}).get("change_pct") or 0.0)
        vxn_px = float(futures_quotes.get("^VXN", {}).get("price") or 0.0)
        tnx_chg = float(futures_quotes.get("^TNX", {}).get("change_pct") or 0.0)

        narrative_en = (
            f"Overnight NQ=F moved {nq_chg:+.2f}% overall (Asia session {asia_chg:+.2f}%, Europe {eu_chg:+.2f}%). "
            f"{nq_sessions.get('sweep_label_en', '')} "
            f"Pre-Market Temperature sits at {score}/100 ({temperature['label_en']}), projecting "
            f"{tqqq_sym} normal 1σ range at {tqqq_range['expected_low']}–{tqqq_range['expected_high']} "
            f"(±{tqqq_range['em_1sigma_pct']}% around {tqqq_range['ref_price']})."
        )
        narrative_zh = (
            f"纳指期货隔夜累计变动 {nq_chg:+.2f}%（亚盘 {asia_chg:+.2f}%，欧盘 {eu_chg:+.2f}%）。"
            f"{nq_sessions.get('sweep_label_zh', '')} "
            f"当前盘前综合温度 {score}/100（{temperature['label_zh']}），预测 {tqqq_sym} 今日 1σ 常规运行区间为 "
            f"{tqqq_range['expected_low']}–{tqqq_range['expected_high']}（参考价 {tqqq_range['ref_price']} ±{tqqq_range['em_1sigma_pct']}%）。"
        )

        confirming_en = (
            f"Hold above NQ=F 5D POC ({poc}) / VWAP ({vwap}) and break above 09:30–10:00 ET Clearing Range High; "
            f"{tqqq_sym} Value Area [{tqqq_range.get('val')}, {tqqq_range.get('vah')}]."
        )
        confirming_zh = (
            f"确认条件：NQ=F 站稳 5日成交密集区 POC ({poc}) 与 VWAP ({vwap}) 上方，并放量突破 09:30–10:00 ET 清理区间高点；"
            f"{tqqq_sym} 价值区间 [{tqqq_range.get('val')}, {tqqq_range.get('vah')}]。"
        )

        invalidation_en = (
            f"Thesis invalidates if NQ=F loses Overnight Low ({nq_sessions.get('overnight_low')}) & VAL ({val}), "
            f"or {tqqq_sym} breaks below Expected Low ({tqqq_range['expected_low']})."
        )
        invalidation_zh = (
            f"证伪底线：若 NQ=F 跌破隔夜低点 ({nq_sessions.get('overnight_low')}) 与价值下沿 VAL ({val})，"
            f"或 {tqqq_sym} 有效跌破预期下沿 ({tqqq_range['expected_low']})，立即放弃进攻假设。"
        )

        clearing_en = "Wait for the 09:30–10:00 ET Clearing Range (first 30m institutional inventory reset) before sizing new risk."
        clearing_zh = "开盘后前 30 分钟（09:30–10:00 ET）为机构隔夜挂单清理期，建议待清理区间高低点确立后再执行新仓。"

        # Risks & Opportunities (Deterministic, Actionable)
        risks: List[Dict[str, Any]] = []
        opportunities: List[Dict[str, Any]] = []

        if tqqq_range["status_flag"] == "CHASE_TRAP":
            risks.append({
                "severity": "HIGH",
                "symbol": tqqq_sym,
                "title_en": f"{tqqq_sym} Pre-Market Chase Trap (+{tqqq_range['gap_sigma']}σ Gap)",
                "title_zh": f"{tqqq_sym} 盘前高开追高风险 (+{tqqq_range['gap_sigma']}σ)",
                "detail_en": f"Overnight gap (+{tqqq_range['overnight_gap_pct']}%) already consumed >70% of 1σ daily budget ({tqqq_range['em_1sigma_pct']}%). Wait for VWAP/POC pullback.",
                "detail_zh": f"隔夜跳空 (+{tqqq_range['overnight_gap_pct']}%) 已消耗当日 70% 以上预期波幅 ({tqqq_range['em_1sigma_pct']}%)，谨防开盘冲高回落。",
            })
        elif tqqq_range["status_flag"] == "GAP_DOWN_SHOCK":
            risks.append({
                "severity": "HIGH",
                "symbol": tqqq_sym,
                "title_en": f"{tqqq_sym} Gap-Down Stress (-{tqqq_range['gap_sigma']}σ)",
                "title_zh": f"{tqqq_sym} 隔夜低开冲击 (-{tqqq_range['gap_sigma']}σ)",
                "detail_en": f"Watch {tqqq_range['expected_low']} / stress {tqqq_range['stress_low']} for stabilization before touching.",
                "detail_zh": f"观察预期下沿 {tqqq_range['expected_low']} 及压力底线 {tqqq_range['stress_low']} 是否止跌。",
            })

        if tnx_chg >= 1.2 or vxn_px >= 26.0:
            risks.append({
                "severity": "MEDIUM",
                "symbol": "^TNX/^VXN",
                "title_en": f"Macro Rate / Vol Headwind (10Y {tnx_chg:+.2f}%, VXN {vxn_px:.1f})",
                "title_zh": f"美债利率与波动率逆风 (10Y {tnx_chg:+.2f}%, VXN {vxn_px:.1f})",
                "detail_en": "Rising yields or elevated Nasdaq IV compress leveraged tech multiple expansion.",
                "detail_zh": "利率走高或 VXN 偏高将压制纳指高弹性标的日内延续性。",
            })

        for ev in [e for e in calendar_events if e.get("is_today") and e.get("impact") == "High"]:
            risks.append({
                "severity": "HIGH" if ev.get("is_high_risk_event") else "MEDIUM",
                "symbol": ev["country"],
                "title_en": f"Scheduled {ev['country']} High-Impact Release @ {ev['time_et']} ET: {ev['title']}",
                "title_zh": f"今日美东 {ev['time_et']} 高风险数据 ({ev['country']}): {ev['title']}",
                "detail_en": f"Forecast: {ev.get('forecast') or '--'} | Previous: {ev.get('previous') or '--'} — avoid opening fresh positions right into release.",
                "detail_zh": f"预期值: {ev.get('forecast') or '--'} | 前值: {ev.get('previous') or '--'} —— 数据公布瞬间谨防剧烈插针。",
            })

        for h in holdings_ranges:
            if h["status_flag"] == "FLOOR_THREAT":
                risks.append({
                    "severity": "HIGH",
                    "symbol": h["symbol"],
                    "title_en": f"Holding {h['symbol']} Testing Falsification Floor ({h['falsification_floor']})",
                    "title_zh": f"持仓 {h['symbol']} 逼近证伪止损底线 ({h['falsification_floor']})",
                    "detail_en": f"Pre-market {h['ref_price']} vs Expected Low {h['expected_low']}. Respect discipline exit if breached at close.",
                    "detail_zh": f"盘前参考价 {h['ref_price']}，预测下沿 {h['expected_low']}；若有效跌破底线请严格执行纪律。",
                })
            elif h["status_flag"] == "EARNINGS_HOT_ZONE":
                risks.append({
                    "severity": "HIGH",
                    "symbol": h["symbol"],
                    "title_en": f"Holding {h['symbol']} Earnings Hot Zone ({h['days_to_earnings']}d away)",
                    "title_zh": f"持仓 {h['symbol']} 处于财报窗口期（距财报 {h['days_to_earnings']} 天）",
                    "detail_en": f"Scheduled {h.get('next_earnings_date')} — expect elevated implied gap risk.",
                    "detail_zh": f"财报日期 {h.get('next_earnings_date')} —— 注意财报前后剧烈跳空风险。",
                })
            elif h["status_flag"] == "PROFIT_TARGET_TEST":
                opportunities.append({
                    "symbol": h["symbol"],
                    "title_en": f"Holding {h['symbol']} Approaching Profit Target ({h['target_sell_price']})",
                    "title_zh": f"持仓 {h['symbol']} 接近止盈目标价 ({h['target_sell_price']})",
                    "detail_en": f"Predicted High {h['expected_high']} reaches target sell ceiling — prepare staged profit trim.",
                    "detail_zh": f"日内预测上沿 {h['expected_high']} 已覆盖止盈目标，可提前规划分批兑现。",
                })

        if nq_sessions.get("sweep_status") in ("SWEPT_ASIA_LOW_RECLAIMED", "SWEPT_ASIA_HIGH_AND_HELD") and stand_down["level"] != "STAND_DOWN":
            opportunities.append({
                "symbol": tqqq_sym,
                "title_en": f"Overnight Liquidity Aligned ({nq_sessions['sweep_status'].replace('_', ' ').title()})",
                "title_zh": "隔夜流动性与欧盘接力共振",
                "detail_en": f"Watch {tqqq_sym} pullbacks toward {tqqq_range.get('poc') or tqqq_range['expected_low']} after 09:30–10:00 ET Clearing Range.",
                "detail_zh": f"待 09:30–10:00 清理区间确立后，关注 {tqqq_sym} 回踩 POC ({tqqq_range.get('poc')}) 或预期下沿机会。",
            })

        if score >= 55.0 and tqqq_range["gap_sigma"] < 0.65 and stand_down["level"] != "STAND_DOWN":
            opportunities.append({
                "symbol": tqqq_sym,
                "title_en": f"Clean Opening Range Budget ({tqqq_range['em_1sigma_pct']}% 1σ Room)",
                "title_zh": f"开盘波动预算充足（剩余 1σ 空间 {tqqq_range['em_1sigma_pct']}%）",
                "detail_en": f"Gap consumed only {tqqq_range['gap_sigma']}σ — full intraday runway to {tqqq_range['expected_high']} if Clearing Range breaks higher.",
                "detail_zh": f"隔夜仅消耗 {tqqq_range['gap_sigma']}σ 空间，若清理区间向上突破，上行目标可看至 {tqqq_range['expected_high']}。",
            })

        for n in overnight_news[:3]:
            sent = str(n.get("sentiment", "")).upper()
            if sent in ("NEGATIVE", "BEARISH") and len(risks) < 6:
                risks.append({
                    "severity": "MEDIUM",
                    "symbol": n.get("symbol", "MKT"),
                    "title_en": n.get("title", "Overnight Headline Risk"),
                    "title_zh": n.get("title", "隔夜负面新闻催化"),
                    "detail_en": f"{n.get('source', 'News')} · {n.get('published_at', '')}",
                    "detail_zh": f"{n.get('source', '新闻')} · {n.get('published_at', '')}",
                })
            elif sent in ("POSITIVE", "BULLISH") and len(opportunities) < 5:
                opportunities.append({
                    "symbol": n.get("symbol", "MKT"),
                    "title_en": n.get("title", "Overnight Positive Catalyst"),
                    "title_zh": n.get("title", "隔夜利好催化"),
                    "detail_en": f"{n.get('source', 'News')} · {n.get('published_at', '')}",
                    "detail_zh": f"{n.get('source', '新闻')} · {n.get('published_at', '')}",
                })

        if not opportunities:
            opportunities.append({
                "symbol": tqqq_sym,
                "title_en": "Patience & Clearing Range Edge",
                "title_zh": "保持耐心 · 等待清理区间确立",
                "detail_en": f"Monitor {tqqq_sym} reaction at VAL ({tqqq_range.get('val')}) and VAH ({tqqq_range.get('vah')}) during 09:30–10:00 ET.",
                "detail_zh": f"重点观察 09:30–10:00 ET 期间 {tqqq_sym} 在 VAL ({tqqq_range.get('val')}) 与 VAH ({tqqq_range.get('vah')}) 的量价反应。",
            })

        return {
            "daily_thesis": {
                "bias_en": bias_en,
                "bias_zh": bias_zh,
                "overnight_narrative_en": narrative_en,
                "overnight_narrative_zh": narrative_zh,
                "confirming_levels_en": confirming_en,
                "confirming_levels_zh": confirming_zh,
                "invalidation_rule_en": invalidation_en,
                "invalidation_rule_zh": invalidation_zh,
                "clearing_range_note_en": clearing_en,
                "clearing_range_note_zh": clearing_zh,
            },
            "risks": risks[:6],
            "opportunities": opportunities[:5],
        }

    @classmethod
    def _load_holding_positions(cls, session: Any = None) -> List[Dict[str, Any]]:
        """Loads strictly `bucket == 'HOLDING'` rows from SQLite (excludes WATCHLIST & REGULAR)."""
        try:
            from sqlmodel import Session as SqlSession, select
            from backend.database import engine
            from backend.models.db_models import UserWatchlistDB

            def _query(s: SqlSession) -> List[Dict[str, Any]]:
                rows = s.exec(
                    select(UserWatchlistDB).where(UserWatchlistDB.bucket == "HOLDING")
                ).all()
                return [
                    {
                        "symbol": r.symbol.upper().strip(),
                        "company_name": r.company_name,
                        "buy_in_price": r.buy_in_price,
                        "shares_held": r.shares_held,
                        "target_sell_price": r.target_sell_price,
                    }
                    for r in rows
                    if r.symbol
                ]

            if session is not None:
                return _query(session)
            with SqlSession(engine) as s:
                return _query(s)
        except Exception as exc:
            logger.debug("Could not load HOLDING positions: %s", exc)
            return []

    @classmethod
    def _fetch_overnight_news(cls, symbols: List[str], use_live: bool = True) -> List[Dict[str, Any]]:
        if not use_live:
            return []
        try:
            from backend.data_sources.news_client import NewsClient, parse_published_date
            raw_map = NewsClient.fetch_batch_stock_news(symbols[:6], force_refresh=False)
            now_utc = datetime.datetime.now(datetime.timezone.utc)
            cutoff = now_utc - datetime.timedelta(hours=18)
            fresh: List[Dict[str, Any]] = []
            seen_titles = set()
            # NewsClient.fetch_batch_stock_news returns Dict[symbol, List[Dict]]
            pairs = raw_map.items() if isinstance(raw_map, dict) else [("QQQ", raw_map if isinstance(raw_map, list) else [])]
            for sym_key, sym_items in pairs:
                if not isinstance(sym_items, list):
                    continue
                for item in sym_items:
                    if not isinstance(item, dict):
                        continue
                    title = str(item.get("title") or "").strip()
                    if not title or title in seen_titles:
                        continue
                    pub_dt = parse_published_date(str(item.get("published_at") or ""))
                    if pub_dt and pub_dt >= cutoff:
                        seen_titles.add(title)
                        fresh.append({
                            "title": title,
                            "source": item.get("source", "Market News"),
                            "url": item.get("url", ""),
                            "published_at": item.get("published_at", ""),
                            "symbol": item.get("symbol") or sym_key or "QQQ",
                            "sentiment": item.get("sentiment", "NEUTRAL"),
                        })
            return fresh[:8]
        except Exception as exc:
            logger.debug("Overnight news fetch failed: %s", exc)
            return []

    @classmethod
    def get_market_session_phase(cls, now_et: datetime.datetime) -> Dict[str, Any]:
        ny_tz = _get_ny_tz()
        ref_et = now_et.replace(tzinfo=ny_tz) if now_et.tzinfo is None else now_et.astimezone(ny_tz)
        weekday = ref_et.weekday()
        hhmm = ref_et.hour * 100 + ref_et.minute
        holiday = is_us_market_holiday(ref_et.date())
        trade_date_et = ref_et.date().isoformat()
        is_limit_order_only = False

        if weekday == 5 or (weekday == 6 and hhmm < 2100) or (weekday == 4 and hhmm >= 2000):
            phase = "WEEKEND_OR_HOLIDAY"
            label_en = "Market Weekend Pause (Reopens Sun 21:00 ET for 23/5 Overnight)"
            label_zh = "美股周末休市窗口（美东周日 21:00 开启 23/5 夜盘时段）"
        elif (weekday == 6 or weekday in (0, 1, 2, 3)) and hhmm >= 2100:
            next_td = get_next_trading_day(ref_et.date())
            tomorrow_cal = ref_et.date() + datetime.timedelta(days=1)
            if tomorrow_cal.weekday() < 5 and not is_us_market_holiday(tomorrow_cal):
                phase = "OVERNIGHT_23_5"
                trade_date_et = next_td.isoformat()
                is_limit_order_only = True
                label_en = f"US 23/5 Overnight Open (21:00–04:00 ET, Trade Date {trade_date_et}) — Limit Orders Only"
                label_zh = f"美股 23/5 夜盘开盘 (21:00–04:00 ET，归属交易日 {trade_date_et}) — 仅限限价单，流动性偏薄"
            else:
                phase = "WEEKEND_OR_HOLIDAY"
                label_en = "Market Holiday Eve — Overnight Session Closed"
                label_zh = "美股节假日休市前夕 —— 夜盘暂停交易"
        elif holiday:
            phase = "WEEKEND_OR_HOLIDAY"
            label_en = "Market Holiday — Exchanges Closed Until 21:00 ET"
            label_zh = "美股法定假日休市 —— 21:00 ET 前暂停交易"
        elif 2000 <= hhmm < 2100:
            phase = "CLEARING_PAUSE_23_5"
            label_en = "23/5 Daily Clearing & Corporate-Action Pause (20:00–21:00 ET)"
            label_zh = "23/5 每日清算与换日系统维护窗口 (20:00–21:00 ET)"
        elif hhmm < 400:
            phase = "OVERNIGHT_23_5"
            is_limit_order_only = True
            label_en = "US 23/5 Overnight Session Active (21:00–04:00 ET) — Limit Orders Only"
            label_zh = "美股 23/5 隔夜夜盘交易中 (21:00–04:00 ET) — 仅限限价单，警惕点差"
        elif hhmm < 920:
            phase = "PRE_MARKET_SCAN"
            label_en = "Pre-Market Active (04:00–09:30 ET) — Gathering Terrain Before 09:20 ET Briefing"
            label_zh = "美股盘前交易中 (04:00–09:30 ET) —— 正在汇总 09:20 ET 盘前定调简报"
        elif hhmm < 930:
            phase = "BRIEFING_WINDOW_LIVE"
            label_en = "09:20–09:30 ET Briefing Window LIVE — Finalize Daily Thesis"
            label_zh = "09:20–09:30 ET 盘前定调窗口已开启 —— 确认今日剧本与底线"
        elif hhmm < 1000:
            phase = "CLEARING_RANGE_OPEN"
            label_en = "09:30–10:00 ET Clearing Range Window — Let Opening Inventory Clear"
            label_zh = "09:30–10:00 ET 开盘清理区间 —— 观察机构首半小时真实方向"
        elif hhmm < 1600:
            phase = "REGULAR_SESSION"
            label_en = "Regular Cash Session Open — Compare Live Price vs Predicted Ranges"
            label_zh = "美股盘中正常交易时段 —— 实时对照盘前预测区间与底线"
        else:
            phase = "AFTER_HOURS"
            label_en = "North America After-Hours Session (16:00–20:00 ET)"
            label_zh = "北美盘后交易时段 (16:00–20:00 ET)"

        return {
            "phase": phase,
            "current_time_et": ref_et.strftime("%H:%M:%S ET"),
            "date_et": ref_et.strftime("%Y-%m-%d"),
            "trade_date_et": trade_date_et,
            "is_holiday": holiday,
            "is_limit_order_only": is_limit_order_only,
            "label_en": label_en,
            "label_zh": label_zh,
        }

    @classmethod
    def generate_pre_market_briefing(
        cls,
        market: str = "US",
        lang: str = "en",
        use_live: bool = True,
        force_refresh: bool = False,
        session: Any = None,
        now_override: Optional[datetime.datetime] = None,
        strategy_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Main public entrypoint returning the complete deterministic Pre-Market Kanban payload."""
        mkt = "CA" if (market or "US").strip().upper() == "CA" else "US"
        from backend.engines.too_busy_engine import TooBusyEngine

        profile_cfg = TooBusyEngine.resolve_strategy_profile(strategy_profile)
        profile_id = profile_cfg["id"] if profile_cfg is not None else None
        if profile_cfg is not None:
            v_map = TooBusyEngine.get_vehicle_map("TOO_BUSY_LONG_ONLY", mkt, strategy_profile=profile_id)
            tqqq_sym = str(v_map["long_etf"])
            primary_leverage = float(v_map["leverage"])
        else:
            tqqq_sym = "TQQQ.TO" if mkt == "CA" else "TQQQ"
            primary_leverage = 3.0

        ny_tz = _get_ny_tz()
        now_et = now_override or datetime.datetime.now(ny_tz)
        if now_et.tzinfo is None:
            now_et = now_et.replace(tzinfo=ny_tz)

        holdings = cls._load_holding_positions(session=session)
        holding_syms = [h["symbol"] for h in holdings]

        # Check 90s bounded briefing cache keyed by market + active strategy profile + sorted holdings
        holding_sig = ",".join(
            f"{h['symbol']}:{h.get('buy_in_price')}:{h.get('target_sell_price')}" for h in holdings
        )
        cache_key = f"{mkt}|{profile_id or 'LEGACY_3X'}|{holding_sig}"
        if use_live and not force_refresh and now_override is None:
            cached = _BRIEFING_CACHE.get(cache_key)
            if cached is not None:
                payload = dict(cached)
                payload["lang"] = lang
                payload["session_clock"] = cls.get_market_session_phase(now_et)
                return payload

        asia_indices: List[Dict[str, Any]] = []
        europe_indices: List[Dict[str, Any]] = []
        cross_assets: List[Dict[str, Any]] = []
        futures_map: Dict[str, Dict[str, Any]] = {}
        nq_bars_15m: List[Dict[str, Any]] = []
        calendar_events: List[Dict[str, Any]] = []
        cal_status = "UNAVAILABLE"
        tqqq_range: Dict[str, Any] = {}
        holdings_ranges: List[Dict[str, Any]] = []
        overnight_news: List[Dict[str, Any]] = []

        if use_live:
            with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
                asia_futs = [
                    pool.submit(cls._fetch_index_snapshot, s, en, zh, "ASIA", w, True, force_refresh)
                    for s, en, zh, w in ASIA_INDICES
                ]
                eu_futs = [
                    pool.submit(cls._fetch_index_snapshot, s, en, zh, "EUROPE", w, True, force_refresh)
                    for s, en, zh, w in EUROPE_INDICES
                ]
                ca_futs = [
                    pool.submit(cls._fetch_index_snapshot, s, en, zh, cat, 1.0, True, force_refresh)
                    for s, en, zh, cat in CROSS_ASSET_SPECS
                ]
                nq_chart_fut = pool.submit(
                    cls._fetch_yahoo_chart, "NQ=F", "interval=15m&range=5d&includePrePost=true", 5.5, force_refresh
                )
                cal_fut = pool.submit(cls.fetch_economic_calendar, True, force_refresh)
                news_fut = pool.submit(cls._fetch_overnight_news, list(dict.fromkeys([tqqq_sym, "QQQ"] + holding_syms)), True)

                asia_indices = [f.result() for f in asia_futs]
                europe_indices = [f.result() for f in eu_futs]
                cross_assets = [f.result() for f in ca_futs]
                futures_map = {item["symbol"]: item for item in cross_assets}
                nq_chart = nq_chart_fut.result()
                nq_bars_15m = cls._parse_intraday_bars(nq_chart)
                calendar_events, cal_status = cal_fut.result()
                overnight_news = news_fut.result()

            vxn_px = float(futures_map.get("^VXN", {}).get("price") or 20.0)
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                tqqq_fut = pool.submit(
                    cls.predict_asset_range, tqqq_sym, True, vxn_px, None, True, force_refresh, None, primary_leverage
                )
                hold_futs = [
                    pool.submit(cls.predict_asset_range, h["symbol"], False, vxn_px, h, True, force_refresh)
                    for h in holdings
                    if h["symbol"] != tqqq_sym
                ]
                tqqq_range = tqqq_fut.result()
                holdings_ranges = [f.result() for f in hold_futs]
        else:
            asia_indices = [cls._fetch_index_snapshot(s, en, zh, "ASIA", w, False) for s, en, zh, w in ASIA_INDICES]
            europe_indices = [cls._fetch_index_snapshot(s, en, zh, "EUROPE", w, False) for s, en, zh, w in EUROPE_INDICES]
            cross_assets = [cls._fetch_index_snapshot(s, en, zh, cat, 1.0, False) for s, en, zh, cat in CROSS_ASSET_SPECS]
            futures_map = {item["symbol"]: item for item in cross_assets}
            nq_bars_15m = cls.generate_deterministic_nq_15m_bars(now_et)
            calendar_events, cal_status = cls.fetch_economic_calendar(False)
            vxn_px = float(futures_map.get("^VXN", {}).get("price") or 20.8)
            tqqq_range = cls.predict_asset_range(tqqq_sym, True, vxn_px, None, False, False, None, primary_leverage)
            holdings_ranges = [
                cls.predict_asset_range(h["symbol"], False, vxn_px, h, False)
                for h in holdings
                if h["symbol"] != tqqq_sym
            ]

        nq_sessions = cls.slice_nq_sessions_and_profile(nq_bars_15m, ref_now_et=now_et)
        temperature = cls.compute_temperature(
            futures_quotes=futures_map,
            asia_indices=asia_indices,
            europe_indices=europe_indices,
            nq_sessions=nq_sessions,
            calendar_events=calendar_events,
            holdings_ranges=holdings_ranges,
            overnight_news=overnight_news,
            today_date=now_et.date(),
        )
        stand_down = cls.evaluate_stand_down(
            futures_quotes=futures_map,
            tqqq_range=tqqq_range,
            calendar_events=calendar_events,
            holdings_ranges=holdings_ranges,
            today_date=now_et.date(),
            leverage=primary_leverage,
        )
        thesis_bundle = cls.build_bilingual_thesis(
            market=mkt,
            temperature=temperature,
            nq_sessions=nq_sessions,
            tqqq_range=tqqq_range,
            holdings_ranges=holdings_ranges,
            futures_quotes=futures_map,
            calendar_events=calendar_events,
            stand_down=stand_down,
            overnight_news=overnight_news,
        )

        # Provenance telemetry
        all_quotes = asia_indices + europe_indices + cross_assets
        live_count = sum(1 for q in all_quotes if q.get("is_live"))
        failed_symbols = [q["symbol"] for q in all_quotes if not q.get("is_live")]
        if not use_live:
            data_source = "FALLBACK_DETERMINISTIC"
        elif live_count == len(all_quotes):
            data_source = "YAHOO_FINANCE_LIVE"
        elif live_count > 0:
            data_source = "PARTIAL_LIVE"
        else:
            data_source = "FALLBACK_DETERMINISTIC"

        # Current EOD Kanban Regime + Gold Trend Gate link (best-effort fast read)
        eod_regime_hint: Optional[Dict[str, Any]] = None
        gold_trend_status: Optional[Dict[str, Any]] = None
        try:
            reg = TooBusyEngine.evaluate_live_regime(
                strategy_profile=profile_id,
                strategy_mode="TOO_BUSY_LONG_ONLY",
                market=mkt,
                lang=lang,
                use_live=use_live,
                force_refresh=False,
            )
            gold_trend_status = reg.get("gold_sleeve") or TooBusyEngine.fetch_gold_trend_state(
                market=mkt, use_live=use_live, force_refresh=False
            )
            eod_regime_hint = {
                "strategy_profile": reg.get("strategy_profile"),
                "primary_etf": (reg.get("vehicles") or {}).get("long_etf", tqqq_sym),
                "gold_etf": (reg.get("vehicles") or {}).get("gold_etf"),
                "cash_etf": (reg.get("vehicles") or {}).get("cash_etf"),
                "regime_code": reg.get("regime_code"),
                "regime_label_en": reg.get("regime_label_en"),
                "regime_label_zh": reg.get("regime_label_zh"),
                "target_long_pct": reg.get("target_long_pct", 0),
                "target_gold_pct": reg.get("target_gold_pct", 0),
                "target_cash_pct": reg.get("target_cash_pct", 100),
            }
        except Exception:
            eod_regime_hint = None

        asset_ranges = [tqqq_range] + holdings_ranges
        result = {
            "market": mkt,
            "lang": lang,
            "strategy_profile": profile_id,
            "primary_etf": tqqq_sym,
            "primary_leverage": primary_leverage,
            "gold_trend_status": gold_trend_status,
            "data_source": data_source,
            "calendar_source": cal_status,
            "calendar_verified": cal_status in ("FOREXFACTORY_LIVE", "DETERMINISTIC_OFFLINE"),
            "failed_symbols": failed_symbols,
            "generated_at_et": now_et.strftime("%Y-%m-%d %H:%M:%S ET"),
            "session_clock": cls.get_market_session_phase(now_et),
            "temperature": temperature,
            "stand_down": stand_down,
            "daily_thesis": thesis_bundle["daily_thesis"],
            "risks": thesis_bundle["risks"],
            "opportunities": thesis_bundle["opportunities"],
            "asset_ranges": asset_ranges,
            "holdings_count": len(holdings_ranges),
            "global_markets": {
                "asia": asia_indices,
                "europe": europe_indices,
                "cross_assets": cross_assets,
            },
            "nq_sessions": nq_sessions,
            "calendar_events": calendar_events,
            "overnight_news": overnight_news,
            "eod_regime_hint": eod_regime_hint,
        }

        if use_live and now_override is None:
            _BRIEFING_CACHE.set(cache_key, result, ttl=90.0)

        return result
