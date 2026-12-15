"""
Hermetic Regression Matrix for PL-758 (Epic 44):
MarketDataGateway period1/period2 forwarding, Fail-Closed Data Integrity,
Calendar Cache & Safe Live Exits (`TC-758-01` through `TC-758-08`).
"""

from __future__ import annotations

from datetime import datetime, date
from unittest.mock import patch
from zoneinfo import ZoneInfo

from backend.data_sources.market_gateway import MarketDataGateway
import backend.engines.pre_market_engine as pm_mod
from backend.engines.pre_market_engine import PreMarketEngine
import backend.engines.too_busy_engine as tb_mod
from backend.engines.too_busy_engine import TooBusyEngine


def test_tc_758_01_gateway_preserves_period1_period2_without_range_5d():
    """TC-758-01: MarketDataGateway forwards period1/period2 cleanly without injecting range=5d."""
    MarketDataGateway.clear_caches()
    captured_urls: list[str] = []

    def fake_fetch(url: str, **kwargs):
        captured_urls.append(url)
        return {
            "chart": {
                "result": [
                    {
                        "timestamp": [1765000000 + i * 86400 for i in range(5)],
                        "indicators": {"quote": [{"close": [25000.0 + i for i in range(5)]}]},
                    }
                ]
            }
        }

    res1 = MarketDataGateway.fetch_chart(
        "^NDX",
        use_live=True,
        force_refresh=True,
        fetcher=fake_fetch,
        period1="496972800",
        period2="1765740000",
        interval="1d",
    )
    assert res1 is not None
    assert len(captured_urls) == 1
    assert "period1=496972800" in captured_urls[0]
    assert "period2=1765740000" in captured_urls[0]
    assert "range=" not in captured_urls[0]

    # Adapter query string must preserve period1/period2 too and reuse cache within same 1h bucket
    res2 = MarketDataGateway.fetch_chart_query(
        "^NDX",
        "period1=496972800&period2=1765740120&interval=1d",
        force_refresh=False,
        use_live=True,
    )
    assert res2 is not None
    assert len(captured_urls) == 1


def test_tc_758_02_tiered_ndx_fetch_and_fail_closed_outage_lock():
    """TC-758-02: get_ndx_daily_bars falls back period1 -> range=max -> range=2y; outage locks EOD cleanly."""
    MarketDataGateway.clear_caches()
    tb_mod._NDX_LIVE_CACHE["timestamp"] = 0.0
    tb_mod._NDX_LIVE_CACHE["bars"] = []
    tb_mod._NDX_LIVE_CACHE["is_live_source"] = False

    # Case A: period1 fails (too few bars), range=2y succeeds cleanly with >=252 bars
    fake_2y = {
        "timestamp": [1735000000 + i * 86400 for i in range(260)],
        "indicators": {"quote": [{"close": [24000.0 + i * 5.0 for i in range(260)]}]},
    }

    def fake_gateway(symbol, qs, **kwargs):
        if "range=2y" in qs:
            return fake_2y
        return {"timestamp": [1765000000], "indicators": {"quote": [{"close": [25000.0]}]}}

    with patch.object(TooBusyEngine, "_fetch_yahoo_chart_json", side_effect=fake_gateway):
        bars = TooBusyEngine.get_ndx_daily_bars(use_live=True, force_refresh=True)
    assert len(bars) == 260
    assert tb_mod._NDX_LIVE_CACHE["is_live_source"] is True

    # Case B: total live ^NDX chart outage -> DATA_UNAVAILABLE_FAIL_CLOSED + rebalance_locked=True (zero hybrid poisoning)
    tb_mod._NDX_LIVE_CACHE["is_live_source"] = False
    with (
        patch.object(TooBusyEngine, "get_ndx_daily_bars", return_value=TooBusyEngine.generate_deterministic_ndx_history()),
        patch.object(TooBusyEngine, "fetch_live_price", return_value=25951.63),
        patch.object(TooBusyEngine, "fetch_live_price_with_provenance", return_value=(25951.63, "LIVE")),
    ):
        tb_mod._NDX_LIVE_CACHE["is_live_source"] = False
        reg = TooBusyEngine.evaluate_live_regime(use_live=True, force_refresh=True)
    assert reg["signal_status"] == "DATA_UNAVAILABLE_FAIL_CLOSED"
    assert reg["rebalance_locked"] is True
    assert reg["target_long_pct"] == 0.0
    assert reg["target_cash_pct"] == 100.0
    assert reg["data_freshness"]["source"] == "DATA_UNAVAILABLE_FAIL_CLOSED"
    # Confirm live quote was NOT pasted onto synthetic history
    assert reg["features"]["current_close"] != 25951.63


