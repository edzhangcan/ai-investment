"""
Automated Pytest Suite for PL-733: Standalone "Too Busy" 10-Minute EOD Systematic Index Tool (Tab 5).
Verifies the Adjusted Long-Only Core Strategy (TQQQ + SGOV / HQU.TO + CASH.TO),
App-Launch Daily Advice & Action Signals, <$10K Share-Delta & 10% Hysteresis Solver,
PDT/Tax/FX Guardrails, Honest Multi-Decade Leveraged Backtester, and FastAPI REST Endpoints.
"""

import datetime
from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.too_busy_engine import TooBusyEngine, _get_ny_tz

client = TestClient(app)


def test_too_busy_long_only_primary_bull_100_pct():
    """S1 (+70%) + S2 (+30%) = 100% TQQQ when ^NDX > 250D & 50D SMA with healthy acceleration."""
    features = {
        "current_close": 21000.0,
        "sma_20": 20500.0,
        "sma_50": 20000.0,
        "sma_250": 18500.0,
        "ext_50_pct": 5.0,
        "ext_250_pct": 13.5,
        "roc_1_pct": 0.4,
        "roc_5_pct": 1.8,
        "roc_10_pct": 2.6,
        "roc_20_pct": 4.2,
        "d_roc_5_pct": 0.6,
        "z_bb_20": 1.1,
        "rsi_5": 62.0,
        "rsi_10": 60.0,
        "is_above_250d": True,
        "is_above_50d": True,
        "is_above_20d": True,
    }
    res = TooBusyEngine.evaluate_from_features(features, strategy_mode="TOO_BUSY_LONG_ONLY", market="US")
    assert res["target_long_pct"] == 100.0
    assert res["target_cash_pct"] == 0.0
    assert res["target_short_pct"] == 0.0
    assert res["vehicles"]["long_etf"] == "TQQQ"
    assert res["vehicles"]["cash_etf"] == "SGOV"


def test_s5_velocity_deceleration_trim_to_30_pct():
    """Velocity deceleration rule (S5): when Ext_50 > +10% and dROC_5 < 0 with ROC_5 < 0, trims TQQQ to 30%."""
    features = {
        "current_close": 22300.0,
        "sma_20": 21800.0,
        "sma_50": 20000.0,
        "sma_250": 18000.0,
        "ext_50_pct": 11.5,
        "ext_250_pct": 23.8,
        "roc_1_pct": -0.3,
        "roc_5_pct": -0.6,
        "roc_10_pct": 2.2,
        "roc_20_pct": 7.5,
        "d_roc_5_pct": -3.4,
        "z_bb_20": 1.4,
        "rsi_5": 48.0,
        "rsi_10": 64.0,
        "is_above_250d": True,
        "is_above_50d": True,
        "is_above_20d": True,
    }
    res = TooBusyEngine.evaluate_from_features(features, strategy_mode="TOO_BUSY_LONG_ONLY", market="US")
    assert res["target_long_pct"] == 30.0
    assert res["target_cash_pct"] == 70.0
    assert res["target_short_pct"] == 0.0
    assert res["regime_code"] == "BULL_OVEREXTENDED_TRIM"


