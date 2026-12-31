"""
Hermetic regression suite for PL-764 (Epic 48, Issues #205-#208):
- E1 (H1b): 50D SMA Day-1 reclaim confirmation buffer (< +0.75% -> cap 60% raw)
- E2 (H2b): Smooth high-vol near-50D transition band (RVol_10 >= 30% & Ext_50 < +1.5% -> cap 60% raw)
- E3: Declining-50D slope gate (5d slope < -0.5% & Ext_50 < +2.5% -> defer S2, cap 70% raw)
- U1: GOLDEN_CONVERGING trend cross state + AMBER sig_macro_climate light
- U2: Display-only EOD cross-asset macro stress & 5D snapback exhaustion telemetry
- Backtest parity, CORE_1X exemption, and Dec 18 -> Dec 21 hysteresis whipsaw protection
"""

from unittest.mock import patch

from backend.engines.too_busy_engine import TooBusyEngine


def _base_bull_reclaim_features(**overrides):
    base = {
        "current_close": 27897.9,
        "previous_close": 27826.8,
        "day_change_pts": 71.1,
        "ema_10": 26983.5,
        "sma_20": 26777.6,
        "sma_50": 27809.7,
        "sma_250": 27662.6,
        "sma_50_slope_5d_pct": -1.42,
        "high_250d": 31227.0,
        "drawdown_250d_pct": -10.66,
        "prev_above_250": True,
        "prev_above_50": False,
        "ext_50_pct": 0.32,
        "ext_250_pct": 0.85,
        "roc_1_pct": 0.26,
        "roc_5_pct": 7.50,
        "roc_10_pct": 5.46,
        "roc_20_pct": 4.20,
        "d_roc_5_pct": 9.40,
        "z_bb_20": 1.45,
        "rsi_5": 76.0,
        "rsi_10": 61.2,
        "rvol_10_pct": 31.3,
        "vxn_level": 22.7,
        "vix_level": 17.0,
        "tnx_level": 5.01,
        "dxy_level": 106.29,
        "vix_term_ratio": 0.855,
    }
    base.update(overrides)
    return base


def test_tc764_01_dec21_forensic_replay_caps_qqu_to_30_and_surfaces_advisories():
    """TC-764-01: Exact Dec 21, 2026 ^NDX snapshot hardens raw to 60%, Vol20 to 40%, and Snapback Cap to 30% QQU.TO."""
    gold_off = {
        "symbol": "CGL.TO",
        "reference_symbol": "GLD",
        "price": 331.29,
        "sma_20": 337.25,
        "sma_100": 375.81,
        "trend_on": False,
        "source": "OFFLINE_TEST",
    }
    res = TooBusyEngine.evaluate_from_features(
        _base_bull_reclaim_features(),
        strategy_profile="PRISM_SHIELD_2X",
        market="CA",
        gold_trend_state=gold_off,
    )
    assert res["target_long_pct"] == 30.0
    assert res["target_gold_pct"] == 0.0
    assert res["target_cash_pct"] == 70.0

    rh = res["risk_hardening"]
    assert rh["is_triggered"] is True
    assert rh["buffer_50d_triggered"] is True
    assert rh["high_vol_near_50d_triggered"] is True
    assert rh["declining_50d_slope_triggered"] is True
    assert rh["snapback_cap_triggered"] is True
    assert rh["pre_hardening_long_pct"] == 100.0
    assert rh["post_hardening_long_pct"] == 60.0

    assert res["features"]["trend_cross_state"] == "GOLDEN_CONVERGING"

    ma = res["macro_advisory"]
    assert ma["display_only"] is True
    assert ma["has_warnings"] is True
    assert ma["macro_headwind_triggered"] is True
    assert ma["snapback_exhaustion_triggered"] is True
    codes = {w["code"] for w in ma["warnings"]}
    assert {"TNX_YIELD_STRESS", "DXY_STRESS", "SNAPBACK_EXHAUSTION"}.issubset(codes)


