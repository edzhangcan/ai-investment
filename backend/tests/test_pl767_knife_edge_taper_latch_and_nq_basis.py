"""
Hermetic verification suite for PL-767 (Epic 51, Issues #218-#222):
- Soft-Landing 50D SMA Knife-Edge Taper (±0.35% -> 20% buffer, zero 50%<->0% cliff)
- True breakdown exit below -0.35% & CORE_1X / S4 panic flush exemptions
- Waterfall conservation & live/backtest parity
- NQ=F vs cash ^NDX post-close basis fabrication guard
- LOC & beta-telemetry structural invariants
"""

from pathlib import Path
from unittest.mock import patch

from backend.engines.too_busy_engine import TooBusyEngine

ROOT = Path(__file__).resolve().parents[2]


def _dec30_knife_edge_features(**overrides):
    base = {
        "current_close": 27555.18,
        "previous_close": 27755.77,
        "day_change_pts": -200.59,
        "ema_10": 27480.0,
        "sma_20": 27093.05,
        "sma_50": 27545.64,
        "sma_200": 28347.01,
        "sma_250": 27716.63,
        "sma_50_slope_5d_pct": -0.72,
        "high_250d": 31224.5,
        "drawdown_250d_pct": -11.75,
        "prev_above_250": True,
        "prev_above_50": True,
        "is_above_250d": False,
        "is_above_200d": False,
        "is_above_50d": True,
        "ext_50_pct": 0.03,
        "ext_200_pct": -2.79,
        "ext_250_pct": -0.58,
        "roc_1_pct": -0.72,
        "roc_5_pct": 0.10,
        "roc_10_pct": 7.10,
        "roc_20_pct": 2.00,
        "roc_63_pct": -9.20,
        "roc_126_pct": -7.40,
        "d_roc_5_pct": -6.90,
        "z_bb_20": 0.70,
        "rsi_5": 48.83,
        "rsi_10": 53.82,
        "rvol_10_pct": 25.32,
        "vxn_level": 22.98,
        "vix_level": 16.86,
    }
    base.update(overrides)
    return base


def test_tc767_01_dec30_closing_window_replay_eliminates_50_to_0_cliff():
    """TC-767-01: Dec 30 15:56 (27559.39), 15:58 (27534.50), and 16:00 (27555.18) ALL hold 20% QQU.TO."""
    gold_off = {"symbol": "CGL.TO", "trend_on": False, "price": 26.39, "source": "OFFLINE_TEST"}
    ticks = [
        (27559.39, 0.05, True),   # 15:56 ET (+0.05%)
        (27534.50, -0.04, False), # 15:58 ET (-0.04% below 50D!)
        (27555.18, 0.03, True),   # 16:00 ET (+0.03% official close)
    ]
    for px, ext50, above50 in ticks:
        feat = _dec30_knife_edge_features(
            current_close=px,
            ext_50_pct=ext50,
            is_above_50d=above50,
        )
        res = TooBusyEngine.evaluate_from_features(
            feat,
            strategy_profile="PRISM_SHIELD_2X",
            market="CA",
            gold_trend_state=gold_off,
        )
        assert res["target_long_pct"] == 20.0
        assert res["regime_code"] == "KNIFE_EDGE_50D_TAPER"
        assert res["knife_edge_zone"]["is_active"] is True
        assert res["knife_edge_zone"]["taper_triggered"] is True


def test_tc767_02_true_breakdown_below_band_exits_to_zero_and_bypasses_hysteresis():
    """TC-767-02: Breakdown strictly below -0.35% exits to 0.0% BEAR_CASH_SHIELD and bypasses 40% hysteresis."""
    gold_off = {"symbol": "CGL.TO", "trend_on": False, "price": 26.39, "source": "OFFLINE_TEST"}
    feat = _dec30_knife_edge_features(
        current_close=27440.0,
        ext_50_pct=-0.38,
        is_above_50d=False,
    )
    res = TooBusyEngine.evaluate_from_features(
        feat,
        strategy_profile="PRISM_SHIELD_2X",
        market="CA",
        gold_trend_state=gold_off,
    )
    assert res["target_long_pct"] == 0.0
    assert res["regime_code"] == "BEAR_CASH_SHIELD"
    assert res["knife_edge_zone"]["taper_triggered"] is False

    res["live_etf_prices"] = {"QQU.TO": 31.53, "QQD.TO": 24.95, "CGL.TO": 26.39, "CBIL.TO": 50.11}
    res["rebalance_locked"] = False
    with patch.object(TooBusyEngine, "evaluate_live_regime", return_value=res):
        tkt = TooBusyEngine.compute_rebalance_ticket(
            strategy_profile="PRISM_SHIELD_2X",
            market="CA",
            account_type="TFSA",
            cash_balance=8000.0,
            current_long_shares=63, # ~20% QQU.TO
            current_cash_etf_shares=0,
            hysteresis_pct=40.0,
            use_live=False,
        )
    assert tkt["target_allocation"]["target_long_pct"] == 0.0
    assert tkt["rebalance_required"] is True
    assert tkt["exit_override_applied"] is True


