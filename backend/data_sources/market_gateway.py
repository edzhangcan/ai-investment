"""
Unified Market Data Gateway (`PL-755.1`).
Single canonical Yahoo Finance v8 chart fetcher with single-flight coalescing,
bounded TTL caching, circuit breaking, and normalized OHLCV / close extraction.
"""

import datetime
import time
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

from backend.core.market_time import get_ny_tz
from backend.core.resilience import BROWSER_USER_AGENT, create_ttl_cache, fetch_json_resilient

_GATEWAY_CHART_CACHE = create_ttl_cache("market_gateway_charts", max_size=512, default_ttl=180.0)
_GATEWAY_PRICE_CACHE = create_ttl_cache("market_gateway_prices", max_size=256, default_ttl=30.0)

_DAILY_RANGE_RANK: Dict[str, int] = {
    "1d": 1,
    "5d": 2,
    "1mo": 3,
    "3mo": 4,
    "6mo": 5,
    "1y": 6,
    "2y": 7,
    "5y": 8,
    "6y": 9,
    "max": 10,
}


def _parse_chart_query(query_string: str) -> Tuple[str, str, bool]:
    """Extracts canonical `(range_str, interval, include_pre_post)` from a Yahoo chart query string."""
    parsed = urllib.parse.parse_qs(query_string or "", keep_blank_values=False)
    range_str = (parsed.get("range", ["5d"])[0] or "5d").strip().lower()
    interval = (parsed.get("interval", ["1d"])[0] or "1d").strip().lower()
    pre_post_raw = (parsed.get("includePrePost", ["false"])[0] or "false").strip().lower()
    include_pre_post = pre_post_raw in ("1", "true", "yes")
    return range_str, interval, include_pre_post


def _parse_chart_period_params(query_string: str) -> Tuple[Optional[str], Optional[str]]:
    """Extracts optional `(period1, period2)` Unix epoch bounds from a Yahoo chart query string."""
    parsed = urllib.parse.parse_qs(query_string or "", keep_blank_values=False)
    p1 = (parsed.get("period1", [None])[0] or "").strip() or None
    p2 = (parsed.get("period2", [None])[0] or "").strip() or None
    return p1, p2


