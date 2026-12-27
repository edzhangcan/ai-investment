"""PL-765 (Epic 49, Issues #209-#213): EOD Kanban Waterfall, Option B, Backtest & UI Parity Tests."""

from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.too_busy.backtest import _simulate_multi_asset_backtest_series
from backend.engines.too_busy_engine import TooBusyEngine
from backend.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _make_features(**overrides):
    base = {
        "current_close": 20500.0,
        "previous_close": 20400.0,
        "day_change_pts": 100.0,
        "ema_10": 20300.0,
        "sma_20": 20200.0,
        "sma_50": 19900.0,
        "sma_50_slope_5d_pct": 0.4,
        "sma_250": 18500.0,
        "prev_above_250": True,
        "prev_above_50": True,
        "ext_50_pct": 3.0,
        "ext_250_pct": 10.8,
        "roc_1_pct": 0.49,
        "roc_5_pct": 1.6,
        "roc_10_pct": 2.4,
        "roc_20_pct": 4.2,
        "d_roc_5_pct": 0.6,
        "z_bb_20": 0.9,
        "rsi_5": 61.0,
        "rsi_10": 59.0,
        "rvol_10_pct": 16.0,
        "vxn_level": 19.0,
        "vix_level": 15.0,
    }
    base.update(overrides)
    return base


def test_tc_765_01_vol_scale_and_waterfall_on_dec24_snapshot():
    """TC-765-01: S1=70% + RVol_10=26.45% scales via Vol20 (x0.76) -> 50% QLD + 50% SGOV with continuous waterfall."""
    features = _make_features(
        current_close=21200.0,
        previous_close=21150.0,
        ema_10=21100.0,
        sma_20=21000.0,
        sma_50=20600.0,
        sma_50_slope_5d_pct=0.25,
        sma_250=19000.0,
        ext_50_pct=2.91,
        ext_250_pct=11.58,
        z_bb_20=0.4,
        roc_10_pct=0.8,
        d_roc_5_pct=-0.3,
        rsi_5=58.0,
        rsi_10=56.0,
        rvol_10_pct=26.45,
        vxn_level=21.0,
        vix_level=17.0,
    )
    res = TooBusyEngine.evaluate_from_features(
        features,
        strategy_profile="PRISM_SHIELD_2X",
        vol_throttle_mode="OFF",
        profit_lock_mode="OFF",
        event_guardrail_enabled=False,
        gold_trend_state={"trend_on": False, "symbol": "GLD", "reference_symbol": "GLD"},
    )
    vs = res["vol_scale"]
    assert vs["is_triggered"] is True
    assert vs["target_vol_pct"] == 20.0
    assert pytest.approx(vs["effective_vol_pct"], abs=0.05) == 26.45
    assert vs["pre_scale_long_pct"] == 70.0
    assert vs["post_scale_long_pct"] == 50.0
    assert vs["scale_factor"] == pytest.approx(20.0 / 26.45, abs=0.01)

    assert res["target_long_pct"] == 50.0
    assert res["target_gold_pct"] == 0.0
    assert res["target_cash_pct"] == 50.0
    assert pytest.approx(res["target_long_pct"] + res["target_gold_pct"] + res["target_cash_pct"], abs=1e-6) == 100.0

    wf = res["decision_waterfall"]
    assert len(wf) == 5
    assert wf[0]["before_pct"] == 0.0
    assert wf[0]["after_pct"] == 70.0
    for idx in range(1, len(wf)):
        assert wf[idx]["before_pct"] == wf[idx - 1]["after_pct"]
    assert wf[-1]["after_pct"] == res["target_long_pct"]


