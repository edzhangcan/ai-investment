"""
==============================================================================
Pure-Stdlib Direct Yahoo Finance v10 quoteSummary + Earnings Client (PL-743.2)
==============================================================================
Replaces `yfinance` (.info / .fast_info / .calendar) with zero 3rd-party dependencies:
  1. `_YahooCrumbSession`: Manages Yahoo Finance session cookie (`fc.yahoo.com`)
     and `crumb` (`query2.finance.yahoo.com/v1/test/getcrumb`) via `CookieJar`,
     cached for 6h with automatic single-retry refresh on HTTP 401/403.
  2. `fetch_yahoo_quote_summary`: Calls `/v10/finance/quoteSummary/{symbol}` across
     `price,summaryDetail,defaultKeyStatistics,financialData,assetProfile,calendarEvents`,
     unwrapping `{raw, fmt}` dicts into the flat schema expected by DataProviderManager,
     backed by `BoundedTTLCache(max_size=512, default_ttl=86400)` and `CircuitBreaker`.
  3. `fetch_yahoo_next_earnings_date`: Extracts next `"YYYY-MM-DD"` earnings date.
==============================================================================
"""

from __future__ import annotations

import datetime
import http.cookiejar
import json
import logging
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional, Tuple

from backend.core.resilience import (
    BROWSER_USER_AGENT,
    BoundedTTLCache,
    get_circuit_breaker,
)

logger = logging.getLogger(__name__)

_QUOTESUMMARY_MODULES = (
    "price,summaryDetail,defaultKeyStatistics,financialData,assetProfile,calendarEvents"
)

_QUOTESUMMARY_CACHE: BoundedTTLCache[str, Dict[str, Any]] = BoundedTTLCache(
    name="yahoo_quotesummary",
    max_size=512,
    default_ttl=86400.0,
)


def _raw(node: Any, key: str) -> Any:
    """Unwrap Yahoo v10 `{ 'raw': value, 'fmt': '...' }` fields cleanly."""
    if not isinstance(node, dict):
        return None
    val = node.get(key)
    if isinstance(val, dict) and "raw" in val:
        return val["raw"]
    return val


class _YahooCrumbSession:
    """Thread-safe Yahoo Finance Cookie + Crumb session manager (6-hour TTL)."""

    _TTL_SEC = 21600.0

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._opener: Optional[urllib.request.OpenerDirector] = None
        self._crumb: Optional[str] = None
        self._fetched_at: float = 0.0

    def invalidate(self) -> None:
        with self._lock:
            self._opener = None
            self._crumb = None
            self._fetched_at = 0.0

    def get_session(self, force_new: bool = False) -> Tuple[Optional[urllib.request.OpenerDirector], Optional[str]]:
        now = time.monotonic()
        with self._lock:
            if (
                not force_new
                and self._opener is not None
                and self._crumb
                and (now - self._fetched_at) < self._TTL_SEC
            ):
                return self._opener, self._crumb

            jar = http.cookiejar.CookieJar()
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
            headers = {"User-Agent": BROWSER_USER_AGENT, "Accept": "*/*"}

            # Step 1: Acquire Yahoo consent/session cookie (fc.yahoo.com commonly returns 404 with Set-Cookie)
            try:
                req_cookie = urllib.request.Request("https://fc.yahoo.com", headers=headers)
                with opener.open(req_cookie, timeout=4.0):
                    pass
            except urllib.error.HTTPError:
                pass
            except Exception as exc:
                logger.debug("Yahoo cookie seed step failed: %s", exc)

            # Step 2: Fetch crumb using captured cookie jar
            try:
                req_crumb = urllib.request.Request(
                    "https://query2.finance.yahoo.com/v1/test/getcrumb",
                    headers=headers,
                )
                with opener.open(req_crumb, timeout=4.0) as resp:
                    crumb = resp.read().decode("utf-8").strip()
                if crumb and "<" not in crumb:
                    self._opener = opener
                    self._crumb = crumb
                    self._fetched_at = time.monotonic()
                    return opener, crumb
            except Exception as exc:
                logger.debug("Yahoo crumb acquisition failed: %s", exc)

            return None, None


_CRUMB_SESSION = _YahooCrumbSession()


def _normalize_quote_summary(result_obj: Dict[str, Any]) -> Dict[str, Any]:
    """Flatten Yahoo v10 quoteSummary module payload into yfinance-compatible `.info` keys."""
    price_m = result_obj.get("price") or {}
    summary_m = result_obj.get("summaryDetail") or {}
    stats_m = result_obj.get("defaultKeyStatistics") or {}
    fin_m = result_obj.get("financialData") or {}
    profile_m = result_obj.get("assetProfile") or {}
    cal_m = result_obj.get("calendarEvents") or {}

    earnings_node = cal_m.get("earnings") or {}
    ed_list = earnings_node.get("earningsDate") or []
    ts_start = None
    ts_end = None
    if isinstance(ed_list, list) and ed_list:
        first = ed_list[0]
        ts_start = first.get("raw") if isinstance(first, dict) else first
        if len(ed_list) > 1:
            second = ed_list[1]
            ts_end = second.get("raw") if isinstance(second, dict) else second

    info: Dict[str, Any] = {
        "sharesOutstanding": _raw(stats_m, "sharesOutstanding"),
        "impliedSharesOutstanding": _raw(stats_m, "impliedSharesOutstanding"),
        "marketCap": _raw(price_m, "marketCap") or _raw(summary_m, "marketCap"),
        "longName": price_m.get("longName"),
        "shortName": price_m.get("shortName"),
        "sector": profile_m.get("sector"),
        "industry": profile_m.get("industry"),
        "trailingPE": _raw(summary_m, "trailingPE"),
        "forwardPE": _raw(summary_m, "forwardPE") or _raw(stats_m, "forwardPE"),
        "priceToSalesTrailing12Months": _raw(summary_m, "priceToSalesTrailing12Months"),
        "operatingCashflow": _raw(fin_m, "operatingCashflow"),
        "freeCashflow": _raw(fin_m, "freeCashflow"),
        "totalRevenue": _raw(fin_m, "totalRevenue"),
        "revenueGrowth": _raw(fin_m, "revenueGrowth"),
        "totalDebt": _raw(fin_m, "totalDebt"),
        "totalCash": _raw(fin_m, "totalCash"),
        "beta": _raw(summary_m, "beta") or _raw(stats_m, "beta"),
        "financialCurrency": fin_m.get("financialCurrency") or price_m.get("currency"),
        "bookValue": _raw(stats_m, "bookValue"),
        "dividendRate": _raw(summary_m, "dividendRate"),
        "dividendYield": _raw(summary_m, "dividendYield"),
        "returnOnEquity": _raw(fin_m, "returnOnEquity"),
        "priceToBook": _raw(stats_m, "priceToBook"),
        "earningsTimestamp": ts_start,
        "earningsTimestampStart": ts_start,
        "earningsTimestampEnd": ts_end,
    }
    return {k: v for k, v in info.items() if v is not None}


