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
    get_market_structure_events,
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


# Static Tier-1 USD/CAD/G7 Macro Fallback Schedule (2026-2027) consulted only when
# live ForexFactory fails/returns empty so FOMC/CPI/NFP/BoJ/ECB/BoE never fail open silently.
STATIC_TIER1_MACRO_EVENTS_2026_2027: Tuple[Tuple[str, str, str], ...] = (
    ("2026-12-09", "14:00", "FOMC Rate Decision & SEP (Static Schedule)"),
    ("2026-12-10", "08:30", "US CPI m/m (Static Schedule)"),
    ("2026-12-18", "00:00", "BoJ Policy Rate Decision (Static Schedule)"),
    ("2026-12-23", "08:30", "Core PCE Price Index (Static Schedule)"),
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
    # 2027 BoJ / ECB / BoE Policy Rate Static Fallback Dates
    ("2027-01-22", "00:00", "BoJ Policy Rate Decision (Static Schedule)"),
    ("2027-03-19", "00:00", "BoJ Policy Rate Decision (Static Schedule)"),
    ("2027-04-30", "00:00", "BoJ Policy Rate Decision (Static Schedule)"),
    ("2027-06-18", "00:00", "BoJ Policy Rate Decision (Static Schedule)"),
    ("2027-07-30", "00:00", "BoJ Policy Rate Decision (Static Schedule)"),
    ("2027-09-17", "00:00", "BoJ Policy Rate Decision (Static Schedule)"),
    ("2027-10-29", "00:00", "BoJ Policy Rate Decision (Static Schedule)"),
    ("2027-12-17", "00:00", "BoJ Policy Rate Decision (Static Schedule)"),
    ("2027-02-04", "08:15", "ECB Main Refinancing Rate Decision (Static Schedule)"),
    ("2027-03-18", "08:15", "ECB Main Refinancing Rate Decision (Static Schedule)"),
    ("2027-04-29", "08:15", "ECB Main Refinancing Rate Decision (Static Schedule)"),
    ("2027-06-10", "08:15", "ECB Main Refinancing Rate Decision (Static Schedule)"),
    ("2027-07-22", "08:15", "ECB Main Refinancing Rate Decision (Static Schedule)"),
    ("2027-09-09", "08:15", "ECB Main Refinancing Rate Decision (Static Schedule)"),
    ("2027-10-28", "08:15", "ECB Main Refinancing Rate Decision (Static Schedule)"),
    ("2027-12-16", "08:15", "ECB Main Refinancing Rate Decision (Static Schedule)"),
    ("2027-02-04", "07:00", "BoE Official Bank Rate Decision (Static Schedule)"),
    ("2027-03-18", "07:00", "BoE Official Bank Rate Decision (Static Schedule)"),
    ("2027-05-06", "07:00", "BoE Official Bank Rate Decision (Static Schedule)"),
    ("2027-06-17", "07:00", "BoE Official Bank Rate Decision (Static Schedule)"),
    ("2027-08-05", "07:00", "BoE Official Bank Rate Decision (Static Schedule)"),
    ("2027-09-23", "07:00", "BoE Official Bank Rate Decision (Static Schedule)"),
    ("2027-11-04", "07:00", "BoE Official Bank Rate Decision (Static Schedule)"),
    ("2027-12-16", "07:00", "BoE Official Bank Rate Decision (Static Schedule)"),
)