class MarketDataGateway:
    """Shared single-flight market data gateway consolidating Yahoo Finance v8 calls."""

    @classmethod
    def clear_caches(cls) -> None:
        _GATEWAY_CHART_CACHE.invalidate()
        _GATEWAY_PRICE_CACHE.invalidate()

    @classmethod
    def fetch_chart(
        cls,
        symbol: str,
        range_str: str = "5d",
        interval: str = "1d",
        *,
        ttl_seconds: float = 180.0,
        force_refresh: bool = False,
        use_live: bool = True,
        include_pre_post: bool = False,
        timeout: float = 4.5,
        extra_query: str = "",
        fetcher: Any = None,
        period1: Optional[str] = None,
        period2: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Fetches one Yahoo Finance v8 chart result object with single-flight coalescing.
        Reuses longer cached daily charts when caller asks for a shorter window of the same symbol.
        """
        if not use_live:
            return None

        sym = str(symbol or "").strip().upper()
        if not sym:
            return None

        rng = (range_str or "5d").strip().lower()
        ivl = (interval or "1d").strip().lower()
        pre = bool(include_pre_post)
        p1 = str(period1).strip() if period1 else None
        p2 = str(period2).strip() if period2 else None

        if p1 is not None:
            # Bucket period2 to 1-hour windows so consecutive calls reuse cached multi-year history
            p2_bucket = p2
            if p2 is not None and p2.isdigit():
                p2_bucket = str((int(p2) // 3600) * 3600)
            cache_key = f"{sym}|p:{p1}:{p2_bucket or 'now'}|{ivl}|{int(pre)}"
        else:
            cache_key = f"{sym}|{rng}|{ivl}|{int(pre)}"

        if not force_refresh:
            cached = _GATEWAY_CHART_CACHE.get(cache_key, ttl_override=ttl_seconds)
            if cached is not None:
                return cached

            # Cross-window reuse for daily bars (e.g. 2y/1y/3mo chart satisfies 5d/1mo callers)
            if p1 is None and ivl == "1d" and not pre and rng in _DAILY_RANGE_RANK:
                req_rank = _DAILY_RANGE_RANK[rng]
                for sup_rng, sup_rank in _DAILY_RANGE_RANK.items():
                    if sup_rank > req_rank:
                        sup_key = f"{sym}|{sup_rng}|1d|0"
                        sup_chart = _GATEWAY_CHART_CACHE.get(sup_key, ttl_override=ttl_seconds)
                        if sup_chart is not None:
                            return sup_chart

        if p1 is not None:
            qs_parts = [f"period1={urllib.parse.quote(p1)}"]
            if p2 is not None:
                qs_parts.append(f"period2={urllib.parse.quote(p2)}")
            qs_parts.append(f"interval={urllib.parse.quote(ivl)}")
        else:
            qs_parts = [f"range={urllib.parse.quote(rng)}", f"interval={urllib.parse.quote(ivl)}"]
        if pre:
            qs_parts.append("includePrePost=true")
        if extra_query:
            qs_parts.append(extra_query.lstrip("&"))
        if force_refresh:
            qs_parts.append(f"_ts={int(time.time() * 1000)}")
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym, safe='=')}?{'&'.join(qs_parts)}"

        headers: Dict[str, str] = {"User-Agent": BROWSER_USER_AGENT}
        if force_refresh:
            headers["Cache-Control"] = "no-cache"
            headers["Pragma"] = "no-cache"

        fetch_fn = fetcher if callable(fetcher) else fetch_json_resilient

        def _load() -> Optional[Dict[str, Any]]:
            data = fetch_fn(
                url,
                host_key="yahoo_chart",
                timeout=timeout,
                retries=1,
                extra_headers=headers,
                force_refresh=force_refresh,
            )
            if not isinstance(data, dict):
                return None
            results = (data.get("chart") or {}).get("result") or []
            return results[0] if results else None

        return _GATEWAY_CHART_CACHE.get_or_load(
            cache_key,
            _load,
            ttl=ttl_seconds,
            force_refresh=force_refresh,
        )

    @classmethod
    def fetch_chart_query(
        cls,
        symbol: str,
        query_string: str,
        *,
        ttl_seconds: float = 180.0,
        timeout: float = 4.5,
        force_refresh: bool = False,
        use_live: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Adapter accepting raw Yahoo query strings like `interval=1d&range=5d` or `period1=...` canonically."""
        rng, ivl, pre = _parse_chart_query(query_string)
        p1, p2 = _parse_chart_period_params(query_string)
        return cls.fetch_chart(
            symbol,
            range_str=rng,
            interval=ivl,
            ttl_seconds=ttl_seconds,
            force_refresh=force_refresh,
            use_live=use_live,
            include_pre_post=pre,
            timeout=timeout,
            period1=p1,
            period2=p2,
        )

    @classmethod
    def fetch_latest_price_with_provenance(
        cls,
        symbol: str,
        default_price: float = 100.0,
        *,
        use_live: bool = True,
        force_refresh: bool = False,
        ttl_seconds: float = 30.0,
    ) -> Tuple[float, str]:
        """Returns `(price, provenance)` where provenance is `LIVE` | `CACHED_LIVE` | `FALLBACK_DEFAULT`."""
        sym = str(symbol or "").upper().strip()
        if not use_live or not sym:
            return float(default_price), "FALLBACK_DEFAULT"

        if not force_refresh:
            cached = _GATEWAY_PRICE_CACHE.get(sym, ttl_override=ttl_seconds)
            if cached is not None:
                return float(cached), "CACHED_LIVE"

        chart = cls.fetch_chart(
            sym,
            range_str="5d",
            interval="1d",
            ttl_seconds=ttl_seconds,
            force_refresh=force_refresh,
            use_live=True,
            timeout=3.5,
        )
        if chart:
            meta_p = (chart.get("meta") or {}).get("regularMarketPrice")
            if meta_p and float(meta_p) > 0:
                val = round(float(meta_p), 2)
                _GATEWAY_PRICE_CACHE.set(sym, val, ttl=ttl_seconds)
                return val, "LIVE"
            closes = cls.extract_closes(chart)
            if closes:
                val = round(float(closes[-1]), 2)
                _GATEWAY_PRICE_CACHE.set(sym, val, ttl=ttl_seconds)
                return val, "LIVE"

        return float(default_price), "FALLBACK_DEFAULT"

    @staticmethod
    def extract_closes(chart: Optional[Dict[str, Any]]) -> List[float]:
        """Extracts positive non-null daily/intraday close floats from a Yahoo chart object."""
        if not isinstance(chart, dict):
            return []
        quote = ((chart.get("indicators") or {}).get("quote") or [{}])[0]
        raw = quote.get("close") or []
        out: List[float] = []
        for c in raw:
            if c is None:
                continue
            try:
                v = float(c)
                if v > 0:
                    out.append(v)
            except (TypeError, ValueError):
                continue
        return out

    @staticmethod
    def extract_ohlc_bars(
        chart: Optional[Dict[str, Any]],
        ny_tz: Optional[datetime.tzinfo] = None,
    ) -> Dict[str, Dict[str, float]]:
        """Extracts realized daily OHLC bars keyed by NY trading date `YYYY-MM-DD`."""
        if not isinstance(chart, dict):
            return {}
        tz = ny_tz or get_ny_tz()
        ts_list = chart.get("timestamp") or []
        quote = ((chart.get("indicators") or {}).get("quote") or [{}])[0]
        opens = quote.get("open") or []
        highs = quote.get("high") or []
        lows = quote.get("low") or []
        closes = quote.get("close") or []

        bars: Dict[str, Dict[str, float]] = {}
        for idx, ts in enumerate(ts_list):
            if ts is None:
                continue
            c = closes[idx] if idx < len(closes) else None
            h = highs[idx] if idx < len(highs) else None
            l = lows[idx] if idx < len(lows) else None
            o = opens[idx] if idx < len(opens) else None
            if c is None or float(c) <= 0:
                continue
            c_val = round(float(c), 4)
            h_val = round(float(h), 4) if h is not None and float(h) > 0 else c_val
            l_val = round(float(l), 4) if l is not None and float(l) > 0 else c_val
            o_val = round(float(o), 4) if o is not None and float(o) > 0 else c_val
            d_str = datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).astimezone(tz).strftime("%Y-%m-%d")
            bars[d_str] = {
                "open": o_val,
                "high": h_val,
                "low": l_val,
                "close": c_val,
            }
        return bars