def test_tc_765_02_waterfall_chains_hardening_vol_scale_and_event_guardrail():
    """TC-765-02: E1 50D Reclaim Hardening + Vol20 + Event Guardrail chain continuously step-by-step."""
    features = _make_features(
        current_close=20060.0,
        previous_close=19900.0,
        ema_10=20020.0,
        sma_20=19980.0,
        sma_50=20000.0,
        sma_50_slope_5d_pct=0.2,
        sma_250=18500.0,
        prev_above_50=False,
        ext_50_pct=0.30,
        ext_250_pct=8.4,
        roc_1_pct=0.8,
        roc_5_pct=1.8,
        roc_10_pct=2.5,
        roc_20_pct=3.5,
        z_bb_20=1.35,  # triggers S2 (+30%) on top of S1 (+70%) => 100% raw
        rsi_5=59.0,
        rvol_10_pct=28.0,  # Vol20 scales 60% -> 40%
        vxn_level=22.0,
        vix_level=17.0,
        next_session_date_et="2026-12-18",
        next_session_high_risk_events=[
            {
                "title": "BOJ Policy Rate",
                "event_code": "CENTRAL_BANK_BOJ",
                "category": "CENTRAL_BANK_G7",
                "country": "JPY",
                "impact": "High",
                "date_et": "2026-12-18",
                "time_et": "01:00",
                "is_high_risk_event": True,
                "escalates_cap": True,
            }
        ],
        calendar_source="FOREXFACTORY_LIVE",
        calendar_verified=True,
    )
    res = TooBusyEngine.evaluate_from_features(
        features,
        strategy_profile="PRISM_SHIELD_2X",
        vol_throttle_mode="OFF",
        profit_lock_mode="OFF",
        event_guardrail_enabled=True,
        gold_trend_state={"trend_on": True, "symbol": "GLD", "reference_symbol": "GLD"},
    )
    wf = res["decision_waterfall"]
    assert len(wf) == 5
    # S1+S2 = 100% -> E1 50D Reclaim Buffer caps to 60% -> Vol20 scales 60% -> 40% -> Event Guardrail (fragile high-vol) caps 40% -> 20%
    assert wf[0]["after_pct"] == 100.0
    assert wf[1]["before_pct"] == 100.0
    assert wf[1]["after_pct"] == 60.0
    assert wf[2]["before_pct"] == 60.0
    assert wf[2]["after_pct"] == 40.0
    assert wf[3]["before_pct"] == 40.0
    assert wf[3]["after_pct"] == 20.0
    assert wf[4]["before_pct"] == 20.0
    assert wf[4]["after_pct"] == 20.0
    assert res["target_long_pct"] == 20.0
    assert res["target_gold_pct"] == 40.0
    assert res["target_cash_pct"] == 40.0


def test_tc_765_03_multi_asset_waterfall_conservation():
    """TC-765-03: MULTI_ASSET_1X_CONSERVATIVE produces 3-stage waterfall summing to 100%."""
    features = _make_features()
    ma_info = {
        "market": "US",
        "cash_symbol": "SGOV",
        "rf_ann_pct": 4.2,
        "vix_term_ratio": 0.90,
        "eq_backwardation_brake": False,
        "allocations": [
            {"symbol": "QQQ", "native_symbol": "QQQ", "role": "EQUITY", "weight_pct": 45.0, "score_pct": 12.0, "rvol_20_pct": 16.0, "trend_ok": True, "eligible": True},
            {"symbol": "SPY", "native_symbol": "SPY", "role": "EQUITY", "weight_pct": 55.0, "score_pct": 10.0, "rvol_20_pct": 13.0, "trend_ok": True, "eligible": True},
            {"symbol": "GLD", "native_symbol": "GLD", "role": "GOLD", "weight_pct": 0.0, "score_pct": 2.0, "rvol_20_pct": 14.0, "trend_ok": True, "eligible": True},
            {"symbol": "TLT", "native_symbol": "TLT", "role": "BOND", "weight_pct": 0.0, "score_pct": -1.0, "rvol_20_pct": 12.0, "trend_ok": False, "eligible": False},
        ],
        "target_equity_pct": 100.0,
        "target_gold_pct": 0.0,
        "target_bond_pct": 0.0,
        "target_cash_pct": 0.0,
    }
    res = TooBusyEngine.evaluate_from_features(
        features,
        strategy_profile="MULTI_ASSET_1X_CONSERVATIVE",
        multi_asset_state=ma_info,
    )
    wf = res["decision_waterfall"]
    assert [s["id"] for s in wf] == ["multi_asset_momentum", "multi_asset_vol_brake", "reserve_waterfall"]
    total = res["target_long_pct"] + res["target_gold_pct"] + res["target_bond_pct"] + res["target_cash_pct"]
    assert pytest.approx(total, abs=1e-6) == 100.0


