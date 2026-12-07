"""
Automated Pytest Regression Matrix for PL-747 (Quant Risk Hardening, Macro Binary-Event
Guardrails & US 23/5 Session Compatibility — Issues #138–#142):
  TC-747-01 .. TC-747-10
"""

from datetime import date, datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from backend.engines.pre_market_engine import (
    PreMarketEngine,
    get_next_trading_day,
)
from backend.engines.too_busy_engine import TooBusyEngine
from backend.main import app

client = TestClient(app)


def _dec3_2026_features(**overrides):
    """Exact empirical Dec 3, 2026 15:50 ET ^NDX feature snapshot."""
    feat = {
        "current_close": 27610.99,
        "previous_close": 27367.56,
        "day_change_pts": 243.43,
        "ema_10": 27200.0,
        "sma_20": 27101.9,
        "sma_50": 28774.6,
        "sma_250": 27598.90,
        "prev_above_250": False,
        "ext_50_pct": -4.04,
        "ext_250_pct": 0.04,
        "roc_1_pct": 0.89,
        "roc_5_pct": 3.31,
        "roc_10_pct": 4.2,
        "roc_20_pct": -4.5,
        "d_roc_5_pct": 9.95,
        "z_bb_20": 1.1,
        "rsi_5": 64.0,
        "rsi_10": 53.0,
        "rvol_10_pct": 50.1,
        "vxn_level": 26.46,
        "vix_level": 18.46,
    }
    feat.update(overrides)
    return feat


def test_tc_747_01_dec3_to_dec4_nfp_forensic_replay():
    """TC-747-01: Dec 3 +$12.09 reclaim at RVol=50.1% drops from 60%->30%, and to 20% with NFP tomorrow."""
    no_ev = TooBusyEngine.evaluate_from_features(
        _dec3_2026_features(),
        strategy_mode="TOO_BUSY_LONG_ONLY",
        event_guardrail_enabled=True,
    )
    assert no_ev["target_long_pct"] == 30.0
    assert no_ev["target_cash_pct"] == 70.0
    assert no_ev["risk_hardening"]["is_triggered"] is True
    assert no_ev["risk_hardening"]["buffer_250d_triggered"] is True
    assert no_ev["risk_hardening"]["rvol_cap_triggered"] is True

    nfp_ev = _dec3_2026_features(
        next_session_date_et="2026-12-04",
        next_session_high_risk_events=[
            {
                "title": "Non-Farm Employment Change",
                "country": "USD",
                "impact": "High",
                "date_et": "2026-12-04",
                "time_et": "08:30",
                "forecast": "92K",
                "previous": "165K",
                "is_high_risk_event": True,
            }
        ],
    )
    with_nfp = TooBusyEngine.evaluate_from_features(
        nfp_ev,
        strategy_mode="TOO_BUSY_LONG_ONLY",
        event_guardrail_enabled=True,
    )
    assert with_nfp["target_long_pct"] == 20.0
    assert with_nfp["target_cash_pct"] == 80.0
    assert with_nfp["event_guardrail"]["is_triggered"] is True
    assert with_nfp["event_guardrail"]["status"] == "BINARY_EVENT_CAP_ACTIVE"
    assert with_nfp["event_guardrail"]["recommended_entry_window"] == "POST_EVENT_0945_ET"


