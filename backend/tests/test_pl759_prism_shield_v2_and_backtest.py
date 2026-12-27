"""PL-759 (Epic 45): PRISM Shield 2x v2.0 (Option A), Multi-Asset 1x Profile & Backtest Integrity Tests."""

import pytest
from fastapi.testclient import TestClient

from backend.engines.too_busy.backtest import _build_aligned_series, _compute_sharpe_and_dsr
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


def test_tc_759_01_option_a_profile_defaults_and_profit_lock_off():
    """TC-759-01: PRISM_SHIELD_2X uses Option A params and all 4 profiles default Profit-Lock to OFF."""
    profiles = TooBusyEngine.STRATEGY_PROFILES
    assert set(profiles.keys()) == {
        "PRISM_SHIELD_2X",
        "TOO_BUSY_3X_GROWTH",
        "CORE_1X_DEFENSIVE",
        "MULTI_ASSET_1X_CONSERVATIVE",
    }
    p2 = profiles["PRISM_SHIELD_2X"]
    assert p2["vol_scale_target"] == 20.0
    assert p2["gold_idle_cap_pct"] == 40.0
    assert p2["default_hysteresis_pct"] == 40.0
    assert p2["defensive_exit_step_pct"] == 20.0
    assert p2["min_hold_days"] == 0
    assert p2["block_s3_breakdown"] is True
    assert p2["s4_panic_cap_pct"] == 30.0
    assert p2["gold_monthly_only"] is True

    for pid, cfg in profiles.items():
        assert cfg["default_profit_lock_mode"] == "OFF", f"{pid} must default profit_lock_mode=OFF"


def test_tc_759_02_s3_blocked_in_late_bull_breakdown_and_s4_panic_capped():
    """TC-759-02: Profile rules block S3 in LATE_BULL_BREAKDOWN and cap S4 panic knife-catches."""
    # Price & 20D SMA dropped below 250D while sluggish 50D SMA is still above 250D with negative 5d slope
    breakdown_feats = _make_features(
        current_close=19400.0,
        sma_20=19700.0,
        sma_50=20100.0,
        sma_50_slope_5d_pct=-0.6,
        sma_250=20000.0,
        ext_50_pct=-3.5,
        ext_250_pct=-3.0,
        rsi_5=32.0,
        rsi_10=38.0,
        roc_5_pct=-2.2,
        d_roc_5_pct=1.1,
        rvol_10_pct=24.0,
        vxn_level=24.0,
        vix_level=19.0,
    )
    res_p2 = TooBusyEngine.evaluate_from_features(breakdown_feats, strategy_profile="PRISM_SHIELD_2X", market="US")
    assert res_p2["features"]["trend_cross_state"] == "LATE_BULL_BREAKDOWN"
    assert res_p2["target_long_pct"] == 0.0

    # Clean golden shakeout (20D > 250D and non-negative 50D slope, brief dip below 250D) still permits S3
    shakeout_feats = _make_features(
        current_close=19920.0,
        sma_20=20150.0,
        sma_50=20400.0,
        sma_50_slope_5d_pct=0.1,
        sma_250=20000.0,
        ext_50_pct=-2.35,
        ext_250_pct=-0.4,
        rsi_10=39.0,
        d_roc_5_pct=1.4,
        rvol_10_pct=18.0,
        vxn_level=19.0,
        vix_level=15.0,
    )
    res_sh = TooBusyEngine.evaluate_from_features(shakeout_feats, strategy_profile="PRISM_SHIELD_2X", market="US")
    assert res_sh["features"]["trend_cross_state"] == "GOLDEN_SHAKEOUT"
    assert res_sh["target_long_pct"] == 40.0

    # S4 extreme panic flush capped at 30% in PRISM_SHIELD_2X and 40% in TOO_BUSY_3X_GROWTH
    panic_feats = _make_features(
        current_close=17800.0,
        sma_20=19200.0,
        sma_50=19900.0,
        sma_250=20000.0,
        ext_50_pct=-10.5,
        ext_250_pct=-11.0,
        roc_5_pct=-9.2,
        z_bb_20=-2.7,
        rsi_5=14.0,
        rsi_10=21.0,
        rvol_10_pct=42.0,
        vxn_level=40.0,
        vix_level=32.0,
    )
    res_panic_2x = TooBusyEngine.evaluate_from_features(panic_feats, strategy_profile="PRISM_SHIELD_2X", market="US")
    res_panic_3x = TooBusyEngine.evaluate_from_features(panic_feats, strategy_profile="TOO_BUSY_3X_GROWTH", market="US")
    assert res_panic_2x["target_long_pct"] == 30.0
    assert res_panic_3x["target_long_pct"] == 40.0