def test_tc_765_04_option_b_defaults_and_api_hysteresis_50_unclamped(client):
    """TC-765-04: PRISM_SHIELD_2X defaults to 40% hysteresis + 0d min_hold; API accepts hysteresis up to 50%."""
    p2 = TooBusyEngine.STRATEGY_PROFILES["PRISM_SHIELD_2X"]
    assert p2["label_en"] == "Prism Shield 2x v2.0 (TFSA)"
    assert p2["default_hysteresis_pct"] == 40.0
    assert p2["min_hold_days"] == 0

    for hyst_val in (40.0, 50.0):
        resp = client.post(
            "/api/too-busy/rebalance-ticket",
            json={
                "market": "US",
                "account_type": "TFSA",
                "strategy_profile": "PRISM_SHIELD_2X",
                "cash_balance": 10000.0,
                "current_long_shares": 0.0,
                "current_short_shares": 0.0,
                "current_gold_shares": 0.0,
                "current_cash_etf_shares": 0.0,
                "hysteresis_pct": hyst_val,
                "use_live": False,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["hysteresis_pct"] == hyst_val
        assert data["entry_hold_blocked"] is False


def test_tc_765_05_backtest_min_hold_is_add_only():
    """TC-765-05: Backtest min_hold_days never blocks 0%->70% fresh entry, only throttles while invested."""
    # Bullish S1+S2 features vs pure S1 features
    s1_feat = _make_features(
        current_close=20500.0, previous_close=20400.0, sma_50=19900.0, sma_250=18500.0,
        z_bb_20=0.4, roc_10_pct=0.8, d_roc_5_pct=-0.3, rsi_5=58.0, rsi_10=56.0, rvol_10_pct=16.0, date_str="2024-06-03",
    )
    s1_s2_feat = _make_features(
        current_close=20600.0, previous_close=20500.0, sma_50=19900.0, sma_250=18500.0,
        z_bb_20=1.35, roc_10_pct=3.5, rsi_5=64.0, rsi_10=61.0, rvol_10_pct=16.0, date_str="2024-06-04",
    )
    # Part A: Start in 0% cash on day 0 (breakout above? use bear day0 then bull day1) -> fresh entry executes IMMEDIATELY
    bear_feat = _make_features(
        current_close=18000.0, previous_close=18100.0, ema_10=18200.0, sma_20=18300.0, sma_50=19000.0, sma_250=19500.0,
        prev_above_250=False, ext_50_pct=-5.2, ext_250_pct=-7.7, roc_1_pct=-0.5, roc_5_pct=-2.0, roc_10_pct=-4.0,
        rsi_5=32.0, rsi_10=35.0, z_bb_20=-0.5, rvol_10_pct=18.0, date_str="2024-06-02",
    )
    day_records_fresh = [
        (2024, 0.0, 0.04, 0.04 / 252.0, bear_feat),
        (2024, 0.01, 0.04, 0.04 / 252.0, s1_feat),
    ]
    sim_fresh = TooBusyEngine._simulate_backtest_series(
        day_records_fresh,
        mode="TOO_BUSY_LONG_ONLY",
        hyst=0.10,
        initial_capital=10000.0,
        include_curve=False,
        leverage_override=2.0,
        min_hold_days=10,
    )
    # Fresh 0% -> 70% entry executed on day 1 despite min_hold_days=10
    assert sim_fresh["avg_equity_pct"] > 0.0

    # Part B: Start invested at 70% on day 0, next day S1+S2 targets 100% (30% add >= 10% hyst) -> blocked by min_hold_days=10
    day_records_add = [
        (2024, 0.01, 0.04, 0.04 / 252.0, s1_feat),
        (2024, 0.01, 0.04, 0.04 / 252.0, s1_s2_feat),
    ]
    sim_add_blocked = TooBusyEngine._simulate_backtest_series(
        day_records_add,
        mode="TOO_BUSY_LONG_ONLY",
        hyst=0.10,
        initial_capital=10000.0,
        include_curve=False,
        leverage_override=2.0,
        min_hold_days=10,
    )
    sim_add_free = TooBusyEngine._simulate_backtest_series(
        day_records_add,
        mode="TOO_BUSY_LONG_ONLY",
        hyst=0.10,
        initial_capital=10000.0,
        include_curve=False,
        leverage_override=2.0,
        min_hold_days=0,
    )
    assert sim_add_blocked["avg_equity_pct"] == 70.0
    assert sim_add_free["avg_equity_pct"] == 85.0


def test_tc_765_06_rebalance_ticket_min_hold_is_add_only():
    """TC-765-06: rebalance.py entry_hold_blocked allows fresh 0-share entry and only blocks invested adds."""
    fresh = TooBusyEngine.compute_rebalance_ticket(
        market="US",
        account_type="TFSA",
        strategy_profile="CORE_1X_DEFENSIVE",
        cash_balance=10000.0,
        current_long_shares=0.0,
        current_short_shares=0.0,
        current_cash_etf_shares=0.0,
        hysteresis_pct=15.0,
        override_target_long_pct=100.0,
        min_hold_days=5,
        days_since_last_entry=1,
        use_live=False,
    )
    assert fresh["entry_hold_blocked"] is False

    invested_add = TooBusyEngine.compute_rebalance_ticket(
        market="US",
        account_type="TFSA",
        strategy_profile="CORE_1X_DEFENSIVE",
        cash_balance=8000.0,
        current_long_shares=10.0,
        current_short_shares=0.0,
        current_cash_etf_shares=0.0,
        hysteresis_pct=15.0,
        override_target_long_pct=100.0,
        min_hold_days=5,
        days_since_last_entry=1,
        use_live=False,
    )
    assert invested_add["target_allocation"]["target_long_pct"] == 100.0
    assert invested_add["current_allocation"]["long_pct"] < 85.0
    assert invested_add["entry_hold_blocked"] is True


def test_tc_765_07_get_vol_daily_map_adjclose_and_cache_isolation():
    """TC-765-07: use_adjclose=True prefers adjclose, falls back to quote.close, and isolates cache key."""
    chart_with_adj = {
        "timestamp": [1704067200, 1704153600],  # 2024-01-01, 2024-01-02 UTC
        "indicators": {
            "quote": [{"close": [100.0, 102.0]}],
            "adjclose": [{"adjclose": [95.1234, 97.5678]}],
        },
    }
    chart_without_adj = {
        "timestamp": [1704067200, 1704153600],
        "indicators": {
            "quote": [{"close": [88.5, 89.25]}],
        },
    }
    import backend.engines.too_busy_engine as tb_mod

    with patch.object(TooBusyEngine, "_fetch_yahoo_chart_json", return_value=chart_with_adj):
        raw_map = TooBusyEngine.get_vol_daily_map("_TEST_PL765_SPY", use_live=True, force_refresh=True, use_adjclose=False)
        adj_map = TooBusyEngine.get_vol_daily_map("_TEST_PL765_SPY", use_live=True, force_refresh=True, use_adjclose=True)

    assert raw_map["2024-01-01"] == 100.0
    assert adj_map["2024-01-01"] == 95.1234
    assert tb_mod._VOL_HISTORY_CACHE.get("_TEST_PL765_SPY") is not None
    assert tb_mod._VOL_HISTORY_CACHE.get("_TEST_PL765_SPY|ADJ") is not None

    with patch.object(TooBusyEngine, "_fetch_yahoo_chart_json", return_value=chart_without_adj):
        fallback_map = TooBusyEngine.get_vol_daily_map("_TEST_PL765_NOADJ", use_live=True, force_refresh=True, use_adjclose=True)
    assert fallback_map["2024-01-01"] == 88.5


def test_tc_765_08_multi_asset_portfolio_vol16_and_crash_reentry():
    """TC-765-08: Portfolio Vol16 allocates 100% (no double-shrink) & post-crash Friday re-entry ignores stale min_hold."""
    # Gentle smooth uptrend with ~13-15% annualized daily swing
    n = 300
    qqq_s = [100.0 * ((1.0012 if k % 2 == 0 else 0.9998) ** 1) for k in range(n)]
    val_q, val_s = 100.0, 100.0
    qqq_arr, spy_arr = [], []
    for k in range(n):
        val_q *= 1.0085 if k % 2 == 0 else 0.9935
        val_s *= 1.0072 if k % 2 == 0 else 0.9942
        qqq_arr.append(val_q)
        spy_arr.append(val_s)
    flat_low = [100.0 - 0.05 * k for k in range(n)]  # falling below SMA100 => ineligible

    with patch.object(
        TooBusyEngine,
        "fetch_live_price_with_provenance",
        side_effect=lambda sym, **kw: (15.0 if sym == "^VIX" else 17.0, "YAHOO_LIVE"),
    ):
        # Directly feed via offline patch on _fetch_yahoo_chart_json or patch get_offline: test offline computation via chart mock
        def _fake_chart(sym, *args, **kwargs):
            arr = {"QQQ": qqq_arr, "SPY": spy_arr, "GLD": flat_low, "TLT": flat_low}.get(sym, flat_low)
            return {"indicators": {"quote": [{"close": arr}]}}

        with patch.object(TooBusyEngine, "_fetch_yahoo_chart_json", side_effect=_fake_chart):
            ma = TooBusyEngine.compute_multi_asset_allocation(
                market="US", target_vol_pct=16.0, rf_ann=0.04, vix_term_ratio=0.90, use_live=True, force_refresh=True
            )
    # RVol_20 ~ 11-12% <= 16% -> portfolio scale = 1.0 -> full 100% allocated across QQQ + SPY!
    assert ma["target_equity_pct"] == 100.0
    assert ma["target_cash_pct"] == 0.0

    # Crash on Thursday followed by immediate Friday recovery with min_hold_days=5
    dates = []
    from datetime import date, timedelta
    d0 = date(2023, 1, 2)
    while len(dates) < n:
        if d0.weekday() < 5:
            dates.append(d0.isoformat())
        d0 += timedelta(days=1)

    vix_s = [15.0] * n
    vix3m_s = [17.0] * n
    # Find a Thursday index >= 260 where prev weekday is Friday recovery
    thu_idx = next(k for k in range(260, n - 5) if date.fromisoformat(dates[k]).weekday() == 3)
    vix_s[thu_idx] = 30.0  # backwardation triggers crash_override=True on Thu
    vix3m_s[thu_idx] = 24.0
    sim = _simulate_multi_asset_backtest_series(
        TooBusyEngine,
        dates=dates,
        closes_ndx=qqq_arr,
        spy_closes=spy_arr,
        gold_closes=flat_low,
        tlt_closes=flat_low,
        cad_closes=[1.35] * n,
        vix_series=vix_s,
        vix3m_series=vix3m_s,
        start_year=2024,
        initial_capital=10000.0,
        hyst=0.10,
        min_hold_days=5,
        cad_unhedged=False,
        target_vol_pct=16.0,
        include_curve=False,
    )
    # Confirm equity participated across virtually all days (re-entered on Friday without 5d post-crash lockout)
    assert sim["avg_equity_pct"] >= 85.0


def test_tc_765_09_vol_throttle_comparison_matches_active_profile():
    """TC-765-09: vol_throttle_comparison[0] (OFF) matches PRISM_SHIELD_2X & MULTI_ASSET active stats bit-for-bit."""
    bt_p2 = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010",
        strategy_profile="PRISM_SHIELD_2X",
        vol_throttle_mode="OFF",
        use_live=False,
    )
    vt_off = bt_p2["vol_throttle_comparison"][0]
    assert vt_off["vol_throttle_mode"] == "OFF"
    assert vt_off["realistic_net_cagr_pct"] == bt_p2["realistic_net_cagr_pct"]
    assert vt_off["max_drawdown_pct"] == bt_p2["max_drawdown_pct"]
    assert vt_off["calmar_ratio"] == bt_p2["calmar_ratio"]

    bt_ma = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010",
        strategy_profile="MULTI_ASSET_1X_CONSERVATIVE",
        vol_throttle_mode="OFF",
        use_live=False,
    )
    ma_vt_off = bt_ma["vol_throttle_comparison"][0]
    assert ma_vt_off["realistic_net_cagr_pct"] == bt_ma["realistic_net_cagr_pct"]
    assert ma_vt_off["max_drawdown_pct"] == bt_ma["max_drawdown_pct"]
    assert ma_vt_off["days_throttled_pct"] == 0.0


def test_tc_765_10_pl762_calendar_wall_clock_determinism():
    """TC-765-10: PreMarketEngine Dec 17 2026 bellwether window works regardless of host system date."""
    from backend.tests.test_pl762_enhanced_catalyst_guardrail import (
        test_tc_762_01_dec17_to_dec18_forensic_replay_defers_below_250d_bridge,
    )
    test_tc_762_01_dec17_to_dec18_forensic_replay_defers_below_250d_bridge()
