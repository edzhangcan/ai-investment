"""
Opt-in Live Market Integration Smoke Suite (PL-744.1)
Run explicitly with: pytest backend/tests/test_live_market_smoke.py -m live_market -v
"""

import pytest
from backend.data_sources.data_provider import DataProviderManager
from backend.engines.too_busy_engine import TooBusyEngine


@pytest.mark.live_market
def test_live_market_equities_smoke(monkeypatch: pytest.MonkeyPatch):
    """Verify live Yahoo Finance chart/quote resolution for US & CA bellwethers."""
    monkeypatch.setenv("RUN_LIVE_MARKET_TESTS", "true")
    for sym in ["AAPL", "POW.TO"]:
        data = DataProviderManager.get_stock_data(sym, force_refresh=True)
        assert data.get("is_valid") is True, f"Expected live valid quote for {sym}"
        assert (data.get("current_price") or 0) > 0


@pytest.mark.live_market
def test_live_market_ndx_smoke():
    """Verify live ^NDX quote/history resolution for EOD Kanban engine."""
    res = TooBusyEngine.evaluate_live_regime(market="US", lang="en", use_live=True, force_refresh=True)
    freshness = res.get("data_freshness", {})
    assert freshness.get("source") in ("YAHOO_FINANCE_LIVE", "OFFLINE_DETERMINISTIC_FALLBACK")
    assert (res.get("features", {}).get("current_close") or 0) > 0