def test_bear_regime_rotates_100_pct_to_tbill_cash_shield():
    """In TOO_BUSY_LONG_ONLY, breaking below 250D & 50D SMA rotates 100% into T-Bill Cash (0% SQQQ)."""
    features = {
        "current_close": 16500.0,
        "sma_20": 17200.0,
        "sma_50": 17800.0,
        "sma_250": 18500.0,
        "ext_50_pct": -7.3,
        "ext_250_pct": -10.8,
        "roc_1_pct": -0.5,
        "roc_5_pct": -2.1,
        "roc_10_pct": -4.5,
        "roc_20_pct": -8.0,
        "d_roc_5_pct": -1.2,
        "z_bb_20": -1.5,
        "rsi_5": 35.0,
        "rsi_10": 36.0,
        "is_above_250d": False,
        "is_above_50d": False,
        "is_above_20d": False,
    }
    res_long_only = TooBusyEngine.evaluate_from_features(features, strategy_mode="TOO_BUSY_LONG_ONLY", market="CA")
    assert res_long_only["target_long_pct"] == 0.0
    assert res_long_only["target_short_pct"] == 0.0
    assert res_long_only["target_cash_pct"] == 100.0
    assert res_long_only["vehicles"]["cash_etf"] == "CASH.TO"

    res_dual = TooBusyEngine.evaluate_from_features(features, strategy_mode="TOO_BUSY_DUAL", market="US")
    assert res_dual["target_short_pct"] == 50.0
    assert res_dual["target_long_pct"] == 0.0

    # When overstretched < -9% below 50D SMA or dROC_5 >= 0 (rebounding double-bottom), S7 anti-squeeze blocks SQQQ
    squeezed_features = dict(features, ext_50_pct=-10.38, d_roc_5_pct=0.49)
    res_squeezed = TooBusyEngine.evaluate_from_features(squeezed_features, strategy_mode="TOO_BUSY_DUAL", market="US")
    assert res_squeezed["target_short_pct"] == 0.0
    assert res_squeezed["target_cash_pct"] == 100.0

    # On extreme panic capitulation day (RSI_5 < 18 even on a -5.6% crash day), S4 buys +50% TQQQ
    cap_features = dict(features, sma_50=29224.0, sma_250=27548.0, roc_1_pct=-5.61, rsi_5=13.1, rsi_10=22.9, z_bb_20=-2.49)
    res_cap = TooBusyEngine.evaluate_from_features(cap_features, strategy_mode="TOO_BUSY_LONG_ONLY", market="US")
    assert res_cap["target_long_pct"] == 50.0
    assert res_cap["regime_code"] == "CAPITULATION_FLUSH_BOUNCE"

    # On Golden-Cross 250D shakeout rebound (50D > 250D, c <= 250D, RSI_10 < 45, dROC_5 > 0), S3 buys +40% TQQQ and blocks SQQQ
    gc_rebound = dict(features, current_close=26046.9, sma_50=29064.2, sma_250=27563.8, rsi_10=38.4, rsi_5=39.5, d_roc_5_pct=0.49)
    res_gc = TooBusyEngine.evaluate_from_features(gc_rebound, strategy_mode="TOO_BUSY_DUAL", market="US")
    assert res_gc["target_long_pct"] == 40.0
    assert res_gc["target_short_pct"] == 0.0
    assert res_gc["regime_code"] == "GOLDEN_CROSS_SHAKEOUT_REBOUND"


def test_small_account_rebalance_ticket_hysteresis_and_sell_first():
    """<$10K Share-Delta Solver orders SELL before BUY and respects the 10% hysteresis filter."""
    tkt = TooBusyEngine.compute_rebalance_ticket(
        strategy_mode="TOO_BUSY_LONG_ONLY",
        market="US",
        account_type="TAXABLE",
        cash_balance=0.0,
        current_long_shares=100,
        current_short_shares=0,
        current_cash_etf_shares=0,
        hysteresis_pct=10.0,
        custom_long_price=65.0,
        custom_cash_etf_price=100.0,
        override_target_long_pct=30.0,
        use_live=False,
    )
    assert tkt["total_equity"] == 6500.0
    assert tkt["is_small_account_under_10k"] is True
    assert tkt["rebalance_required"] is True
    assert tkt["pdt_status"] == "PDT_SAFE_OVERNIGHT_HOLD"
    assert len(tkt["order_steps"]) == 2
    assert tkt["order_steps"][0]["action"] == "SELL"
    assert tkt["order_steps"][0]["symbol"] == "TQQQ"
    assert tkt["order_steps"][0]["shares"] == 70
    assert tkt["order_steps"][1]["action"] == "BUY"
    assert tkt["order_steps"][1]["symbol"] == "SGOV"
    assert tkt["order_steps"][1]["shares"] == 45
    assert any(w["code"] == "TAXABLE_WASH_SALE_DRAG" for w in tkt["friction_warnings"])

    tkt_hold = TooBusyEngine.compute_rebalance_ticket(
        strategy_mode="TOO_BUSY_LONG_ONLY",
        market="US",
        cash_balance=4550.0,
        current_long_shares=30,
        current_cash_etf_shares=0,
        hysteresis_pct=10.0,
        custom_long_price=65.0,
        custom_cash_etf_price=100.0,
        override_target_long_pct=35.0,
        use_live=False,
    )
    assert tkt_hold["rebalance_required"] is False
    assert len(tkt_hold["order_steps"]) == 0


