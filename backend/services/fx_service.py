"""
Single Authoritative USD/CAD Foreign Exchange Rate Service (`DI-02`, `PL-754.1`).

Fetches live `CAD=X` from Yahoo Finance v8 chart API via `fetch_json_resilient`,
caches results in a registered `BoundedTTLCache` (15-minute TTL), and returns
explicit provenance (`LIVE` | `CACHED_LIVE` | `FALLBACK_ESTIMATE`).
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from backend.core.resilience import BROWSER_USER_AGENT, create_ttl_cache, fetch_json_resilient

logger = logging.getLogger(__name__)

DEFAULT_USDCAD_FALLBACK = 1.368
_FX_TTL_SECONDS = 900.0
_FX_CACHE = create_ttl_cache("pl754_fx_usdcad", max_size=8, default_ttl=_FX_TTL_SECONDS)
_CACHE_KEY = "CAD=X"


def get_usdcad_rate(
    use_live: Optional[bool] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Returns `{pair, rate, provenance, as_of_utc}`.
    Uses cached live `CAD=X` in production; respects `TESTING=true` offline determinism
    unless `use_live=True` is passed explicitly.
    """
    eff_live = (os.getenv("TESTING") != "true") if use_live is None else bool(use_live)
    now_iso = datetime.now(timezone.utc).isoformat()

    if not force_refresh:
        cached = _FX_CACHE.get(_CACHE_KEY)
        if isinstance(cached, dict) and float(cached.get("rate") or 0.0) > 0.5:
            return {
                "pair": "USD/CAD",
                "rate": float(cached["rate"]),
                "provenance": "CACHED_LIVE" if cached.get("is_live") else "FALLBACK_ESTIMATE",
                "as_of_utc": str(cached.get("as_of_utc") or now_iso),
            }

    if eff_live:
        url = "https://query1.finance.yahoo.com/v8/finance/chart/CAD=X?range=5d&interval=1d"
        data = fetch_json_resilient(
            url,
            host_key="yahoo_chart",
            timeout=4.0,
            retries=1,
            extra_headers={"User-Agent": BROWSER_USER_AGENT},
            force_refresh=force_refresh,
        )
        if isinstance(data, dict):
            results = (data.get("chart") or {}).get("result") or []
            if results:
                chart = results[0]
                meta_px = (chart.get("meta") or {}).get("regularMarketPrice")
                rate_val: Optional[float] = None
                if meta_px and float(meta_px) > 0.5:
                    rate_val = float(meta_px)
                else:
                    closes = [
                        float(c)
                        for c in (((chart.get("indicators") or {}).get("quote") or [{}])[0].get("close") or [])
                        if c is not None and float(c) > 0.5
                    ]
                    if closes:
                        rate_val = closes[-1]

                if rate_val is not None:
                    rounded = round(rate_val, 4)
                    entry = {"rate": rounded, "is_live": True, "as_of_utc": now_iso}
                    _FX_CACHE.set(_CACHE_KEY, entry, ttl=_FX_TTL_SECONDS)
                    return {
                        "pair": "USD/CAD",
                        "rate": rounded,
                        "provenance": "LIVE",
                        "as_of_utc": now_iso,
                    }

    return {
        "pair": "USD/CAD",
        "rate": DEFAULT_USDCAD_FALLBACK,
        "provenance": "FALLBACK_ESTIMATE",
        "as_of_utc": now_iso,
    }