def test_tc767_03_clean_rally_above_band_restores_full_vol20_target():
    """TC-767-03: Clean push above +0.35% exits knife-edge band and restores full 50% Vol20 target."""
    gold_off = {"symbol": "CGL.TO", "trend_on": False, "price": 26.39, "source": "OFFLINE_TEST"}
    feat = _dec30_knife_edge_features(
        current_close=27660.0,
        ext_50_pct=0.41,
        is_above_50d=True,
    )
    res = TooBusyEngine.evaluate_from_features(
        feat,
        strategy_profile="PRISM_SHIELD_2X",
        market="CA",
        gold_trend_state=gold_off,
    )
    assert res["target_long_pct"] == 50.0
    assert res["regime_code"] == "POST_250D_ROLLOVER_WATCH"
    assert res["knife_edge_zone"]["taper_triggered"] is False
    assert res["knife_edge_zone"]["is_active"] is False


def test_tc767_04_core_1x_and_panic_flush_exempt_from_taper():
    """TC-767-04: CORE_1X and S4 panic flush (RSI_5 < 18) remain strictly exempt from the Knife-Edge Taper."""
    feat = _dec30_knife_edge_features()
    res_1x = TooBusyEngine.evaluate_from_features(feat, strategy_mode="CORE_1X", market="US")
    assert res_1x["knife_edge_zone"]["taper_triggered"] is False
    assert res_1x["target_long_pct"] == 60.0

    panic_feat = _dec30_knife_edge_features(
        current_close=27480.0,
        ext_50_pct=-0.24,
        is_above_50d=False,
        rsi_5=15.0,
        rsi_10=22.0,
        roc_5_pct=-8.5,
        z_bb_20=-2.5,
    )
    res_panic = TooBusyEngine.evaluate_from_features(panic_feat, strategy_profile="PRISM_SHIELD_2X", market="CA")
    assert res_panic["knife_edge_zone"]["taper_triggered"] is False
    assert res_panic["target_long_pct"] == 30.0
    assert res_panic["regime_code"] == "CAPITULATION_FLUSH_BOUNCE"


def test_tc767_05_waterfall_conservation_during_knife_edge_taper():
    """TC-767-05: Decision waterfall obeys continuous step conservation when knife-edge taper fires."""
    gold_off = {"symbol": "CGL.TO", "trend_on": False, "price": 26.39, "source": "OFFLINE_TEST"}
    res = TooBusyEngine.evaluate_from_features(
        _dec30_knife_edge_features(),
        strategy_profile="PRISM_SHIELD_2X",
        market="CA",
        gold_trend_state=gold_off,
    )
    wf = res["decision_waterfall"]
    for idx in range(1, len(wf)):
        assert wf[idx]["before_pct"] == wf[idx - 1]["after_pct"]
    assert wf[-1]["after_pct"] == res["target_long_pct"] == 20.0
    assert round(res["target_long_pct"] + res["target_gold_pct"] + res["target_cash_pct"], 1) == 100.0
    stage4 = next(s for s in wf if s["id"] == "guards_overlay")
    assert stage4["active"] is True
    assert "Knife-Edge" in stage4["badge_en"]


def test_tc767_06_bilingual_guide_verdict_cites_hard_exit_line():
    """TC-767-06: Beginner Decision Guide emits AMBER verdict for KNIFE_EDGE_50D_TAPER with hard exit price."""
    res = TooBusyEngine.evaluate_from_features(
        _dec30_knife_edge_features(),
        strategy_profile="PRISM_SHIELD_2X",
        market="CA",
    )
    guide = TooBusyEngine.build_beginner_decision_guide(res)
    verdict = guide["action_verdict"]
    assert verdict["verdict_color"] == "AMBER"
    assert "KNIFE-EDGE" in verdict["headline_en"]
    assert "27,449" in verdict["headline_en"]
    assert "27,449" in verdict["headline_zh"]