def test_daily_launch_advice_and_execution_clock():
    """App-Launch Daily Advice classifies action signals and 15:50 EST clock states accurately."""
    live_window_dt = datetime.datetime(2026, 11, 24, 15, 53, tzinfo=_get_ny_tz())
    advice = TooBusyEngine.get_daily_launch_advice(
        strategy_mode="TOO_BUSY_LONG_ONLY",
        market="US",
        cash_balance=5000.0,
        current_long_shares=0,
        current_cash_etf_shares=0,
        override_target_long_pct=100.0,
        use_live=False,
        now_est=live_window_dt,
    )
    assert advice["action_signal"] == "STRONG_BUY_RISK_ON"
    assert advice["execution_clock"]["window_state"] == "ACTION_WINDOW_OPEN"
    assert advice["execution_clock"]["is_action_window_live"] is True
    assert advice["rebalance_required"] is True

    cash_shield_advice = TooBusyEngine.get_daily_launch_advice(
        strategy_mode="TOO_BUSY_LONG_ONLY",
        market="US",
        cash_balance=0.0,
        current_long_shares=80,
        current_cash_etf_shares=0,
        override_target_long_pct=0.0,
        use_live=False,
    )
    assert cash_shield_advice["action_signal"] == "ROTATE_TO_CASH_SHIELD"


def test_honest_backtest_deducts_2x_fed_funds_financing_drag():
    """Realistic multi-decade leveraged backtest deducts 2x Fed Funds swap drag + 0.95% ER."""
    bt = TooBusyEngine.run_backtest(
        horizon="40Y_FULL_1986",
        strategy_mode="TOO_BUSY_LONG_ONLY",
        use_live=False,
    )
    assert bt["realistic_net_cagr_pct"] < bt["naive_no_drag_cagr_pct"]
    assert bt["annual_financing_drag_pct"] > 1.0
    assert bt["max_drawdown_pct"] < bt["tqqq_bh_max_drawdown_pct"]
    assert len(bt["equity_curve"]) >= 35