def test_tc_758_03_fail_closed_vol_and_gold_outages():
    """TC-758-03: Outages on ^VXN/^VIX fail closed to stress (>=28/^VIX>=23); GLD outage forces trend_on=False."""
    tb_mod._GOLD_TREND_CACHE.invalidate()
    with patch.object(TooBusyEngine, "_fetch_yahoo_chart_json", return_value=None):
        gld_st = TooBusyEngine.fetch_gold_trend_state(market="US", use_live=True, force_refresh=True)
    assert gld_st["trend_on"] is False
    assert gld_st["source"] == "UNAVAILABLE_FAIL_CLOSED"

    real_bars = [("2026-01-01", 25000.0 + i * 2.0) for i in range(260)]
    tb_mod._NDX_LIVE_CACHE["is_live_source"] = True

    def fake_prov(sym, use_live=True, force_refresh=False):
        if sym in ("^VXN", "^VIX"):
            return TooBusyEngine.DEFAULT_ETF_PRICES[sym], "FALLBACK_DEFAULT"
        return 25500.0, "LIVE"

    with (
        patch.object(TooBusyEngine, "get_ndx_daily_bars", return_value=real_bars),
        patch.object(TooBusyEngine, "fetch_live_price", return_value=25520.0),
        patch.object(TooBusyEngine, "fetch_live_price_with_provenance", side_effect=fake_prov),
        patch.object(TooBusyEngine, "fetch_gold_trend_state", return_value=gld_st),
        patch.object(PreMarketEngine, "get_next_session_macro_events", return_value={"high_risk_events": [], "target_date_et": "2026-12-15", "calendar_source": "FOREXFACTORY_LIVE", "calendar_verified": True}),
    ):
        tb_mod._NDX_LIVE_CACHE["is_live_source"] = True
        reg = TooBusyEngine.evaluate_live_regime(use_live=True, force_refresh=False, strategy_profile="PRISM_SHIELD_2X")
    assert reg["vol_provenance"] == "FALLBACK_STRESS"
    assert reg["features"]["vxn_level"] >= 28.0
    assert reg["features"]["vix_level"] >= 23.0
    assert reg["gold_sleeve"]["trend_on"] is False


def test_tc_758_04_calendar_cache_honors_now_override_and_unavailable_caution():
    """TC-758-04: now_override hits _CALENDAR_CACHE cleanly; UNAVAILABLE calendar fails cautious in Pre-Market."""
    pm_mod._CALENDAR_CACHE.invalidate()
    ny_tz = ZoneInfo("America/New_York")
    ref = datetime(2026, 12, 15, 10, 0, tzinfo=ny_tz)
    calls = 0

    def fake_ff(url, **kwargs):
        nonlocal calls
        calls += 1
        return [
            {
                "title": "Retail Sales m/m",
                "country": "USD",
                "impact": "High",
                "date": "2026-12-16T08:30:00-05:00",
                "forecast": "0.3%",
                "previous": "0.2%",
            }
        ]

    with patch("backend.engines.pre_market_engine.fetch_json_resilient", side_effect=fake_ff):
        for _ in range(5):
            ev_info = PreMarketEngine.get_next_session_macro_events(now_et=ref, use_live=True, force_refresh=False)
            assert ev_info["calendar_source"] == "FOREXFACTORY_LIVE"
    assert calls == 1

    # Cautious scoring when calendar is UNAVAILABLE
    temp = PreMarketEngine.compute_temperature(
        futures_quotes={"NQ=F": {"change_pct": 0.0, "is_live": True}, "^VXN": {"price": 20.0, "is_live": True}},
        asia_indices=[],
        europe_indices=[],
        nq_sessions={"sweep_status": "INSIDE_ASIA_RANGE"},
        calendar_events=[],
        holdings_ranges=[],
        overnight_news=[],
        today_date=date(2026, 12, 15),
        calendar_source="UNAVAILABLE",
    )
    f5 = next(f for f in temp["factors"] if f["key"] == "catalyst_risk")
    assert f5["score"] <= 40.0

    sd = PreMarketEngine.evaluate_stand_down(
        futures_quotes={"NQ=F": {"change_pct": 0.0, "is_live": True}, "^VXN": {"price": 20.0, "is_live": True}},
        tqqq_range={"symbol": "QLD", "gap_sigma": 0.1, "overnight_gap_pct": 0.2},
        calendar_events=[],
        holdings_ranges=[],
        today_date=date(2026, 12, 15),
        leverage=2.0,
        calendar_source="UNAVAILABLE",
    )
    assert sd["level"] in ("ELEVATED_CAUTION", "STAND_DOWN")
    assert any("unavailable" in r.lower() for r in sd["reasons_en"])