def test_tc_759_03_asymmetric_min_hold_blocks_entries_never_exits():
    """TC-759-03: Add-only hold blocks upward adds on existing holdings, never fresh 0%->long entries or defensive exits."""
    # Fresh 0% -> 70% entry (0 shares held) executes immediately even with min_hold_days=5
    fresh_ticket = TooBusyEngine.compute_rebalance_ticket(
        strategy_profile="PRISM_SHIELD_2X",
        market="US",
        cash_balance=0.0,
        current_long_shares=0,
        current_cash_etf_shares=100,
        custom_long_price=100.0,
        custom_cash_etf_price=100.0,
        override_target_long_pct=70.0,
        days_since_last_entry=3,
        min_hold_days=5,
        use_live=False,
    )
    assert fresh_ticket["min_hold_days"] == 5
    assert fresh_ticket["entry_hold_blocked"] is False
    assert fresh_ticket["rebalance_required"] is True

    # Holding 30% QLD, day 3 since last entry -> upward add to 70% QLD pauses inside 5d add-only lock
    add_ticket = TooBusyEngine.compute_rebalance_ticket(
        strategy_profile="PRISM_SHIELD_2X",
        market="US",
        cash_balance=0.0,
        current_long_shares=30,
        current_cash_etf_shares=70,
        custom_long_price=100.0,
        custom_cash_etf_price=100.0,
        override_target_long_pct=70.0,
        days_since_last_entry=3,
        min_hold_days=5,
        hysteresis_pct=30.0,
        use_live=False,
    )
    assert add_ticket["min_hold_days"] == 5
    assert add_ticket["entry_hold_blocked"] is True
    assert add_ticket["rebalance_required"] is False
    assert add_ticket["order_steps"] == []

    # Holding 70% QLD -> defensive exit to 0% or >=20% cut inside day 3 executes IMMEDIATELY
    exit_zero = TooBusyEngine.compute_rebalance_ticket(
        strategy_profile="PRISM_SHIELD_2X",
        market="US",
        cash_balance=0.0,
        current_long_shares=70,
        current_cash_etf_shares=30,
        custom_long_price=100.0,
        custom_cash_etf_price=100.0,
        override_target_long_pct=0.0,
        days_since_last_entry=3,
        hysteresis_pct=30.0,
        use_live=False,
    )
    assert exit_zero["entry_hold_blocked"] is False
    assert exit_zero["rebalance_required"] is True
    assert any(s["action"] == "SELL" and s["symbol"] == "QLD" for s in exit_zero["order_steps"])

    defensive_cut = TooBusyEngine.compute_rebalance_ticket(
        strategy_profile="PRISM_SHIELD_2X",
        market="US",
        cash_balance=0.0,
        current_long_shares=80,
        current_gold_shares=20,
        current_cash_etf_shares=0,
        custom_long_price=100.0,
        custom_gold_price=100.0,
        custom_cash_etf_price=100.0,
        override_target_long_pct=55.0,
        days_since_last_entry=3,
        hysteresis_pct=30.0,
        use_live=False,
    )
    assert defensive_cut["entry_hold_blocked"] is False
    assert defensive_cut["exit_override_applied"] is True
    assert defensive_cut["rebalance_required"] is True