def test_too_busy_fastapi_endpoints():
    """Verifies /api/too-busy/* endpoints, PL-734 beginner guides, and live cache isolation."""
    from backend.engines import too_busy_engine as tbe

    # Populate synthetic sentinel in _NDX_LIVE_CACHE and confirm use_live=False does not wipe it
    sentinel_bars = [("2026-11-23", 25999.0), ("2026-11-24", 26083.0)]
    tbe._NDX_LIVE_CACHE["bars"] = list(sentinel_bars)
    tbe._NDX_LIVE_CACHE["is_live_source"] = True
    tbe._NDX_LIVE_CACHE["timestamp"] = 9999999999.0

    r1 = client.get("/api/too-busy/regime?strategy_mode=TOO_BUSY_LONG_ONLY&market=US&use_live=false")
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["strategy_mode"] == "TOO_BUSY_LONG_ONLY"
    assert len(d1["sub_strategies"]) == 7
    s6 = next(s for s in d1["sub_strategies"] if s["id"] == "S6")
    assert s6["status"] == "DISABLED_IN_LONG_ONLY"
    assert tbe._NDX_LIVE_CACHE["bars"] == sentinel_bars
    assert tbe._NDX_LIVE_CACHE["is_live_source"] is True

    # Reset live cache sentinel so offline checks stay deterministic afterwards
    tbe._NDX_LIVE_CACHE["bars"] = []
    tbe._NDX_LIVE_CACHE["is_live_source"] = False
    tbe._NDX_LIVE_CACHE["timestamp"] = 0.0

    # Verify PL-734 & PL-735 contracts
    assert "data_freshness" in d1
    assert "market_news" in d1
    guide = d1["beginner_decision_guide"]
    assert "aggressive_dual_track" in guide["recommended_strategy"]
    assert "balanced_long_only_track" in guide["recommended_strategy"]
    assert len(guide["execution_timeline_explainer"]["steps"]) == 4
    assert len(guide["execution_timeline_explainer"]["why_today_predicts_tomorrow"]) == 3
    assert len(guide["key_signals_checklist"]) == 4
    assert "headline_en" in guide["action_verdict"]
    assert "proposal_rationale" in guide
    assert len(guide["proposal_rationale"]["metric_drivers"]) == 4
    assert len(guide["proposal_rationale"]["news_items"]) >= 1
    assert "weekend_settlement_explainer_en" in guide["proposal_rationale"]

    etf_matrix = d1["equivalent_etf_matrix"]
    assert len(etf_matrix["families"]) == 5
    assert len(etf_matrix["us_vs_canada_differences"]) >= 4

    duet = d1["cross_border_duet"]
    assert duet["usd_pod"]["strategy_mode"] == "TOO_BUSY_DUAL"
    assert duet["cad_pod"]["strategy_mode"] == "TOO_BUSY_LONG_ONLY"

    r_duet = client.get("/api/too-busy/cross-border-duet?usd_capital=6000&cad_capital=4000&use_live=false")
    assert r_duet.status_code == 200
    duet_json = r_duet.json()
    assert duet_json["usd_account_equity"] == 6000.0
    assert duet_json["cad_account_equity"] == 4000.0
    assert "effective_bull_leverage" in duet_json["blended_summary"]

    r_adv = client.get("/api/too-busy/daily-advice?strategy_mode=TOO_BUSY_LONG_ONLY&market=US&use_live=false")
    assert r_adv.status_code == 200
    adv_json = r_adv.json()
    assert "action_signal" in adv_json
    assert "execution_clock" in adv_json
    assert "data_freshness" in adv_json
    assert "beginner_decision_guide" in adv_json

    r2 = client.post(
        "/api/too-busy/rebalance-ticket",
        json={
            "strategy_mode": "TOO_BUSY_LONG_ONLY",
            "market": "US",
            "account_type": "ROTH_IRA",
            "cash_balance": 2000.0,
            "current_long_shares": 40,
            "current_cash_etf_shares": 20,
            "hysteresis_pct": 10.0,
            "use_live": False,
        },
    )
    assert r2.status_code == 200
    assert "order_steps" in r2.json()

    r3 = client.get("/api/too-busy/backtest?horizon=16Y_POST_2010&strategy_mode=TOO_BUSY_LONG_ONLY&use_live=false")
    assert r3.status_code == 200
    assert "realistic_net_cagr_pct" in r3.json()


def test_s3_golden_cross_shakeout_closing_settlement_buffer():
    """Ensures Friday 12:50 EST (RSI_10=44.9) and 13:00 EST post-bell settlement (RSI_10=45.29, Ext_50=-7.87%) both hold +40% TQQQ."""
    settled_features = {
        "current_close": 26726.39,
        "previous_close": 26046.90,
        "day_change_pts": 679.49,
        "sma_20": 27273.11,
        "sma_50": 29009.79,
        "sma_250": 27568.98,
        "ext_50_pct": -7.87,
        "ext_250_pct": -3.06,
        "roc_1_pct": 2.61,
        "roc_5_pct": 0.79,
        "roc_10_pct": -5.52,
        "roc_20_pct": -9.10,
        "d_roc_5_pct": 7.05,
        "z_bb_20": -0.60,
        "rsi_5": 51.47,
        "rsi_10": 45.29,
        "is_above_250d": False,
        "is_above_50d": False,
        "is_above_20d": False,
    }
    eval_res = TooBusyEngine.evaluate_from_features(settled_features, strategy_mode="TOO_BUSY_DUAL", market="US")
    assert eval_res["regime_code"] == "GOLDEN_CROSS_SHAKEOUT_REBOUND"
    assert eval_res["target_long_pct"] == 40.0
    assert eval_res["target_short_pct"] == 0.0
    assert eval_res["target_cash_pct"] == 60.0

    # When RSI(10) >= 48.0 profit-taking ceiling (2026-11-30), S1 & S3 reflect SHIELD_ACTIVE / PROFIT_LOCKED -> 100% SGOV
    profit_taken_features = dict(settled_features, current_close=27065.43, rsi_10=48.36, ext_50_pct=-6.54, d_roc_5_pct=18.57)
    res_lo = TooBusyEngine.evaluate_from_features(profit_taken_features, strategy_mode="TOO_BUSY_LONG_ONLY", market="US")
    assert res_lo["target_cash_pct"] == 100.0
    sub_map_lo = {s["id"]: s for s in res_lo["sub_strategies"]}
    assert sub_map_lo["S1"]["status"] == "SHIELD_ACTIVE"
    assert sub_map_lo["S3"]["status"] == "PROFIT_LOCKED"
    assert sub_map_lo["S7"]["status"] == "DISABLED_IN_LONG_ONLY"
    assert all(s.get("status") != "STANDBY" and s.get("tag_label_en") for s in res_lo["sub_strategies"])

    res_du = TooBusyEngine.evaluate_from_features(profit_taken_features, strategy_mode="TOO_BUSY_DUAL", market="US")
    sub_map_du = {s["id"]: s for s in res_du["sub_strategies"]}
    assert sub_map_du["S7"]["status"] == "GUARDRAIL_BLOCKED"