def fetch_yahoo_quote_summary(symbol: str, force_refresh: bool = False) -> Dict[str, Any]:
    """
    Fetch flattened Yahoo v10 quoteSummary metadata with:
      - BoundedTTLCache (24h TTL, max 512 entries, single-flight coalescing)
      - CircuitBreaker ("yahoo_quotesummary")
      - Single-retry cookie+crumb refresh on HTTP 401/403
    """
    sym = (symbol or "").strip().upper()
    if not sym:
        return {}

    breaker = get_circuit_breaker("yahoo_quotesummary", failure_threshold=5, recovery_timeout=45.0)

    def _load() -> Dict[str, Any]:
        if not breaker.allow_request():
            logger.debug("CircuitBreaker[yahoo_quotesummary] rejected %s", sym)
            return {}

        encoded_sym = urllib.parse.quote(sym)
        crumb_refreshed = False

        for attempt in range(2):
            opener, crumb = _CRUMB_SESSION.get_session(force_new=crumb_refreshed)
            if opener is None or not crumb:
                breaker.record_failure()
                return {}

            url = (
                f"https://query2.finance.yahoo.com/v10/finance/quoteSummary/{encoded_sym}"
                f"?modules={_QUOTESUMMARY_MODULES}&crumb={urllib.parse.quote(crumb)}"
            )
            req = urllib.request.Request(
                url,
                headers={"User-Agent": BROWSER_USER_AGENT, "Accept": "application/json"},
            )
            try:
                with opener.open(req, timeout=4.5) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                results = (payload.get("quoteSummary") or {}).get("result") or []
                breaker.record_success()
                if not results:
                    return {}
                return _normalize_quote_summary(results[0])
            except urllib.error.HTTPError as exc:
                if exc.code in (400, 404):
                    return {}
                if exc.code in (401, 403) and not crumb_refreshed:
                    crumb_refreshed = True
                    _CRUMB_SESSION.invalidate()
                    continue
                if exc.code in (429, 500, 502, 503, 504) and attempt == 0:
                    time.sleep(0.15 + random.uniform(0.0, 0.15))
                    continue
                breaker.record_failure()
                return {}
            except Exception as exc:
                if attempt == 0:
                    time.sleep(0.12 + random.uniform(0.0, 0.12))
                    continue
                logger.debug("Yahoo v10 quoteSummary failed for %s: %s", sym, exc)
                breaker.record_failure()
                return {}
        return {}

    res = _QUOTESUMMARY_CACHE.get_or_load(sym, _load, force_refresh=force_refresh)
    return dict(res) if isinstance(res, dict) else {}


def fetch_yahoo_next_earnings_detail(symbol: str, force_refresh: bool = False) -> Optional[Dict[str, str]]:
    """
    Return next earnings date & session bucket aligned to America/New_York (ET) using Yahoo v10 quoteSummary.
    Avoids UTC day-shift bugs on post-close US earnings (e.g. 16:30-19:30 ET).
    """
    info = fetch_yahoo_quote_summary(symbol, force_refresh=force_refresh)
    raw_ts = (
        info.get("earningsTimestamp")
        or info.get("earningsTimestampStart")
        or info.get("earningsTimestampEnd")
    )
    if not raw_ts:
        return None
    try:
        from backend.core.market_time import get_ny_tz

        ny_tz = get_ny_tz()
        dt_et = datetime.datetime.fromtimestamp(float(raw_ts), tz=datetime.timezone.utc).astimezone(ny_tz)
        hhmm = dt_et.hour * 100 + dt_et.minute
        if hhmm == 0:
            session = "TBD"
        elif hhmm < 930:
            session = "PRE_MARKET"
        elif hhmm >= 1600:
            session = "AFTER_CLOSE"
        else:
            session = "INTRADAY"
        return {
            "symbol": symbol.upper().strip(),
            "date_et": dt_et.strftime("%Y-%m-%d"),
            "time_et": dt_et.strftime("%H:%M"),
            "session": session,
        }
    except Exception:
        return None


def fetch_yahoo_next_earnings_date(symbol: str, force_refresh: bool = False) -> Optional[str]:
    """Return next earnings date formatted as 'YYYY-MM-DD' (America/New_York) using Yahoo v10 quoteSummary."""
    detail = fetch_yahoo_next_earnings_detail(symbol, force_refresh=force_refresh)
    return detail["date_et"] if detail else None