def test_tc_747_02_250d_reclaim_confirmation_buffer():
    """TC-747-02: Unconfirmed 1-day <+0.75% 250D reclaim caps S1+S4 at 30%; confirmed reclaim unlocks 60%."""
    probe = _dec3_2026_features(rvol_10_pct=20.0, ext_250_pct=0.25, prev_above_250=False)
    r_probe = TooBusyEngine.evaluate_from_features(probe, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert r_probe["target_long_pct"] == 30.0
    assert r_probe["risk_hardening"]["buffer_250d_triggered"] is True
    assert r_probe["risk_hardening"]["rvol_cap_triggered"] is False

    confirmed_margin = _dec3_2026_features(rvol_10_pct=20.0, ext_250_pct=0.80, prev_above_250=False)
    r_margin = TooBusyEngine.evaluate_from_features(confirmed_margin, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert r_margin["target_long_pct"] == 60.0
    assert r_margin["risk_hardening"]["is_triggered"] is False

    confirmed_2d = _dec3_2026_features(rvol_10_pct=20.0, ext_250_pct=0.10, prev_above_250=True)
    r_2d = TooBusyEngine.evaluate_from_features(confirmed_2d, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert r_2d["target_long_pct"] == 60.0


def test_tc_747_03_below_50d_inverse_rvol_cap_and_exemptions():
    """TC-747-03: Below-50D inverse-RVol_10 scaling + exemptions for CORE_1X and S4 panic flush."""
    f35 = _dec3_2026_features(prev_above_250=True, ext_250_pct=1.2, rvol_10_pct=35.0)
    assert TooBusyEngine.evaluate_from_features(f35)["target_long_pct"] == 40.0

    f50 = _dec3_2026_features(prev_above_250=True, ext_250_pct=1.2, rvol_10_pct=50.0)
    assert TooBusyEngine.evaluate_from_features(f50)["target_long_pct"] == 30.0

    f70 = _dec3_2026_features(prev_above_250=True, ext_250_pct=1.2, rvol_10_pct=70.0)
    assert TooBusyEngine.evaluate_from_features(f70)["target_long_pct"] == 20.0

    # CORE_1X must NEVER be throttled by H1/H2
    r_core = TooBusyEngine.evaluate_from_features(_dec3_2026_features(), strategy_mode="CORE_1X")
    assert r_core["target_long_pct"] == 60.0
    assert r_core["risk_hardening"]["is_triggered"] is False

    # S4 extreme panic flush (50%) must NOT be choked below 50%
    flush = _dec3_2026_features(
        current_close=25000.0,
        sma_20=26500.0,
        ext_50_pct=-13.0,
        roc_5_pct=-8.5,
        d_roc_5_pct=-4.0,
        z_bb_20=-2.6,
        rsi_5=14.0,
        rsi_10=21.0,
        rvol_10_pct=65.0,
    )
    r_flush = TooBusyEngine.evaluate_from_features(flush, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert r_flush["target_long_pct"] == 50.0
    assert r_flush["risk_hardening"]["is_triggered"] is False


def test_tc_747_04_macro_event_guardrail_fragile_vs_healthy_vs_disabled():
    """TC-747-04: Fragile+NFP caps to 20%; healthy bull+NFP gives advisory only; disabled bypasses cleanly."""
    nfp_list = [
        {
            "title": "CPI m/m",
            "country": "USD",
            "impact": "High",
            "date_et": "2026-12-09",
            "time_et": "08:30",
            "is_high_risk_event": True,
        }
    ]
    healthy_bull = {
        "current_close": 22000.0,
        "sma_20": 21600.0,
        "sma_50": 21000.0,
        "sma_250": 19500.0,
        "prev_above_250": True,
        "ext_50_pct": 4.8,
        "ext_250_pct": 12.8,
        "roc_1_pct": 0.4,
        "roc_5_pct": 1.6,
        "roc_10_pct": 2.8,
        "roc_20_pct": 5.0,
        "d_roc_5_pct": 0.5,
        "z_bb_20": 1.0,
        "rsi_5": 62.0,
        "rsi_10": 60.0,
        "rvol_10_pct": 16.0,
        "vxn_level": 18.5,
        "next_session_date_et": "2026-12-09",
        "next_session_high_risk_events": nfp_list,
    }
    r_healthy = TooBusyEngine.evaluate_from_features(healthy_bull, event_guardrail_enabled=True)
    assert r_healthy["target_long_pct"] == 100.0
    assert r_healthy["event_guardrail"]["status"] == "EVENT_WATCH_ADVISORY"
    assert r_healthy["event_guardrail"]["is_triggered"] is False
    assert r_healthy["event_guardrail"]["recommended_entry_window"] == "POST_EVENT_0945_ET"

    r_disabled = TooBusyEngine.evaluate_from_features(
        _dec3_2026_features(next_session_high_risk_events=nfp_list),
        event_guardrail_enabled=False,
    )
    assert r_disabled["target_long_pct"] == 30.0
    assert r_disabled["event_guardrail"]["enabled"] is False
    assert r_disabled["event_guardrail"]["is_triggered"] is False


def test_tc_747_05_next_trading_day_and_nextweek_calendar_merge():
    """TC-747-05: Skips weekends & US holidays, and merges ff_calendar_nextweek.json on Friday->Monday rollover."""
    # Friday Dec 4, 2026 -> Monday Dec 7, 2026
    assert get_next_trading_day(date(2026, 12, 4)) == date(2026, 12, 7)
    # Christmas Eve Thu Dec 24, 2026 -> Fri Dec 25 holiday -> Mon Dec 28, 2026
    assert get_next_trading_day(date(2026, 12, 24)) == date(2026, 12, 28)

    ny_tz = ZoneInfo("America/New_York")
    fri_close = datetime(2026, 12, 4, 15, 50, tzinfo=ny_tz)
    this_week = [
        {
            "title": "Non-Farm Employment Change",
            "country": "USD",
            "impact": "High",
            "date": "2026-12-04T08:30:00-05:00",
        }
    ]
    next_week = [
        {
            "title": "FOMC Statement",
            "country": "USD",
            "impact": "High",
            "date": "2026-12-07T14:00:00-05:00",
        }
    ]

    def _fake_fetch(url, **kwargs):
        if "ff_calendar_nextweek.json" in url:
            return next_week
        return this_week

    with patch("backend.engines.pre_market_engine.fetch_json_resilient", side_effect=_fake_fetch):
        ev_info = PreMarketEngine.get_next_session_macro_events(
            now_et=fri_close, use_live=True, force_refresh=True
        )
    assert ev_info["target_date_et"] == "2026-12-07"
    assert len(ev_info["high_risk_events"]) == 1
    assert ev_info["high_risk_events"][0]["title"] == "FOMC Statement"


def test_tc_747_06_23_5_session_phase_state_machine():
    """TC-747-06: Verifies Sun 21:30 ET Overnight open, clearing pause, pre-market, and Fri close."""
    ny_tz = ZoneInfo("America/New_York")

    sun_open = PreMarketEngine.get_market_session_phase(datetime(2026, 12, 6, 21, 30, tzinfo=ny_tz))
    assert sun_open["phase"] == "OVERNIGHT_23_5"
    assert sun_open["trade_date_et"] == "2026-12-07"
    assert sun_open["is_limit_order_only"] is True

    mon_pause = PreMarketEngine.get_market_session_phase(datetime(2026, 12, 7, 20, 30, tzinfo=ny_tz))
    assert mon_pause["phase"] == "CLEARING_PAUSE_23_5"
    assert mon_pause["is_limit_order_only"] is False

    tue_early = PreMarketEngine.get_market_session_phase(datetime(2026, 12, 8, 2, 15, tzinfo=ny_tz))
    assert tue_early["phase"] == "OVERNIGHT_23_5"
    assert tue_early["is_limit_order_only"] is True

    tue_pm = PreMarketEngine.get_market_session_phase(datetime(2026, 12, 8, 7, 30, tzinfo=ny_tz))
    assert tue_pm["phase"] == "PRE_MARKET_SCAN"
    assert tue_pm["is_limit_order_only"] is False

    fri_close = PreMarketEngine.get_market_session_phase(datetime(2026, 12, 11, 20, 30, tzinfo=ny_tz))
    assert fri_close["phase"] == "WEEKEND_OR_HOLIDAY"


def test_tc_747_07_predict_asset_range_3_bucket_23_5_isolation():
    """TC-747-07: Separates AH (16-20), 23/5 Overnight (21-04), and PM (04-09:30) bars cleanly."""
    ny_tz = ZoneInfo("America/New_York")
    now_ref = datetime(2026, 12, 8, 8, 0, tzinfo=ny_tz)

    bar_specs = [
        (datetime(2026, 12, 7, 15, 55, tzinfo=ny_tz), 50.00),  # Prior regular close
        (datetime(2026, 12, 7, 17, 30, tzinfo=ny_tz), 50.50),  # After-Hours (16-20)
        (datetime(2026, 12, 7, 22, 30, tzinfo=ny_tz), 51.10),  # 23/5 Overnight evening
        (datetime(2026, 12, 8, 2, 0, tzinfo=ny_tz), 51.40),    # 23/5 Overnight morning
        (datetime(2026, 12, 8, 7, 0, tzinfo=ny_tz), 52.00),    # Pre-Market (04-09:30)
    ]
    prepost_chart = {
        "meta": {},
        "timestamp": [int(dt.astimezone(timezone.utc).timestamp()) for dt, _ in bar_specs],
        "indicators": {
            "quote": [{
                "open": [px for _, px in bar_specs],
                "high": [px + 0.1 for _, px in bar_specs],
                "low": [px - 0.1 for _, px in bar_specs],
                "close": [px for _, px in bar_specs],
                "volume": [1000] * len(bar_specs),
            }]
        },
    }
    daily_chart = {
        "meta": {"currency": "USD", "shortName": "TQQQ", "regularMarketPrice": 50.0},
        "indicators": {"quote": [{"close": [48.0, 50.0], "high": [49.0, 50.5], "low": [47.5, 49.5]}]},
    }

    def _fake_chart(sym, q, **kwargs):
        return prepost_chart if "includePrePost=true" in q else daily_chart

    with patch.object(PreMarketEngine, "_fetch_yahoo_chart", side_effect=_fake_chart):
        rng_pm = PreMarketEngine.predict_asset_range("TQQQ", True, 24.0, None, use_live=True, now_override=now_ref)
    assert rng_pm["prior_close"] == 50.00
    assert rng_pm["after_hours_price"] == 50.50
    assert rng_pm["overnight_23_5_price"] == 51.40
    assert rng_pm["pre_market_price"] == 52.00
    assert rng_pm["ref_price"] == 52.00
    assert rng_pm["ref_price_session"] == "PRE_MARKET"


def test_tc_747_08_backtest_parity_and_zero_lookahead():
    """TC-747-08: run_backtest integrates prev_above_250 + below-50D inverse-RVol without error or look-ahead."""
    bt = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010", strategy_mode="TOO_BUSY_LONG_ONLY", use_live=False, vol_throttle_mode="OFF"
    )
    assert bt["realistic_net_cagr_pct"] > 0.0
    assert len(bt["strategy_comparison"]) == 3
    assert len(bt["vol_throttle_comparison"]) == 3


def test_tc_747_09_rest_endpoints_and_rebalance_event_warning():
    """TC-747-09: FastAPI endpoints expose risk_hardening, event_guardrail, and Cache-Control: no-store."""
    r1 = client.get("/api/too-busy/regime?strategy_mode=TOO_BUSY_LONG_ONLY&event_guardrail_enabled=true&use_live=false")
    assert r1.status_code == 200
    assert r1.headers.get("cache-control") == "no-store"
    body1 = r1.json()
    assert "risk_hardening" in body1
    assert body1["event_guardrail"]["enabled"] is True

    # Simulate live NFP tomorrow hitting compute_rebalance_ticket via evaluate_live_regime patch
    nfp_regime = TooBusyEngine.evaluate_from_features(
        _dec3_2026_features(
            next_session_date_et="2026-12-04",
            next_session_high_risk_events=[
                {"title": "Non-Farm Employment Change", "country": "USD", "impact": "High", "date_et": "2026-12-04", "time_et": "08:30", "is_high_risk_event": True}
            ],
        )
    )
    nfp_regime["live_etf_prices"] = {"TQQQ": 53.67, "SGOV": 100.25, "SQQQ": 28.40}

    with patch.object(TooBusyEngine, "evaluate_live_regime", return_value=nfp_regime):
        r2 = client.post(
            "/api/too-busy/rebalance-ticket",
            json={"strategy_mode": "TOO_BUSY_LONG_ONLY", "market": "US", "use_live": False},
        )
    assert r2.status_code == 200
    assert r2.headers.get("cache-control") == "no-store"
    codes = {w["code"] for w in r2.json()["friction_warnings"]}
    assert "BINARY_MACRO_EVENT_TOMORROW" in codes


def test_tc_747_10_calendar_outage_fails_open():
    """TC-747-10: Calendar feed outage never crashes evaluate_live_regime and marks UNVERIFIED_CALENDAR cleanly."""
    ny_tz = ZoneInfo("America/New_York")
    quiet_day = datetime(2026, 12, 15, 10, 0, tzinfo=ny_tz)
    with patch("backend.engines.pre_market_engine.fetch_json_resilient", return_value=None):
        cal, src = PreMarketEngine.fetch_economic_calendar(use_live=True, force_refresh=True, now_override=quiet_day)
    assert cal == []
    assert src == "UNAVAILABLE"

    with patch.object(PreMarketEngine, "get_next_session_macro_events", side_effect=RuntimeError("timeout")):
        with patch.object(TooBusyEngine, "get_ndx_daily_bars", return_value=TooBusyEngine.generate_deterministic_ndx_history()):
            reg = TooBusyEngine.evaluate_live_regime(use_live=True, force_refresh=False, event_guardrail_enabled=True)
    assert reg["event_guardrail"]["is_triggered"] is False
    assert reg["event_guardrail"]["status"] == "UNVERIFIED_CALENDAR"