def test_pl737_ema10_and_rvol10_feature_computation():
    """TC-737-01: Verifies EMA_10 and RVol_10 calculations inside compute_index_features."""
    bars = TooBusyEngine.get_ndx_daily_bars(use_live=False)
    closes = [b[1] for b in bars[-300:]]
    feat = TooBusyEngine.compute_index_features(closes)

    expected_ema = round(TooBusyEngine._compute_ema_series(closes, 10)[-1], 2)
    expected_rvol = round(TooBusyEngine._compute_rvol_series(closes, 10)[-1], 2)
    assert abs(feat["ema_10"] - expected_ema) <= 0.01
    assert abs(feat["rvol_10_pct"] - expected_rvol) <= 0.01
    assert feat["rvol_10_pct"] >= 0.0
    assert feat["is_above_ema_10"] is (feat["current_close"] > feat["ema_10"])


def test_pl737_s4_ema10_continuation_bridge_nov30_scenario():
    """TC-737-02: Nov 30 Golden-Cross momentum above EMA_10 with RVol_10 <= 52% holds +30% TQQQ."""
    nov30_features = {
        "current_close": 27065.43,
        "previous_close": 26726.39,
        "day_change_pts": 339.04,
        "ema_10": 26759.15,
        "sma_20": 27207.14,
        "sma_50": 28958.22,
        "sma_250": 27575.87,
        "ext_50_pct": -6.54,
        "ext_250_pct": -1.85,
        "roc_1_pct": 1.27,
        "roc_5_pct": 8.14,
        "roc_10_pct": -3.14,
        "roc_20_pct": -7.80,
        "d_roc_5_pct": 18.57,
        "z_bb_20": -0.16,
        "rsi_5": 57.20,
        "rsi_10": 48.36,
        "rvol_10_pct": 51.0,
        "is_above_250d": False,
        "is_above_50d": False,
        "is_above_20d": False,
        "is_above_ema_10": True,
    }
    res = TooBusyEngine.evaluate_from_features(nov30_features, strategy_mode="TOO_BUSY_LONG_ONLY", market="US")
    assert res["regime_code"] == "GOLDEN_CROSS_REBOUND_BRIDGE"
    assert res["target_long_pct"] == 30.0
    assert res["target_short_pct"] == 0.0
    assert res["target_cash_pct"] == 70.0
    s4 = next(s for s in res["sub_strategies"] if s["id"] == "S4")
    assert s4["status"] == "ACTIVE"
    assert s4["weight_pct"] == 30.0
    assert "BRIDGE ON" in s4["tag_label_en"]


