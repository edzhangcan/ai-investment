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

from backend.core.resilience import create_ttl_cache, fetch_json_resilient as _default_fetch_json_resilient
from backend.data_sources.market_gateway import MarketDataGateway

fetch_json_resilient = _default_fetch_json_resilient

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
        custom_fetcher = (
            fetch_json_resilient
            if fetch_json_resilient is not _default_fetch_json_resilient
            else None
        )
        chart = MarketDataGateway.fetch_chart(
            _CACHE_KEY,
            range_str="5d",
            interval="1d",
            ttl_seconds=_FX_TTL_SECONDS,
            force_refresh=force_refresh,
            use_live=True,
            timeout=4.0,
            fetcher=custom_fetcher,
        )
        if isinstance(chart, dict):
            meta_px = (chart.get("meta") or {}).get("regularMarketPrice")
            rate_val: Optional[float] = None
            if meta_px and float(meta_px) > 0.5:
                rate_val = float(meta_px)
            else:
                closes = [c for c in MarketDataGateway.extract_closes(chart) if c > 0.5]
                if closes:
                    rate_val = closes[-1]

            if rate_val is not None:
                if True:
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