def test_tc767_07_nq_basis_guard_never_divides_futures_by_cash_close():
    """TC-767-07: Missing NQ=F 5m reg_close_bars must NOT divide NQ=F 27,698 by cash ^NDX 27,555."""
    nq_chart = {
        "meta": {"regularMarketPrice": 27698.25},
        "timestamp": [],
        "indicators": {"quote": [{"close": []}]},
    }
    # Fresh TQQQ extended-hours bar (-0.06% vs $51.82 close)
    import datetime
    from zoneinfo import ZoneInfo

    ny = ZoneInfo("America/New_York")
    now_et = datetime.datetime(2026, 12, 30, 16, 5, tzinfo=ny)
    t_reg = int(datetime.datetime(2026, 12, 30, 15, 55, tzinfo=ny).timestamp())
    t_ext = int(datetime.datetime(2026, 12, 30, 16, 4, tzinfo=ny).timestamp())
    tqqq_chart = {
        "meta": {"regularMarketPrice": 51.82},
        "timestamp": [t_reg, t_ext],
        "indicators": {"quote": [{"close": [51.82, 51.79]}]},
    }

    def fake_chart(sym, qstr, timeout=4.0, force_refresh=False):
        if sym == "NQ=F":
            return nq_chart
        if sym == "TQQQ":
            return tqqq_chart
        return None

    with patch.object(TooBusyEngine, "_fetch_yahoo_chart_json", side_effect=fake_chart), \
         patch.object(TooBusyEngine, "fetch_live_price", return_value=20.0):
        TooBusyEngine.fetch_live_futures_gap.__func__  # ensure classmethod
        gap = TooBusyEngine.fetch_live_futures_gap(
            last_ndx_close=27555.18,
            use_live=True,
            force_refresh=True,
            features=_dec30_knife_edge_features(),
        )

    assert gap["nq_basis_unverified"] is True
    assert gap["futures_change_pct"] == 0.0
    assert gap["posture_code"] == "NEUTRAL_NOISE"
    assert abs(gap["implied_ndx_open"] - 27555.18) < 25.0


def test_tc767_08_nq_valid_reg_close_bars_uses_same_instrument_change():
    """TC-767-08: When NQ=F 5m regular-close bars exist, exact same-instrument % change is computed."""
    import datetime
    from zoneinfo import ZoneInfo

    ny = ZoneInfo("America/New_York")
    t_1555 = int(datetime.datetime(2026, 12, 30, 15, 55, tzinfo=ny).timestamp())
    t_1700 = int(datetime.datetime(2026, 12, 30, 17, 0, tzinfo=ny).timestamp())
    nq_chart = {
        "meta": {"regularMarketPrice": 27838.50},
        "timestamp": [t_1555, t_1700],
        "indicators": {"quote": [{"close": [27700.00, 27838.50]}]},
    }

    def fake_chart(sym, qstr, timeout=4.0, force_refresh=False):
        return nq_chart if sym == "NQ=F" else None

    with patch.object(TooBusyEngine, "_fetch_yahoo_chart_json", side_effect=fake_chart), \
         patch.object(TooBusyEngine, "fetch_live_price", return_value=20.0):
        gap = TooBusyEngine.fetch_live_futures_gap(
            last_ndx_close=27555.18,
            use_live=True,
            force_refresh=True,
            features=_dec30_knife_edge_features(),
        )

    assert gap["nq_basis_unverified"] is False
    assert gap["reference_close"] == 27700.00
    assert gap["futures_change_pct"] == 0.50


def test_tc767_09_offline_backtest_parity_runs_cleanly():
    """TC-767-09: 16Y offline backtest runs cleanly sharing _score_sub_strategies taper parity."""
    bt = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010",
        strategy_profile="PRISM_SHIELD_2X",
        use_live=False,
    )
    assert bt["realistic_net_cagr_pct"] is not None
    assert bt["max_drawdown_pct"] > 0.0
    assert len(bt["strategy_profile_comparison"]) == 4


def test_tc767_10_structural_loc_and_holdings_decoupling_invariants():
    """TC-767-10: Enforce <300 LOC on too_busy_engine.py, <450 LOC on TooBusyView.tsx, and display-only beta."""
    eng_lines = (ROOT / "backend" / "engines" / "too_busy_engine.py").read_text(encoding="utf-8").splitlines()
    view_lines = (ROOT / "frontend" / "src" / "components" / "TooBusyView.tsx").read_text(encoding="utf-8").splitlines()
    assert len(eng_lines) < 300
    assert len(view_lines) < 450
    tel = TooBusyEngine.compute_portfolio_beta_telemetry(
        holdings=[{"symbol": "NVDA", "shares_held": 100, "buy_in_price": 137.0}],
        target_long_pct=20.0,
        target_leverage=2.0,
        tactical_equity=10000.0,
        long_etf="QQU.TO",
        use_live=False,
    )
    assert tel is not None
    assert tel["display_only"] is True
    assert tel["modifies_qqu_sizing"] is False