def test_pl737_s4_20d_reclaim_bridge_dec01_scenario():
    """TC-737-03: Dec 1 Golden-Cross 20D SMA reclaim scales 40% when RVol_10 is controlled (<=37.5%), and caps to 30% under inverse-RVol_10 at 49.5%."""
    dec01_features = {
        "current_close": 27408.73,
        "previous_close": 27065.43,
        "day_change_pts": 343.30,
        "ema_10": 26869.00,
        "sma_20": 27179.35,
        "sma_50": 28897.25,
        "sma_250": 27583.38,
        "ext_50_pct": -5.15,
        "ext_250_pct": -0.63,
        "roc_1_pct": 1.27,
        "roc_5_pct": 2.57,
        "roc_10_pct": 1.50,
        "roc_20_pct": -6.00,
        "d_roc_5_pct": 4.23,
        "z_bb_20": 0.45,
        "rsi_5": 62.90,
        "rsi_10": 51.60,
        "rvol_10_pct": 49.5,
        "is_above_250d": False,
        "is_above_50d": False,
        "is_above_20d": True,
        "is_above_ema_10": True,
    }
    # Under 49.5% elevated RVol_10 below 50D SMA, S4 fires 40% raw but Rule H2 inverse-RVol cap holds allocation at 30%
    res = TooBusyEngine.evaluate_from_features(dec01_features, strategy_mode="TOO_BUSY_LONG_ONLY", market="US")
    assert res["regime_code"] == "GOLDEN_CROSS_REBOUND_BRIDGE"
    assert res["target_long_pct"] == 30.0
    assert res["target_cash_pct"] == 70.0
    assert res["risk_hardening"]["rvol_cap_triggered"] is True
    s4 = next(s for s in res["sub_strategies"] if s["id"] == "S4")
    assert s4["weight_pct"] == 40.0
    assert "BRIDGE ON → 40% TQQQ" == s4["tag_label_en"]
    # When RVol_10 calms to 36.0%, full +40% bridge unlocks cleanly
    calm_dec01 = dict(dec01_features, rvol_10_pct=36.0)
    res_calm = TooBusyEngine.evaluate_from_features(calm_dec01, strategy_mode="TOO_BUSY_LONG_ONLY", market="US")
    assert res_calm["target_long_pct"] == 40.0
    assert res_calm["target_cash_pct"] == 60.0


def test_pl737_vol_gate_blocks_crash_whipsaw_mar2020_scenario():
    """TC-737-04: Crash-level RVol_10 > 52% blocks bridge and stays 100% in T-Bills."""
    crash_features = {
        "current_close": 7897.13,
        "previous_close": 7550.00,
        "day_change_pts": 347.13,
        "ema_10": 7551.47,
        "sma_20": 7877.54,
        "sma_50": 8700.00,
        "sma_250": 8056.61,
        "ext_50_pct": -9.23,
        "ext_250_pct": -1.98,
        "roc_1_pct": 4.60,
        "roc_5_pct": 8.35,
        "roc_10_pct": 1.20,
        "roc_20_pct": -14.00,
        "d_roc_5_pct": 8.01,
        "z_bb_20": 0.10,
        "rsi_5": 55.00,
        "rsi_10": 51.30,
        "rvol_10_pct": 63.3,
        "is_above_250d": False,
        "is_above_50d": False,
        "is_above_20d": True,
        "is_above_ema_10": True,
    }
    res = TooBusyEngine.evaluate_from_features(crash_features, strategy_mode="TOO_BUSY_LONG_ONLY", market="US")
    assert res["regime_code"] == "BEAR_CASH_SHIELD"
    assert res["target_long_pct"] == 0.0
    assert res["target_cash_pct"] == 100.0
    s4 = next(s for s in res["sub_strategies"] if s["id"] == "S4")
    assert s4["status"] == "VOL_BLOCKED"
    assert s4["tag_label_en"] == "VOL BLOCK (>52% RVol)"

    guide = TooBusyEngine.build_beginner_decision_guide(res)
    rationale = guide["proposal_rationale"]
    assert "63.3%" in rationale["metric_drivers"][1]["why_en"]
    assert "63.3%" in rationale["metric_drivers"][1]["why_zh"]


