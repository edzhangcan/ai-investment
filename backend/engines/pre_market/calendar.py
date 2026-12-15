"""_facade().PreMarketEngine calendar domain logic (zero LLM deps)."""

import concurrent.futures
import datetime
import json
import logging
import math
import re
import sys
import time
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

from backend.core.market_time import (
    get_next_trading_day,
    get_ny_tz,
    is_opex_day,
    is_us_market_holiday,
)
from backend.data_sources.market_gateway import MarketDataGateway


def _facade():
    return sys.modules["backend.engines.pre_market_engine"]


def fetch_json_resilient(*args, **kwargs):
    return _facade().fetch_json_resilient(*args, **kwargs)


def fetch_economic_calendar(
    cls,
    use_live: bool = True,
    force_refresh: bool = False,
    now_override: Optional[datetime.datetime] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    """Fetches ForexFactory economic calendar via resilient client (plus nextweek JSON on Fri->Mon rollover)."""
    ny_tz = _facade()._get_ny_tz()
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

    next_td = get_next_trading_day(now_et.date())
    need_next_week = next_td.isocalendar()[:2] != now_et.date().isocalendar()[:2]
    cal_cache_key = f"ff_events|{now_et.strftime('%Y-%m-%d')}|{int(need_next_week)}"

    if not force_refresh:
        cal_entry = _facade()._CALENDAR_CACHE.get(cal_cache_key)
        if isinstance(cal_entry, dict) and cal_entry.get("status") == "LIVE":
            return list(cal_entry.get("events") or []), "FOREXFACTORY_LIVE"
    urls = ["https://nfs.faireconomy.media/ff_calendar_thisweek.json"]
    if need_next_week:
        urls.append("https://nfs.faireconomy.media/ff_calendar_nextweek.json")

    raw_items: List[Dict[str, Any]] = []
    any_success = False
    headers = {"User-Agent": _facade()._BROWSER_UA}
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
        fallback_events = _facade().get_static_tier1_macro_events(allowed_dates, today_str)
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
            "is_high_risk_event": impact == "High" and bool(_facade()._HIGH_RISK_EVENT_PATTERN.search(title)),
        })

    events.sort(key=lambda e: (e["date_et"], e["time_et"], 0 if e["impact"] == "High" else 1))
    _facade()._CALENDAR_CACHE.set(
        cal_cache_key,
        {"events": events, "status": "LIVE"},
        ttl=_facade()._CALENDAR_CACHE_TTL_SECONDS,
    )
    return events, "FOREXFACTORY_LIVE"

def get_next_session_macro_events(
    cls,
    now_et: Optional[datetime.datetime] = None,
    use_live: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Returns Tier-1 USD macro releases scheduled for the upcoming cash open / next trading session."""
    ny_tz = _facade()._get_ny_tz()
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

def _fetch_next_earnings_date(cls, symbol: str, use_live: bool = True) -> Optional[str]:
    if not use_live:
        return None
    sym = symbol.upper().strip()

    def _load() -> Optional[str]:
        try:
            from backend.data_sources.yahoo_direct import fetch_yahoo_next_earnings_date
            return fetch_yahoo_next_earnings_date(sym)
        except Exception as exc:
            _facade().logger.debug("Earnings calendar unavailable for %s: %s", sym, exc)
        return None

    return _facade()._EARNINGS_CACHE.get_or_load(sym, _load, ttl=_facade()._EARNINGS_CACHE_TTL_SECONDS, cache_none=True)

def get_market_session_phase(cls, now_et: datetime.datetime) -> Dict[str, Any]:
    ny_tz = _facade()._get_ny_tz()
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