def test_tc_758_05_hysteresis_never_blocks_zero_exit_or_20pct_cut():
    """TC-758-05: Live rebalance bypasses 25% hysteresis for 0% exits and >=20% defensive cuts."""
    # Hold ~20% TQQQ ($2,000 + $8,000 cash = $10,000, legacy no-Gold mode) and target drops to 0% despite 25% hysteresis
    tkt_zero = TooBusyEngine.compute_rebalance_ticket(
        strategy_mode="TOO_BUSY_LONG_ONLY",
        market="US",
        cash_balance=8000.0,
        current_long_shares=20,
        current_cash_etf_shares=0,
        hysteresis_pct=25.0,
        custom_long_price=100.0,
        custom_cash_etf_price=100.0,
        override_target_long_pct=0.0,
        use_live=False,
    )
    assert tkt_zero["rebalance_required"] is True
    assert tkt_zero["exit_override_applied"] is True
    assert any(s["action"] == "SELL" and s["symbol"] == "TQQQ" and s["shares"] == 20 for s in tkt_zero["order_steps"])

    # Hold ~40% TQQQ and target drops 20% -> 20% while hysteresis is 25% -> still executes defensive cut
    tkt_cut = TooBusyEngine.compute_rebalance_ticket(
        strategy_mode="TOO_BUSY_LONG_ONLY",
        market="US",
        cash_balance=6000.0,
        current_long_shares=40,
        current_cash_etf_shares=0,
        hysteresis_pct=25.0,
        custom_long_price=100.0,
        custom_cash_etf_price=100.0,
        override_target_long_pct=20.0,
        use_live=False,
    )
    assert tkt_cut["rebalance_required"] is True
    assert tkt_cut["exit_override_applied"] is True
    assert any(s["action"] == "SELL" and s["symbol"] == "TQQQ" for s in tkt_cut["order_steps"])


def test_tc_758_06_zero_balance_never_emits_phantom_1000_orders():
    """TC-758-06: $0 cash and 0 shares emits empty orders (never invents $1,000 BUY tickets)."""
    tkt = TooBusyEngine.compute_rebalance_ticket(
        strategy_profile="PRISM_SHIELD_2X",
        strategy_mode="TOO_BUSY_LONG_ONLY",
        market="US",
        cash_balance=0.0,
        current_long_shares=0,
        current_short_shares=0,
        current_gold_shares=0,
        current_cash_etf_shares=0,
        hysteresis_pct=25.0,
        override_target_long_pct=100.0,
        use_live=False,
    )
    assert tkt["total_equity"] == 0.0
    assert tkt["rebalance_required"] is False
    assert tkt["order_steps"] == []


def test_tc_758_07_partial_live_premarket_excludes_dead_fallback_symbols():
    """TC-758-07: PARTIAL_LIVE temperature ignores failed fallback symbols instead of diluting with calm defaults."""
    temp = PreMarketEngine.compute_temperature(
        futures_quotes={
            "NQ=F": {"change_pct": -2.0, "is_live": True},
            "ES=F": {"change_pct": 0.5, "is_live": False},
            "RTY=F": {"change_pct": 0.5, "is_live": False},
            "^VXN": {"price": 20.8, "is_live": False},
        },
        asia_indices=[
            {"change_pct": -1.5, "weight": 1.0, "is_live": True},
            {"change_pct": +1.5, "weight": 1.0, "is_live": False},
        ],
        europe_indices=[],
        nq_sessions={"sweep_status": "INSIDE_ASIA_RANGE"},
        calendar_events=[],
        holdings_ranges=[],
        overnight_news=[],
        today_date=date(2026, 12, 15),
        calendar_source="FOREXFACTORY_LIVE",
    )
    f1 = next(f for f in temp["factors"] if f["key"] == "futures_handoff")
    f2 = next(f for f in temp["factors"] if f["key"] == "global_breadth")
    f3 = next(f for f in temp["factors"] if f["key"] == "volatility_regime")
    # f1 uses only live NQ=F (-2.0% -> 50 + (-2)*25 = 5.0 clamped)
    assert f1["score"] == 5.0
    # f2 uses only live Asia (-1.5%, ignoring dead +1.5%)
    assert f2["score"] < 40.0
    # ^VXN was is_live=False -> fails closed to >=28.0 (vxn_base <= 45)
    assert f3["score"] <= 45.0