def test_pl737_death_cross_never_triggers_rebound_bridge():
    """TC-737-05: Strict Golden-Cross-only scope keeps bridge disabled in Death Crosses."""
    death_cross_features = {
        "current_close": 27400.0,
        "ema_10": 26800.0,
        "sma_20": 27100.0,
        "sma_50": 26000.0,
        "sma_250": 27500.0,
        "ext_50_pct": 5.38,
        "ext_250_pct": -0.36,
        "roc_1_pct": 1.5,
        "roc_5_pct": 4.0,
        "roc_10_pct": 3.0,
        "roc_20_pct": -4.0,
        "d_roc_5_pct": 5.0,
        "z_bb_20": 0.6,
        "rsi_5": 60.0,
        "rsi_10": 52.0,
        "rvol_10_pct": 25.0,
    }
    scores = TooBusyEngine._score_sub_strategies(death_cross_features, "TOO_BUSY_LONG_ONLY")
    assert scores["s4_bridge_tier"] is None
    assert scores["s4_vol_blocked"] is False
    assert scores["s4_weight"] == 0.0
    # Close > 50D with roc_10 > 0 triggers S1 (+30%) + S2 (+30%), not S4 bridge
    assert scores["s1_weight"] == 30.0
    assert scores["s2_weight"] == 30.0

    below_50d_dc = dict(death_cross_features, sma_50=27450.0, sma_250=27500.0, current_close=27300.0)
    scores_dc_below = TooBusyEngine._score_sub_strategies(below_50d_dc, "TOO_BUSY_LONG_ONLY")
    assert scores_dc_below["target_long_pct"] == 0.0
    assert scores_dc_below["s4_weight"] == 0.0
    assert scores_dc_below["s4_bridge_tier"] is None


def test_pl737_no_double_stack_when_s3_active():
    """TC-737-06: S4 bridge never double-stacks atop an already-active S3 allocation."""
    s3_active_features = {
        "current_close": 27000.0,
        "ema_10": 26750.0,
        "sma_20": 26900.0,
        "sma_50": 28900.0,
        "sma_250": 27500.0,
        "ext_50_pct": -6.57,
        "ext_250_pct": -1.82,
        "roc_1_pct": 1.2,
        "roc_5_pct": 3.0,
        "roc_10_pct": -2.0,
        "roc_20_pct": -5.0,
        "d_roc_5_pct": 5.0,
        "z_bb_20": 0.2,
        "rsi_5": 48.0,
        "rsi_10": 44.0,
        "rvol_10_pct": 35.0,
    }
    scores = TooBusyEngine._score_sub_strategies(s3_active_features, "TOO_BUSY_LONG_ONLY")
    assert scores["s3_weight"] == 40.0
    assert scores["s4_weight"] == 0.0
    assert scores["s4_bridge_tier"] is None
    assert scores["target_long_pct"] == 40.0


def test_pl737_backtest_parity_and_non_regression():
    """TC-737-08: Both LONG_ONLY and DUAL deterministic backtests integrate EMA_10 & RVol_10 cleanly."""
    bt_lo = TooBusyEngine.run_backtest(horizon="16Y_POST_2010", strategy_mode="TOO_BUSY_LONG_ONLY", use_live=False)
    bt_du = TooBusyEngine.run_backtest(horizon="16Y_POST_2010", strategy_mode="TOO_BUSY_DUAL", use_live=False)
    assert bt_lo["realistic_net_cagr_pct"] > 0.0
    assert bt_du["realistic_net_cagr_pct"] > 0.0
    assert bt_lo["trades_per_year"] > 0.0
    assert bt_du["trades_per_year"] > 0.0


