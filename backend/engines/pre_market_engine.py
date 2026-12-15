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
import urllib.parse
import concurrent.futures
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)

from backend.core.market_time import (
    get_ny_tz,
    is_us_market_holiday,
    get_next_trading_day,
    is_opex_day,
)
from backend.core.resilience import BoundedTTLCache, create_ttl_cache, fetch_json_resilient
from backend.data_sources.market_gateway import MarketDataGateway, _GATEWAY_CHART_CACHE

_PM_LOCK = threading.RLock()
_MARKET_CACHE_TTL_SECONDS = 180.0     # 3-minute live market TTL
_CALENDAR_CACHE_TTL_SECONDS = 1800.0  # 30-minute economic calendar TTL
_EARNINGS_CACHE_TTL_SECONDS = 21600.0 # 6-hour earnings date TTL

_CHART_CACHE = _GATEWAY_CHART_CACHE
_CALENDAR_CACHE: BoundedTTLCache[str, Dict[str, Any]] = create_ttl_cache(
    "premarket_calendar", max_size=4, default_ttl=_CALENDAR_CACHE_TTL_SECONDS
)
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
    r"(FOMC|Federal Funds|Interest Rate Decision|Rate Statement|Bank of Canada|BoC|Overnight Rate|Retail Sales|CPI\b|Core CPI|PPI\b|Core PPI|Non-Farm|NFP|Payrolls|PCE Price)",
    re.IGNORECASE,
)


_get_ny_tz = get_ny_tz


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
    ("2027-01-14", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-02-12", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-03-11", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-04-14", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-05-13", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-06-11", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-07-15", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-08-12", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-09-15", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-10-15", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-11-12", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-12-13", "08:30", "US PPI m/m (Static Schedule)"),
    ("2027-01-15", "08:30", "US Retail Sales m/m (Static Schedule)"),
    ("2027-01-27", "09:45", "Bank of Canada Overnight Rate Decision (Static Schedule)"),
    ("2027-03-10", "09:45", "Bank of Canada Overnight Rate Decision (Static Schedule)"),
    ("2027-04-21", "09:45", "Bank of Canada Overnight Rate Decision (Static Schedule)"),
    ("2027-06-02", "09:45", "Bank of Canada Overnight Rate Decision (Static Schedule)"),
    ("2027-07-21", "09:45", "Bank of Canada Overnight Rate Decision (Static Schedule)"),
    ("2027-09-08", "09:45", "Bank of Canada Overnight Rate Decision (Static Schedule)"),
    ("2027-10-20", "09:45", "Bank of Canada Overnight Rate Decision (Static Schedule)"),
    ("2027-12-08", "09:45", "Bank of Canada Overnight Rate Decision (Static Schedule)"),
    ("2027-01-19", "08:30", "Canada CPI y/y (Static Schedule)"),
    ("2027-02-16", "08:30", "Canada CPI y/y (Static Schedule)"),
    ("2027-03-16", "08:30", "Canada CPI y/y (Static Schedule)"),
)


def get_static_tier1_macro_events(allowed_dates: set[str], today_str: str) -> List[Dict[str, Any]]:
    """Returns fallback Tier-1 USD/CAD macro releases matching allowed_dates from static 2026-2027 schedule."""
    matched: List[Dict[str, Any]] = []
    for date_et, time_et, title in STATIC_TIER1_MACRO_EVENTS_2026_2027:
        if date_et not in allowed_dates:
            continue
        ctry = "CAD" if ("Canada" in title or "BoC" in title) else "USD"
        matched.append({
            "title": title,
            "country": ctry,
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


from backend.engines.pre_market import (
    calendar as _calendar,
    ranges as _ranges,
    sweeps as _sweeps,
    thesis as _thesis,
)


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


    _fetch_yahoo_chart = staticmethod(_sweeps._fetch_yahoo_chart)
    _fetch_index_snapshot = classmethod(_sweeps._fetch_index_snapshot)
    _parse_intraday_bars = classmethod(_sweeps._parse_intraday_bars)
    generate_deterministic_nq_15m_bars = classmethod(_sweeps.generate_deterministic_nq_15m_bars)
    slice_nq_sessions_and_profile = classmethod(_sweeps.slice_nq_sessions_and_profile)
    _compute_volume_profile = staticmethod(_sweeps._compute_volume_profile)
    fetch_economic_calendar = classmethod(_calendar.fetch_economic_calendar)
    get_next_session_macro_events = classmethod(_calendar.get_next_session_macro_events)
    _fetch_next_earnings_date = classmethod(_calendar._fetch_next_earnings_date)
    get_market_session_phase = classmethod(_calendar.get_market_session_phase)
    compute_temperature = classmethod(_ranges.compute_temperature)
    predict_asset_range = classmethod(_ranges.predict_asset_range)
    evaluate_stand_down = classmethod(_ranges.evaluate_stand_down)
    build_bilingual_thesis = classmethod(_thesis.build_bilingual_thesis)
    _load_holding_positions = classmethod(_thesis._load_holding_positions)
    _fetch_overnight_news = classmethod(_thesis._fetch_overnight_news)
    generate_pre_market_briefing = classmethod(_thesis.generate_pre_market_briefing)
