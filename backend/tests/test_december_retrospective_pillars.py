"""
Hermetic verification suite for December 2026 Retrospective 3-Pillar Upgrades:
- Pillar 1: Cold-Start Pilot Tranching, Active 5D Snapback Exhaustion Cap (<=30%), Same-Day Intraday Event Fix
- Pillar 2: Display-Only Portfolio Beta Telemetry (STRICTLY never alters QQU sizing) & Cross-Profile Regime Consensus
- Pillar 3: Honest POST_250D_ROLLOVER_WATCH vs RECOVERY_PIVOT classification, Continuous Model State tracker, and Expectancy DNA
"""

import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.too_busy_engine import TooBusyEngine


def _dec30_rollover_features(**overrides):
    base = {
        "current_close": 27611.2,
        "previous_close": 27755.8,
        "day_change_pts": -144.6,
        "ema_10": 27480.0,
        "sma_20": 27096.2,
        "sma_50": 27546.8,
        "sma_200": 28347.3,
        "sma_250": 27716.9,
        "sma_50_slope_5d_pct": -0.72,
        "high_250d": 31224.5,
        "drawdown_250d_pct": -11.57,
        "prev_above_250": True,
        "prev_above_50": True,
        "is_above_250d": False,
        "is_above_200d": False,
        "is_above_50d": True,
        "ext_50_pct": 0.23,
        "ext_200_pct": -2.60,
        "ext_250_pct": -0.38,
        "roc_1_pct": -0.49,
        "roc_5_pct": 0.33,
        "roc_10_pct": 7.35,
        "roc_20_pct": 2.02,
        "roc_63_pct": -9.20,
        "roc_126_pct": -7.40,
        "d_roc_5_pct": -6.66,
        "z_bb_20": 0.75,
        "rsi_5": 51.4,
        "rsi_10": 54.8,
        "rvol_10_pct": 25.0,
        "vxn_level": 22.1,
        "vix_level": 16.1,
        "tnx_level": 5.06,
        "dxy_level": 103.5,
        "vix_term_ratio": 0.859,
    }
    base.update(overrides)
    return base


def test_p1_active_snapback_exhaustion_cap_and_waterfall_conservation():
    """Pillar 1: 5D surge >= 6% & RSI_5 >= 75 caps leveraged exposure <= 30% while preserving waterfall conservation."""
    feat = _dec30_rollover_features(
        current_close=28500.0,
        sma_200=28000.0,
        sma_250=27660.0,
        sma_50=27810.0,
        sma_50_slope_5d_pct=0.2,
        is_above_250d=True,
        is_above_200d=True,
        ext_50_pct=2.5,
        roc_5_pct=7.5,
        rsi_5=76.5,
        rvol_10_pct=22.0,
        vxn_level=20.0,
        d_roc_5_pct=3.0,
    )
    res_2x = TooBusyEngine.evaluate_from_features(feat, strategy_profile="PRISM_SHIELD_2X", market="CA")
    assert res_2x["risk_hardening"]["snapback_cap_triggered"] is True
    assert res_2x["target_long_pct"] == 30.0
    assert round(res_2x["target_long_pct"] + res_2x["target_gold_pct"] + res_2x["target_cash_pct"], 1) == 100.0

    # Verify Waterfall Conservation Identity (step[k].before_pct == step[k-1].after_pct)
    wf = res_2x["decision_waterfall"]
    for idx in range(1, len(wf)):
        assert wf[idx]["before_pct"] == wf[idx - 1]["after_pct"]
    assert wf[-1]["after_pct"] == res_2x["target_long_pct"]

    # CORE_1X remains exempt
    res_1x = TooBusyEngine.evaluate_from_features(feat, strategy_mode="CORE_1X", market="US")
    assert res_1x["risk_hardening"]["snapback_cap_triggered"] is False
    assert res_1x["target_long_pct"] == 100.0