def test_canada_tqqq_to_parity_sequence_metadata_and_strategy_comparison():
    """Verifies CA 3x BetaPro tickers (TQQQ.TO/SQQQ.TO), S1-S7 sequence metadata, and 3-mode backtest comparison."""
    ca_vehicles = TooBusyEngine.get_vehicle_map("TOO_BUSY_DUAL", market="CA")
    assert ca_vehicles["long_etf"] == "TQQQ.TO"
    assert ca_vehicles["short_etf"] == "SQQQ.TO"
    assert ca_vehicles["cash_etf"] == "CASH.TO"
    assert ca_vehicles["leverage"] == 3.0
    assert ca_vehicles["currency"] == "CAD"

    reg = TooBusyEngine.evaluate_live_regime(strategy_mode="TOO_BUSY_LONG_ONLY", market="CA", use_live=False)
    subs = reg["sub_strategies"]
    assert [s["sequence_stage"] for s in subs] == [1, 1, 1, 1, 2, 3, 3]
    assert all("sequence_badge_en" in s and "sequence_badge_zh" in s for s in subs)

    bt = TooBusyEngine.run_backtest(horizon="16Y_POST_2010", strategy_mode="TOO_BUSY_DUAL", use_live=False)
    comp = bt["strategy_comparison"]
    assert len(comp) == 3
    assert [row["mode"] for row in comp] == ["TOO_BUSY_LONG_ONLY", "TOO_BUSY_DUAL", "CORE_1X"]
    selected_rows = [row for row in comp if row["is_selected"]]
    assert len(selected_rows) == 1
    assert selected_rows[0]["mode"] == "TOO_BUSY_DUAL"





def test_nq_futures_after_hours_never_double_counts_regular_session_drop():
    """
    Regression test:
    1) Between 16:00 and 18:00 EST, NQ=F daily previousClose reflects YESTERDAY's settle,
       whereas today's 16:00 cash session already closed at 27,367.55 (with NQ=F at 27,377.25).
       After-hours NQ=F at 27,386.50 must measure +0.03% vs 27,377.25 — NEVER -0.64%.
    2) When TQQQ extended-hours is actively trading fresher than NQ=F (e.g. -0.63% drop),
       the monitor surfaces TQQQ's real-time extended print; when NQ=F moves into Asia night
       session past 20:00 EST, live NQ=F takes precedence over stale 19:59 TQQQ prints.
    """
    import datetime as dt_mod
    from zoneinfo import ZoneInfo
    from unittest.mock import patch

    ny_tz = ZoneInfo("America/New_York")
    t_1555 = int(dt_mod.datetime(2026, 12, 2, 15, 55, tzinfo=ny_tz).timestamp())
    t_1600 = int(dt_mod.datetime(2026, 12, 2, 16, 0, tzinfo=ny_tz).timestamp())
    t_1620 = int(dt_mod.datetime(2026, 12, 2, 16, 20, tzinfo=ny_tz).timestamp())

    fake_nq = {
        "meta": {"regularMarketPrice": 27386.50, "previousClose": 27563.25},
        "timestamp": [t_1555, t_1600, t_1620],
        "indicators": {"quote": [{"close": [27414.75, 27377.25, 27386.50]}]},
    }
    fake_tqqq = {
        "meta": {"regularMarketPrice": 52.27},
        "timestamp": [t_1555, t_1600, t_1620],
        "indicators": {"quote": [{"close": [52.27, 52.05, 51.94]}]},
    }
    fake_now = dt_mod.datetime(2026, 12, 2, 16, 22, tzinfo=ny_tz)

    class _FakeDT(dt_mod.datetime):
        @classmethod
        def now(cls, tz=None):
            return fake_now if tz is not None else fake_now.replace(tzinfo=None)

    def _mock_chart(symbol, *args, **kwargs):
        return fake_tqqq if symbol == "TQQQ" else fake_nq

    with patch.object(TooBusyEngine, "_fetch_yahoo_chart_json", side_effect=_mock_chart), \
         patch.object(TooBusyEngine, "fetch_live_price", return_value=18.38), \
         patch("backend.engines.too_busy_engine.datetime.datetime", _FakeDT):
        gap = TooBusyEngine.fetch_live_futures_gap(last_ndx_close=27367.55, use_live=True, force_refresh=True)

    assert gap["reference_close"] == 27377.25
    assert gap["futures_price"] == 27386.50
    assert gap["futures_change_pct"] == 0.03
    assert gap["tqqq_extended_price"] == 51.94
    assert gap["tqqq_extended_change_pct"] == -0.63
    assert gap["implied_tqqq_gap_pct"] == -0.63