def test_tc764_02_e1_50d_reclaim_buffer_clears_on_day2_or_strong_thrust():
    """TC-764-02: Day-1 +0.32% caps raw at 60%, while Day-2 or strong >=+0.75% thrust unlocks 100% raw."""
    calm_base = _base_bull_reclaim_features(
        sma_50_slope_5d_pct=0.25,
        rvol_10_pct=18.0,
        vxn_level=18.0,
        vix_level=15.0,
        roc_5_pct=2.0,
        rsi_5=62.0,
        tnx_level=None,
        dxy_level=None,
    )
    # Day-1 weak probe (< +0.75%) -> capped at 60%
    r_day1 = TooBusyEngine.evaluate_from_features(calm_base, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert r_day1["risk_hardening"]["buffer_50d_triggered"] is True
    assert r_day1["risk_hardening"]["high_vol_near_50d_triggered"] is False
    assert r_day1["risk_hardening"]["declining_50d_slope_triggered"] is False
    assert r_day1["target_long_pct"] == 60.0

    # Day-2 hold (prev_above_50=True) -> unblocked 100%
    r_day2 = TooBusyEngine.evaluate_from_features(
        {**calm_base, "prev_above_50": True}, strategy_mode="TOO_BUSY_LONG_ONLY"
    )
    assert r_day2["risk_hardening"]["is_triggered"] is False
    assert r_day2["target_long_pct"] == 100.0

    # Day-1 strong thrust (+1.10% >= +0.75%) -> unblocked 100%
    r_thrust = TooBusyEngine.evaluate_from_features(
        {**calm_base, "ext_50_pct": 1.10, "current_close": 28115.6}, strategy_mode="TOO_BUSY_LONG_ONLY"
    )
    assert r_thrust["risk_hardening"]["is_triggered"] is False
    assert r_thrust["target_long_pct"] == 100.0


def test_tc764_03_e2_high_vol_near_50d_smooth_transition_band():
    """TC-764-03: RVol_10 >= 30% & Ext_50 < +1.5% caps raw at 60%; clears once Ext_50 >= 1.5% or RVol < 30%."""
    base = _base_bull_reclaim_features(
        prev_above_50=True,
        sma_50_slope_5d_pct=0.2,
        ext_50_pct=0.90,
        rvol_10_pct=31.0,
        vxn_level=22.0,
        roc_5_pct=2.0,
        rsi_5=60.0,
    )
    r_hit = TooBusyEngine.evaluate_from_features(base, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert r_hit["risk_hardening"]["high_vol_near_50d_triggered"] is True
    assert r_hit["risk_hardening"]["buffer_50d_triggered"] is False
    assert r_hit["risk_hardening"]["post_hardening_long_pct"] == 60.0

    r_far = TooBusyEngine.evaluate_from_features({**base, "ext_50_pct": 2.0}, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert r_far["risk_hardening"]["high_vol_near_50d_triggered"] is False
    assert r_far["target_long_pct"] == 100.0

    r_calm = TooBusyEngine.evaluate_from_features({**base, "rvol_10_pct": 24.0}, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert r_calm["risk_hardening"]["high_vol_near_50d_triggered"] is False
    assert r_calm["target_long_pct"] == 100.0


def test_tc764_04_e3_declining_50d_slope_gate_defers_s2_turbo():
    """TC-764-04: Declining 50D slope (< -0.5%) & Ext_50 < +2.5% defers S2 (caps raw at 70%)."""
    base = _base_bull_reclaim_features(
        prev_above_50=True,
        ext_50_pct=1.80,
        rvol_10_pct=20.0,
        vxn_level=19.0,
        sma_50_slope_5d_pct=-0.80,
        roc_5_pct=2.0,
        rsi_5=60.0,
    )
    r_hit = TooBusyEngine.evaluate_from_features(base, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert r_hit["risk_hardening"]["declining_50d_slope_triggered"] is True
    assert r_hit["risk_hardening"]["post_hardening_long_pct"] == 70.0
    assert r_hit["target_long_pct"] == 70.0

    r_flat = TooBusyEngine.evaluate_from_features({**base, "sma_50_slope_5d_pct": -0.20}, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert r_flat["risk_hardening"]["declining_50d_slope_triggered"] is False
    assert r_flat["target_long_pct"] == 100.0


def test_tc764_05_core_1x_exempt_and_macro_advisory_never_mutates_weight():
    """TC-764-05: CORE_1X is exempt from E1/E2/E3 and macro_advisory is strictly display-only."""
    f = _base_bull_reclaim_features()
    r_core = TooBusyEngine.evaluate_from_features(f, strategy_mode="CORE_1X")
    assert r_core["risk_hardening"]["is_triggered"] is False
    assert r_core["target_long_pct"] == 100.0
    assert r_core["macro_advisory"]["display_only"] is True
    assert r_core["macro_advisory"]["has_warnings"] is True

    # Toggling severe macro stress values (TNX/DXY/VIX term) on leveraged mode must NOT alter target_long_pct
    f_no_macro = _base_bull_reclaim_features(tnx_level=3.8, dxy_level=99.0, vix_term_ratio=0.85, roc_5_pct=2.0, rsi_5=55.0)
    f_high_macro = _base_bull_reclaim_features(tnx_level=5.2, dxy_level=108.0, vix_term_ratio=1.12, roc_5_pct=2.0, rsi_5=55.0)
    r_no = TooBusyEngine.evaluate_from_features(f_no_macro, strategy_profile="PRISM_SHIELD_2X", market="US")
    r_hi = TooBusyEngine.evaluate_from_features(f_high_macro, strategy_profile="PRISM_SHIELD_2X", market="US")
    assert r_no["target_long_pct"] == r_hi["target_long_pct"]
    assert r_no["macro_advisory"]["has_warnings"] is False
    assert r_hi["macro_advisory"]["has_warnings"] is True
    assert r_hi["macro_advisory"]["vix_term_ratio"] == 1.12


def test_tc764_06_golden_converging_vs_intact_and_guide_amber_light():
    """TC-764-06: Narrow falling 50D>250D classifies as GOLDEN_CONVERGING with AMBER macro checklist light."""
    conv = TooBusyEngine.classify_trend_cross({
        "current_close": 27898.0,
        "sma_20": 26778.0,
        "sma_50": 27810.0,
        "sma_250": 27663.0,
        "sma_50_slope_5d_pct": -1.42,
    })
    assert conv["state"] == "GOLDEN_CONVERGING"
    assert conv["is_golden_cross"] is True
    assert "Converging" in conv["label_en"]

    intact = TooBusyEngine.classify_trend_cross({
        "current_close": 28500.0,
        "sma_20": 28200.0,
        "sma_50": 28000.0,
        "sma_250": 27000.0,
        "sma_50_slope_5d_pct": 0.4,
    })
    assert intact["state"] == "GOLDEN_INTACT"

    res = TooBusyEngine.evaluate_from_features(_base_bull_reclaim_features(), strategy_profile="PRISM_SHIELD_2X")
    guide = TooBusyEngine.build_beginner_decision_guide(res)
    sig_macro = next(s for s in guide["key_signals_checklist"] if s["id"] == "sig_macro_climate")
    assert sig_macro["traffic_light"] == "AMBER"
    assert "CONVERGING" in sig_macro["status_badge_en"]
    macro_driver = next(d for d in guide["proposal_rationale"]["metric_drivers"] if d["id"] == "driver_macro")
    assert "Converging" in macro_driver["title_en"]


def test_tc764_07_compute_index_features_prev_above_50_and_offline_backtest_parity():
    """TC-764-07: compute_index_features accurately tracks prev_above_50; 4-profile offline backtest runs cleanly."""
    closes = [100.0] * 259 + [105.0]
    feat = TooBusyEngine.compute_index_features(closes)
    assert feat["prev_above_50"] is False
    assert feat["is_above_50d"] is True

    closes_above = [100.0] * 258 + [105.0, 106.0]
    feat2 = TooBusyEngine.compute_index_features(closes_above)
    assert feat2["prev_above_50"] is True
    assert feat2["is_above_50d"] is True

    bt = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010",
        strategy_profile="PRISM_SHIELD_2X",
        use_live=False,
    )
    comp = bt.get("strategy_profile_comparison") or []
    assert len(comp) == 4
    assert bt["realistic_net_cagr_pct"] is not None


def test_tc764_08_dec18_to_dec21_hysteresis_blocks_whipsaw_buy():
    """TC-764-08: Holding 20% QQU.TO under 30% hysteresis ignores Dec 21's hardened 40% target (0 whipsaw)."""
    mocked_regime = TooBusyEngine.evaluate_from_features(
        _base_bull_reclaim_features(),
        strategy_profile="PRISM_SHIELD_2X",
        market="CA",
        gold_trend_state={
            "symbol": "CGL.TO",
            "reference_symbol": "GLD",
            "price": 331.29,
            "sma_20": 337.25,
            "sma_100": 375.81,
            "trend_on": False,
            "source": "OFFLINE_TEST",
        },
    )
    mocked_regime["live_etf_prices"] = {
        "QQU.TO": 32.22,
        "QQD.TO": 25.00,
        "CGL.TO": 27.37,
        "CBIL.TO": 50.08,
    }
    mocked_regime["rebalance_locked"] = False
    mocked_regime["signal_status"] = "OK"

    # ~20% QQU.TO (62 * 32.22 = 1997.64), ~80% CBIL.TO (160 * 50.08 = 8012.80) -> Total ~10,010.44
    with patch.object(TooBusyEngine, "evaluate_live_regime", return_value=mocked_regime):
        ticket = TooBusyEngine.compute_rebalance_ticket(
            strategy_profile="PRISM_SHIELD_2X",
            market="CA",
            account_type="TFSA",
            has_usd_subaccount=False,
            cash_balance=0.0,
            current_long_shares=62,
            current_short_shares=0,
            current_gold_shares=0,
            current_cash_etf_shares=160,
            hysteresis_pct=30.0,
            use_live=False,
        )
    assert ticket["target_allocation"]["target_long_pct"] == 30.0
    assert ticket["rebalance_required"] is False
    assert ticket["order_steps"] == []