def get_static_tier1_macro_events(allowed_dates: set[str], today_str: str) -> List[Dict[str, Any]]:
    """Returns fallback Tier-1 USD/CAD/G7 macro releases matching allowed_dates from static 2026-2027 schedule."""
    matched: List[Dict[str, Any]] = []
    for date_et, time_et, title in STATIC_TIER1_MACRO_EVENTS_2026_2027:
        if date_et not in allowed_dates:
            continue
        if "BoJ" in title or "Bank of Japan" in title:
            ctry, cat = "JPY", "CENTRAL_BANK_G7"
        elif "ECB" in title or "European Central Bank" in title:
            ctry, cat = "EUR", "CENTRAL_BANK_G7"
        elif "BoE" in title or "Bank of England" in title:
            ctry, cat = "GBP", "CENTRAL_BANK_G7"
        elif "Canada" in title or "BoC" in title:
            ctry, cat = "CAD", "MACRO_CAD"
        else:
            ctry, cat = "USD", "MACRO_USD"
        matched.append({
            "title": title,
            "country": ctry,
            "category": cat,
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
        title = str(item.get("title") or "Economic Release")
        is_g7_cb = (
            country in ("JPY", "EUR", "GBP")
            and impact == "High"
            and bool(_facade()._G7_CENTRAL_BANK_PATTERN.search(title))
        )
        if not is_g7_cb and (country not in ("USD", "CAD") or impact not in ("High", "Medium")):
            continue
        date_raw = str(item.get("date") or "")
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
        category = (
            "CENTRAL_BANK_G7"
            if is_g7_cb
            else ("MACRO_CAD" if country == "CAD" else "MACRO_USD")
        )
        is_high_risk = True if is_g7_cb else (impact == "High" and bool(_facade()._HIGH_RISK_EVENT_PATTERN.search(title)))
        events.append({
            "title": title,
            "country": country,
            "category": category,
            "impact": impact,
            "date_et": date_et,
            "time_et": dt_et.strftime("%H:%M"),
            "forecast": str(item.get("forecast") or ""),
            "previous": str(item.get("previous") or ""),
            "is_today": date_et == today_str,
            "is_high_risk_event": is_high_risk,
        })

    events.sort(key=lambda e: (e["date_et"], e["time_et"], 0 if e["impact"] == "High" else 1))
    _facade()._CALENDAR_CACHE.set(
        cal_cache_key,
        {"events": events, "status": "LIVE"},
        ttl=_facade()._CALENDAR_CACHE_TTL_SECONDS,
    )
    return events, "FOREXFACTORY_LIVE"

def fetch_ndx_bellwether_earnings(
    cls,
    ref_et: datetime.datetime,
    target_date_et: str,
    use_live: bool = True,
    force_refresh: bool = False,
) -> List[Dict[str, Any]]:
    """
    Scans curated ^NDX mega-cap & semiconductor bellwethers for earnings landing tonight (AFTER_CLOSE)
    or next session pre-market (PRE_MARKET). Cached 6h, parallel with 2.5s timeout, strictly fail-open.
    """
    if not use_live:
        return []
    today_str = ref_et.date().isoformat()
    cache_key = f"{today_str}|{target_date_et}"
    if not force_refresh:
        cached = _facade()._BELLWETHER_EARNINGS_CACHE.get(cache_key)
        if isinstance(cached, list):
            return list(cached)

    from backend.data_sources.yahoo_direct import fetch_yahoo_next_earnings_detail

    basket = _facade().NDX_BELLWETHER_BASKET
    raw_matches: List[Dict[str, str]] = []
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=5)
    try:
        fut_map = {
            pool.submit(fetch_yahoo_next_earnings_detail, sym, force_refresh): sym
            for sym in basket
        }
        done, _ = concurrent.futures.wait(list(fut_map.keys()), timeout=2.5)
        for fut in done:
            try:
                detail = fut.result()
            except Exception:
                continue
            if not isinstance(detail, dict):
                continue
            d_et = str(detail.get("date_et") or "")
            sess = str(detail.get("session") or "TBD").upper()
            if (d_et == today_str and sess in ("AFTER_CLOSE", "TBD")) or (
                d_et == target_date_et and sess in ("PRE_MARKET", "TBD")
            ):
                raw_matches.append(detail)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    mega_core = _facade().NDX_MEGA_CAP_CORE
    mega_cap_hits = sum(1 for m in raw_matches if m.get("symbol") in mega_core)
    out: List[Dict[str, Any]] = []
    for m in raw_matches:
        sym = str(m.get("symbol") or "").upper()
        d_et = str(m.get("date_et") or target_date_et)
        sess = str(m.get("session") or "TBD").upper()
        t_et = str(m.get("time_et") or ("16:30" if d_et == today_str else "08:00"))
        escalates = bool(sym == "NVDA" or mega_cap_hits >= 2)
        sess_lbl = "After Close" if d_et == today_str else "Pre-Market"
        out.append({
            "title": f"{sym} Earnings ({sess_lbl})",
            "event_code": f"EARNINGS_{sym}",
            "symbol": sym,
            "category": "BELLWETHER_EARNINGS",
            "country": "USD",
            "impact": "High" if escalates else "Medium",
            "date_et": d_et,
            "time_et": t_et,
            "session": sess,
            "window_scope": "AFTER_CLOSE" if d_et == today_str else "PRE_MARKET",
            "forecast": "",
            "previous": "",
            "is_today": d_et == today_str,
            "is_high_risk_event": escalates,
            "escalates_cap": escalates,
        })

    out.sort(key=lambda e: (e["date_et"], e["time_et"], e["symbol"]))
    _facade()._BELLWETHER_EARNINGS_CACHE.set(
        cache_key, out, ttl=_facade()._EARNINGS_CACHE_TTL_SECONDS
    )
    return out


def get_next_session_macro_events(
    cls,
    now_et: Optional[datetime.datetime] = None,
    use_live: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Returns Tier-1 USD macro, G7 central bank (BoJ/ECB/BoE), algorithmic Market Structure
    (Triple Witching / ^NDX Annual Reconstitution / S&P 500 Quarterly Rebalance), and ^NDX
    bellwether earnings catalysts across active closing & next-session windows.
    """
    ny_tz = _facade()._get_ny_tz()
    ref_et = now_et or datetime.datetime.now(ny_tz)
    if ref_et.tzinfo is None:
        ref_et = ref_et.replace(tzinfo=ny_tz)
    else:
        ref_et = ref_et.astimezone(ny_tz)

    hhmm = ref_et.hour * 100 + ref_et.minute
    today_date = ref_et.date()
    today_str = today_date.isoformat()
    is_trading_today = today_date.weekday() < 5 and not is_us_market_holiday(today_date)
    if is_trading_today and hhmm < 930:
        target_date = today_date
    else:
        target_date = get_next_trading_day(today_date)
    target_date_str = target_date.strftime("%Y-%m-%d")

    events, cal_src = cls.fetch_economic_calendar(
        use_live=use_live, force_refresh=force_refresh, now_override=ref_et
    )
    matching: List[Dict[str, Any]] = []
    intraday_pending: List[Dict[str, Any]] = []
    for e in events:
        if not bool(e.get("is_high_risk_event")):
            continue
        ctry = str(e.get("country") or "").upper()
        d_et = str(e.get("date_et") or "")
        t_et = str(e.get("time_et") or "00:00")
        if ctry == "USD" and d_et == target_date_str:
            matching.append(e)
        elif ctry in ("JPY", "EUR", "GBP"):
            # Capture next-session G7 CB decisions AND overnight Tokyo/BoJ decisions stamped >=16:00 ET today
            if d_et == target_date_str or (d_et == today_str and t_et >= "16:00"):
                matching.append(e)
        # Same-day upcoming Tier-1 USD/G7 events (e.g., 14:00 ET FOMC Minutes viewed at 11:20 ET)
        if is_trading_today and 930 <= hhmm < 1600 and d_et == today_str and ctry in ("USD", "JPY", "EUR", "GBP"):
            try:
                ev_h, ev_m = (int(x) for x in t_et.split(":")[:2])
                ev_hhmm = ev_h * 100 + ev_m
            except Exception:
                ev_hhmm = 0
            if ev_hhmm > hhmm:
                intraday_pending.append(e)

    # Algorithmic Market Structure events (Quad Witching + S&P 500 / ^NDX Rebalances & Annual Reconstitution)
    # Checked on BOTH today (if <= 16:00 ET, active closing-bell MOC risk) AND target_date (eve preview)
    struct_events: List[Dict[str, Any]] = []
    if is_trading_today and hhmm <= 1600:
        struct_events.extend(get_market_structure_events(today_date, today_str=today_str))
    if target_date != today_date or not (is_trading_today and hhmm <= 1600):
        struct_events.extend(get_market_structure_events(target_date, today_str=today_str))
    matching.extend(struct_events)

    # Curated ^NDX bellwether earnings (live current-window only; Yahoo returns upcoming earnings relative to today)
    advisory_events: List[Dict[str, Any]] = []
    if use_live:
        wall_today = datetime.datetime.now(ny_tz).date()
        if abs((today_date - wall_today).days) <= 2:
            try:
                bellwether_evs = cls.fetch_ndx_bellwether_earnings(
                    ref_et=ref_et,
                    target_date_et=target_date_str,
                    use_live=True,
                    force_refresh=force_refresh,
                )
                for be in bellwether_evs:
                    if be.get("escalates_cap"):
                        matching.append(be)
                    else:
                        advisory_events.append(be)
            except Exception as exc:
                _facade().logger.debug("Bellwether earnings scan skipped: %s", exc)

    deduped: List[Dict[str, Any]] = []
    seen_ev = set()
    for e in matching:
        k = (str(e.get("date_et") or ""), str(e.get("event_code") or e.get("title") or ""))
        if k in seen_ev:
            continue
        seen_ev.add(k)
        deduped.append(e)
    deduped.sort(key=lambda e: (str(e.get("date_et") or ""), str(e.get("time_et") or "00:00"), str(e.get("title") or "")))

    intraday_pending.sort(key=lambda e: (str(e.get("date_et") or ""), str(e.get("time_et") or "00:00"), str(e.get("title") or "")))
    catalyst_categories = sorted({str(e.get("category") or "MACRO_USD") for e in deduped})
    return {
        "target_date_et": target_date_str,
        "calendar_source": cal_src,
        "calendar_verified": cal_src == "FOREXFACTORY_LIVE",
        "high_risk_events": deduped,
        "intraday_pending_events": intraday_pending,
        "advisory_events": advisory_events,
        "catalyst_categories": catalyst_categories,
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