def test_p1_intraday_same_day_tier1_event_never_fails_clear():
    """Pillar 1: At 11:21 ET on 2026-12-30, upcoming 14:00 ET FOMC Minutes surfaces as INTRADAY_EVENT_PENDING."""
    fake_events = [
        {
            "title": "FOMC Meeting Minutes",
            "country": "USD",
            "category": "MACRO_USD",
            "impact": "High",
            "date_et": "2026-12-30",
            "time_et": "14:00",
            "forecast": "",
            "previous": "",
            "is_today": True,
            "is_high_risk_event": True,
        }
    ]
    now_before = datetime.datetime(2026, 12, 30, 11, 21, tzinfo=ZoneInfo("America/New_York"))
    now_after = datetime.datetime(2026, 12, 30, 14, 15, tzinfo=ZoneInfo("America/New_York"))

    with patch.object(PreMarketEngine, "fetch_economic_calendar", return_value=(fake_events, "FOREXFACTORY_LIVE")), \
         patch.object(PreMarketEngine, "fetch_ndx_bellwether_earnings", return_value=[]):
        res_before = PreMarketEngine.get_next_session_macro_events(now_et=now_before, use_live=True)
        res_after = PreMarketEngine.get_next_session_macro_events(now_et=now_after, use_live=True)

    assert len(res_before["intraday_pending_events"]) == 1
    assert res_before["intraday_pending_events"][0]["title"] == "FOMC Meeting Minutes"
    assert res_after["intraday_pending_events"] == []

    feat = _dec30_rollover_features(
        intraday_pending_events=res_before["intraday_pending_events"],
        next_session_high_risk_events=[],
        calendar_source="FOREXFACTORY_LIVE",
        calendar_verified=True,
    )
    reg = TooBusyEngine.evaluate_from_features(feat, strategy_profile="PRISM_SHIELD_2X", market="CA")
    assert reg["event_guardrail"]["status"] == "INTRADAY_EVENT_PENDING"
    assert "FOMC Meeting Minutes" in reg["event_guardrail"]["note_en"]


def test_p1_cold_start_pilot_tranche_and_p2_display_only_beta_never_alters_qqu():
    """
    Pillar 1 & 2:
    - Fresh 0% entry in Dec 30 fragile/split regime caps Day-1 QQU.TO at 20% (vs 50% raw) and bypasses 40% hysteresis.
    - Passing heavy GOOGL/META/NVDA stock holdings produces display-only beta telemetry and NEVER changes QQU.TO sizing.
    """
    gold_off = {"symbol": "CGL.TO", "trend_on": False, "price": 26.4, "source": "OFFLINE_TEST"}
    mocked_regime = TooBusyEngine.evaluate_from_features(
        _dec30_rollover_features(current_close=27670.7, ext_50_pct=0.45),
        strategy_profile="PRISM_SHIELD_2X",
        market="CA",
        gold_trend_state=gold_off,
    )
    mocked_regime["live_etf_prices"] = {"QQU.TO": 31.68, "QQD.TO": 25.31, "CGL.TO": 26.43, "CBIL.TO": 50.01}
    mocked_regime["rebalance_locked"] = False

    heavy_holdings = [
        {"symbol": "NVDA", "shares_held": 200, "buy_in_price": 137.12},
        {"symbol": "GOOGL", "shares_held": 100, "buy_in_price": 281.54},
        {"symbol": "META", "shares_held": 40, "buy_in_price": 708.44},
    ]

    with patch.object(TooBusyEngine, "evaluate_live_regime", return_value=mocked_regime):
        tkt_no_stocks = TooBusyEngine.compute_rebalance_ticket(
            strategy_profile="PRISM_SHIELD_2X",
            market="CA",
            account_type="TFSA",
            cash_balance=10000.0,
            current_long_shares=0,
            current_cash_etf_shares=0,
            hysteresis_pct=40.0,
            use_live=False,
            stock_holdings=[],
        )
        tkt_with_stocks = TooBusyEngine.compute_rebalance_ticket(
            strategy_profile="PRISM_SHIELD_2X",
            market="CA",
            account_type="TFSA",
            cash_balance=10000.0,
            current_long_shares=0,
            current_cash_etf_shares=0,
            hysteresis_pct=40.0,
            use_live=False,
            stock_holdings=heavy_holdings,
        )

    # Cold-start pilot triggered: 50% -> 20% pilot, and executes despite 40% hysteresis
    assert tkt_no_stocks["cold_start_pilot"]["is_triggered"] is True
    assert tkt_no_stocks["cold_start_pilot"]["pre_pilot_long_pct"] == 50.0
    assert tkt_no_stocks["cold_start_pilot"]["post_pilot_long_pct"] == 20.0
    assert tkt_no_stocks["target_allocation"]["target_long_pct"] == 20.0
    assert tkt_no_stocks["rebalance_required"] is True

    # STRICT INVARIANT: Heavy stock holdings NEVER alter QQU sizing or order shares
    assert tkt_with_stocks["target_allocation"] == tkt_no_stocks["target_allocation"]
    assert tkt_with_stocks["order_steps"] == tkt_no_stocks["order_steps"]
    beta_tel = tkt_with_stocks["portfolio_beta_telemetry"]
    assert beta_tel is not None
    assert beta_tel["display_only"] is True
    assert beta_tel["modifies_qqu_sizing"] is False
    assert beta_tel["holdings_count"] == 3
    assert beta_tel["holdings_weighted_beta_ndx"] > 1.0