def test_tc_759_04_peak_long_price_triggers_t2_ratchet_after_pullback():
    """TC-759-04: peak_long_price fixes profit-lock anchor so T2 ratchet remembers historical peak."""
    # Entry $100, current $108 (+8% gain) is below T2 (+30% on 2x BALANCED),
    # EXCEPT peak_long_price=$135 (+35% > T2=+30%, pulled back below T1*0.85=+12.75%) -> T2 stop exits to 0%!
    t = TooBusyEngine.compute_rebalance_ticket(
        strategy_profile="PRISM_SHIELD_2X",
        profit_lock_mode="BALANCED",
        market="US",
        cash_balance=0.0,
        current_long_shares=80,
        current_cash_etf_shares=20,
        custom_long_price=108.0,
        custom_cash_etf_price=100.0,
        avg_long_entry_price=100.0,
        peak_long_price=135.0,
        use_live=False,
    )
    assert t["profit_lock"]["stage"] == "FLOOR_STOP_TRIGGERED"
    assert t["profit_lock"]["peak_gain_pct"] == 35.0
    assert t["profit_lock"]["is_triggered"] is True
    assert t["target_allocation"]["target_long_pct"] == 0.0
    assert t["rebalance_required"] is True


def test_tc_759_05_multi_asset_1x_dual_momentum_and_backwardation_brake():
    """TC-759-05: MULTI_ASSET_1X_CONSERVATIVE ranks by excess momentum, sizes via Vol16, brakes on VIX inversion."""
    rising = [100.0 * (1.0012 ** i) for i in range(250)]
    gold_up = [100.0 * (1.0009 ** i) for i in range(250)]
    flat = [100.0 for _ in range(250)]

    contango = TooBusyEngine.compute_multi_asset_allocation(
        market="US",
        use_live=False,
        target_vol_pct=16.0,
        preloaded_closes={"QQQ": rising, "SPY": rising, "GLD": gold_up, "TLT": flat},
        rf_ann=0.04,
        vix_term_ratio=0.90,
    )
    assert contango["eq_backwardation_brake"] is False
    assert contango["target_equity_pct"] > 0.0
    tot = contango["target_equity_pct"] + contango["target_gold_pct"] + contango["target_bond_pct"] + contango["target_cash_pct"]
    assert round(tot, 1) == 100.0

    # VIX/VIX3M >= 1.02 forces equity sleeves out while GLD still holds if uptrending
    inverted = TooBusyEngine.compute_multi_asset_allocation(
        market="US",
        use_live=False,
        target_vol_pct=16.0,
        preloaded_closes={"QQQ": rising, "SPY": rising, "GLD": gold_up, "TLT": flat},
        rf_ann=0.04,
        vix_term_ratio=1.08,
    )
    assert inverted["eq_backwardation_brake"] is True
    assert inverted["target_equity_pct"] == 0.0
    assert inverted["target_gold_pct"] > 0.0
    assert inverted["target_cash_pct"] > 0.0

    # CA rebalance ticket supports QQC.TO / XIC.TO / CGL.TO / ZTL.TO / CBIL.TO
    ma_ticket = TooBusyEngine.compute_rebalance_ticket(
        strategy_profile="MULTI_ASSET_1X_CONSERVATIVE",
        market="CA",
        cash_balance=10000.0,
        current_long_shares=0,
        current_cash_etf_shares=0,
        use_live=False,
    )
    v_map = ma_ticket["current_allocation"]
    assert v_map["long_etf"] == "QQC.TO"
    assert v_map["secondary_etf"] == "XIC.TO"
    assert v_map["bond_etf"] == "ZTL.TO"
    assert v_map["gold_etf"] == "CGL.TO"


def test_tc_759_06_backtest_backward_ratio_anchor_zero_splice_cliff():
    """TC-759-06: Pre-IPO GLD/CAD backward-ratio anchor produces seamless continuity at splice date."""
    dates = [f"2004-11-{d:02d}" for d in range(1, 26)]
    # Live map starts only at day 15 at price $44.40 (far from synthetic base $110)
    live_map = {dates[d]: 44.40 + 0.15 * (d - 15) for d in range(15, 25)}
    aligned = _build_aligned_series(
        dates, live_map, default_base=110.0, drift_ann=0.085, amp=0.003, freq=0.09
    )
    assert aligned[15] == 44.40
    for k in range(1, len(aligned)):
        day_ret = (aligned[k] / aligned[k - 1]) - 1.0
        assert abs(day_ret) < 0.05, f"Splice discontinuity detected at idx {k}: {day_ret}"


def test_tc_759_07_genuine_daily_sharpe_and_dsr_without_fake_floor():
    """TC-759-07: Losing daily stream emits negative Sharpe and low DSR probability (no fake +0.1 floor)."""
    losing_port = [-0.004 if i % 2 == 0 else 0.001 for i in range(400)]
    losing_excess = [r - 0.04 / 252.0 for r in losing_port]
    sr_bad, dsr_bad = _compute_sharpe_and_dsr(losing_port, losing_excess, m_trials=24)
    assert sr_bad < 0.0
    assert 0.0 <= dsr_bad < 0.10


def test_tc_759_08_backtest_honors_params_monthly_curve_and_4_profiles():
    """TC-759-08: Backtest honors explicit overrides, emits >=35 monthly points, and returns 4 profiles."""
    bt_off = TooBusyEngine.run_backtest(
        horizon="5Y_RECENT",
        strategy_profile="PRISM_SHIELD_2X",
        profit_lock_mode="OFF",
        hysteresis_pct=30.0,
        use_live=False,
    )
    assert bt_off["profit_lock_mode"] == "OFF"
    assert len(bt_off["equity_curve"]) >= 35
    assert "-" in bt_off["equity_curve"][0]["year"]  # YYYY-MM resolution

    comp = bt_off["strategy_profile_comparison"]
    assert len(comp) == 4
    by_id = {r["strategy_profile"]: r for r in comp}
    assert by_id["PRISM_SHIELD_2X"]["min_hold_days"] == 0
    assert by_id["PRISM_SHIELD_2X"]["hysteresis_pct"] == 30.0  # honors explicit hysteresis_pct=30.0 override over 40.0 default
    assert "MULTI_ASSET_1X_CONSERVATIVE" in by_id
    assert by_id["MULTI_ASSET_1X_CONSERVATIVE"]["leverage"] == 1.0

    bt_ma = TooBusyEngine.run_backtest(
        horizon="5Y_RECENT",
        strategy_profile="MULTI_ASSET_1X_CONSERVATIVE",
        use_live=False,
    )
    assert bt_ma["strategy_profile"] == "MULTI_ASSET_1X_CONSERVATIVE"
    assert bt_ma["max_drawdown_pct"] < bt_ma["tqqq_bh_max_drawdown_pct"]


def test_tc_759_09_cross_border_duet_uses_3x_canada_leverage():
    """TC-759-09: Cross-border duet computes max_bull_lev from actual TQQQ.TO 3x vehicle (3.0x, not 2.0x)."""
    duet = TooBusyEngine.compute_cross_border_duet(
        usd_equity=5000.0, cad_equity=5000.0, regime={"features": _make_features()}, use_live=False
    )
    assert duet["blended_summary"]["effective_bull_leverage"] == "+3.00x"


def test_tc_759_10_multi_asset_api_endpoints_roundtrip(client: TestClient):
    """TC-759-10: Regime, Rebalance Ticket, and Backtest endpoints serve MULTI_ASSET_1X_CONSERVATIVE cleanly."""
    r1 = client.get("/api/too-busy/regime?strategy_profile=MULTI_ASSET_1X_CONSERVATIVE&market=US&use_live=False")
    assert r1.status_code == 200
    j1 = r1.json()
    assert j1["strategy_profile"] == "MULTI_ASSET_1X_CONSERVATIVE"
    assert j1["multi_asset"] is not None
    assert j1["vehicles"]["secondary_etf"] == "SPY"
    assert j1["vehicles"]["bond_etf"] == "TLT"

    r2 = client.post(
        "/api/too-busy/rebalance-ticket",
        json={
            "strategy_profile": "MULTI_ASSET_1X_CONSERVATIVE",
            "strategy_mode": "CORE_1X",
            "market": "US",
            "cash_balance": 10000.0,
            "current_long_shares": 0,
            "current_secondary_shares": 0,
            "current_gold_shares": 0,
            "current_bond_shares": 0,
            "current_cash_etf_shares": 0,
            "use_live": False,
        },
    )
    assert r2.status_code == 200
    assert r2.json()["total_equity"] == 10000.0

    r3 = client.get("/api/too-busy/backtest?horizon=5Y_RECENT&strategy_profile=MULTI_ASSET_1X_CONSERVATIVE&use_live=False")
    assert r3.status_code == 200
    assert len(r3.json()["strategy_profile_comparison"]) == 4