def test_p2_regime_consensus_and_p3_honest_rollover_label():
    """Pillar 2 & 3: Dec 30 rollover classifies as POST_250D_ROLLOVER_WATCH (not RECOVERY_PIVOT) and SPLIT_CAUTION."""
    reg = TooBusyEngine.evaluate_from_features(
        _dec30_rollover_features(current_close=27670.7, ext_50_pct=0.45),
        strategy_profile="PRISM_SHIELD_2X",
        market="CA",
    )
    assert reg["regime_code"] == "POST_250D_ROLLOVER_WATCH"
    assert "Breakdown Watch" in reg["regime_label_en"]
    assert reg["regime_consensus"]["state"] == "SPLIT_CAUTION"
    assert reg["regime_consensus"]["is_above_200d"] is False

    guide = TooBusyEngine.build_beginner_decision_guide(reg)
    assert guide["action_verdict"]["verdict_color"] == "AMBER"
    assert "50D" in guide["action_verdict"]["headline_en"]

    # True upward recovery (came from below 250D, outside ±0.35% knife-edge, positive 5D momentum & non-negative d_roc_5) stays RECOVERY_PIVOT
    rec_feat = _dec30_rollover_features(current_close=27670.7, ext_50_pct=0.45, prev_above_250=False, roc_5_pct=2.8, d_roc_5_pct=1.4)
    reg_rec = TooBusyEngine.evaluate_from_features(rec_feat, strategy_profile="PRISM_SHIELD_2X", market="CA")
    assert reg_rec["regime_code"] == "RECOVERY_PIVOT"


def test_p3_continuous_model_state_and_backtest_expectancy_dna():
    """Pillar 3: Continuous model state computes cleanly and backtest returns daily_hit_rate_pct & sub_50_month_pct."""
    bars = TooBusyEngine.generate_deterministic_ndx_history()[-350:]
    cont = TooBusyEngine._compute_continuous_model_state(
        bars,
        strategy_profile="PRISM_SHIELD_2X",
        live_target_long_pct=50.0,
        long_etf="QQU.TO",
    )
    assert cont is not None
    assert "continuous_long_pct" in cont
    assert cont["raw_target_long_pct"] == 50.0
    assert cont["hysteresis_pct"] == 40.0

    bt = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010",
        strategy_profile="PRISM_SHIELD_2X",
        use_live=False,
    )
    assert bt["daily_hit_rate_pct"] is not None
    assert 0.0 <= bt["daily_hit_rate_pct"] <= 100.0
    assert bt["sub_50_month_pct"] is not None
    assert 0.0 <= bt["sub_50_month_pct"] <= 100.0
