"""
Regression tests for CPI/Macro Stress Hardening, 5-State Trend Cross Breakdown
Classification, VIX/VIX3M Term-Structure Backwardation, Credit/Rate Stress,
Post-Close 16:00+ ET Pre-Market Anchor Rollover, and 3-10d Earnings Watch.
"""

from datetime import datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.too_busy_engine import TooBusyEngine


def _dec10_breakdown_features(**overrides):
    """Empirical Dec 10, 2026 ^NDX breakdown: 50D > 250D lagging, Price & 20D < 250D."""
    base = {
        "current_close": 25980.12,
        "previous_close": 26852.44,
        "day_change_pts": -872.32,
        "ema_10": 26727.96,
        "sma_20": 26863.45,
        "sma_50": 28389.80,
        "sma_250": 27616.59,
        "sma_50_slope_5d_pct": -1.34,
        "high_250d": 31227.00,
        "drawdown_250d_pct": -16.80,
        "prev_above_250": False,
        "ext_50_pct": -8.49,
        "ext_250_pct": -5.93,
        "roc_1_pct": -3.25,
        "roc_5_pct": -5.91,
        "roc_10_pct": -0.26,
        "roc_20_pct": -8.44,
        "d_roc_5_pct": -11.91,
        "z_bb_20": -1.23,
        "rsi_5": 30.54,
        "rsi_10": 38.62,
        "rvol_10_pct": 29.07,
        "vxn_level": 34.14,
        "vix_level": 26.23,
    }
    base.update(overrides)
    return base


def test_late_bull_breakdown_trend_cross_classification_and_guide_text():
    """Lagging 50D > 250D while Price & 20D < 250D must report LATE_BULL_BREAKDOWN, not intact Golden Cross."""
    res = TooBusyEngine.evaluate_from_features(
        _dec10_breakdown_features(), strategy_mode="TOO_BUSY_LONG_ONLY"
    )
    assert res["regime_code"] == "BEAR_CASH_SHIELD"
    assert res["target_long_pct"] == 0.0
    assert res["features"]["trend_cross_state"] == "LATE_BULL_BREAKDOWN"
    assert res["features"]["is_fast_death_cross"] is True
    assert "Late-Bull Breakdown" in res["features"]["trend_cross_label_en"]

    guide = TooBusyEngine.build_beginner_decision_guide(res)
    summary = guide["proposal_rationale"]["executive_summary_en"]
    assert "Late-Bull Breakdown" in summary
    assert "intact macro Golden Cross" not in summary
    assert "-16.8%" in summary
    # S7 must not erroneously claim 5D velocity is strongly positive when dROC_5 is -11.91%
    s7 = next(s for s in res["sub_strategies"] if s["id"] == "S7")
    assert "strongly positive" not in s7["why_status_en"]
    assert "Late-Bull Breakdown" in s7["telemetry"]


def test_below_50d_extreme_iv_stress_caps_dead_cat_rebound_but_exempts_core_and_flush():
    """Below 50D SMA with ^VXN >= 32 caps S3 dead-cat rebound to 20%, while exempting CORE_1X and S4 Panic Flush."""
    rebound_under_stress = _dec10_breakdown_features(
        d_roc_5_pct=1.2,
        rsi_10=40.0,
        rvol_10_pct=26.0,
        vxn_level=34.14,
        vix_level=26.23,
    )
    r_lev = TooBusyEngine.evaluate_from_features(
        rebound_under_stress, strategy_mode="TOO_BUSY_LONG_ONLY"
    )
    assert r_lev["target_long_pct"] == 20.0
    assert r_lev["risk_hardening"]["is_triggered"] is True
    assert r_lev["risk_hardening"]["vxn_stress_cap_triggered"] is True

    # CORE_1X stays unthrottled at 40%
    r_1x = TooBusyEngine.evaluate_from_features(
        rebound_under_stress, strategy_mode="CORE_1X"
    )
    assert r_1x["target_long_pct"] == 40.0
    assert r_1x["risk_hardening"]["vxn_stress_cap_triggered"] is False

    # S4 extreme panic flush (RSI_5 < 18) stays exempt at 50%
    panic_flush = _dec10_breakdown_features(
        rsi_5=15.0, rsi_10=22.0, d_roc_5_pct=-5.0, vxn_level=41.0, vix_level=34.0
    )
    r_flush = TooBusyEngine.evaluate_from_features(
        panic_flush, strategy_mode="TOO_BUSY_LONG_ONLY"
    )
    assert r_flush["target_long_pct"] == 50.0
    assert r_flush["risk_hardening"]["vxn_stress_cap_triggered"] is False


def test_premarket_vix_backwardation_credit_rate_stress_and_absolute_gap_guard():
    """VIX/VIX3M backwardation, 10Y>=4.75%, DXY>=105, HYG bleed & absolute TQQQ gap trigger stress penalties."""
    today = datetime(2026, 12, 10).date()
    stressed_quotes = {
        "NQ=F": {"change_pct": -0.8},
        "ES=F": {"change_pct": -0.7},
        "RTY=F": {"change_pct": -0.9},
        "^VXN": {"price": 29.0},
        "^VIX": {"price": 26.5, "change_pct": 8.0},
        "^VIX3M": {"price": 25.0, "change_pct": 5.0},
        "^TNX": {"price": 4.95, "change_pct": 0.2},
        "DX-Y.NYB": {"price": 105.6, "change_pct": 0.4},
        "JPY=X": {"change_pct": 0.1},
        "HYG": {"price": 75.9, "change_pct": -0.80},
        "BTC-USD": {"change_pct": -1.5},
    }
    temp = PreMarketEngine.compute_temperature(
        stressed_quotes,
        [{"change_pct": -0.3, "weight": 1.0}],
        [{"change_pct": -0.4, "weight": 1.0}],
        {"sweep_status": "INSIDE_ASIA_RANGE"},
        [],
        [],
        [],
        today,
    )
    f3 = next(f for f in temp["factors"] if f["key"] == "volatility_regime")
    f4 = next(f for f in temp["factors"] if f["key"] == "cross_asset_pulse")
    assert "BACKWARDATION" in f3["summary_en"]
    assert "4.95%" in f4["summary_en"]
    assert "HYG -0.80%" in f4["summary_en"]
    assert f4["score"] < 35.0

    # Absolute TQQQ >= 3.0% gap triggers STAND_DOWN even when high VXN dilutes gap_sigma below 0.85
    sd_gap = PreMarketEngine.evaluate_stand_down(
        {"NQ=F": {"change_pct": -1.1}, "^VXN": {"price": 29.0}, "^VIX": {"price": 22.0, "change_pct": 4.0}},
        {"gap_sigma": 0.48, "overnight_gap_pct": -3.26},
        [],
        [],
        today,
    )
    assert sd_gap["level"] == "STAND_DOWN"

    # VIX/VIX3M >= 1.05 backwardation triggers STAND_DOWN
    sd_back = PreMarketEngine.evaluate_stand_down(
        stressed_quotes,
        {"gap_sigma": 0.20, "overnight_gap_pct": -0.5},
        [],
        [],
        today,
    )
    assert sd_back["level"] == "STAND_DOWN"
    assert any("backwardation" in r.lower() for r in sd_back["reasons_en"])


def test_premarket_post_close_anchor_rollover_and_earnings_approaching():
    """After 16:00 ET, predict_asset_range anchors prior_close to TODAY's 16:00 close & uses live after-hours."""
    ny_tz = ZoneInfo("America/New_York")
    # Build synthetic 5m bars across Dec 9 and Dec 10 (morning PM, regular close 44.33, AH 43.92)
    def _ts(y, m, d, hh, mm):
        return int(datetime(y, m, d, hh, mm, tzinfo=ny_tz).astimezone(timezone.utc).timestamp())

    timestamps = [
        _ts(2026, 12, 9, 15, 55),
        _ts(2026, 12, 10, 8, 30),
        _ts(2026, 12, 10, 15, 55),
        _ts(2026, 12, 10, 17, 15),
    ]
    closes = [49.11, 47.51, 44.33, 43.92]
    fake_prepost = {
        "timestamp": timestamps,
        "indicators": {
            "quote": [{
                "open": closes,
                "high": [c + 0.1 for c in closes],
                "low": [c - 0.1 for c in closes],
                "close": closes,
                "volume": [1000, 1000, 5000, 800],
            }]
        },
    }
    fake_daily = {
        "meta": {"currency": "USD", "shortName": "Micron", "regularMarketPrice": 44.33},
        "indicators": {
            "quote": [{
                "close": [48.0] * 20 + [44.33],
                "high": [49.0] * 20 + [46.0],
                "low": [47.0] * 20 + [44.0],
            }]
        },
    }

    def _mock_chart(sym, qs, timeout=5.0, force_refresh=False):
        return fake_prepost if "interval=5m" in qs else fake_daily

    now_1730 = datetime(2026, 12, 10, 17, 30, tzinfo=ny_tz)
    with patch.object(PreMarketEngine, "_fetch_yahoo_chart", side_effect=_mock_chart), \
         patch.object(PreMarketEngine, "_fetch_next_earnings_date", return_value="2026-12-17"):
        res = PreMarketEngine.predict_asset_range(
            "MU", is_leveraged_index=False, vxn_price=34.14, use_live=True, now_override=now_1730
        )

    assert res["prior_close"] == 44.33
    assert res["after_hours_price"] == 43.92
    assert res["pre_market_price"] is None
    assert res["ref_price"] == 43.92
    assert res["ref_price_session"] == "AFTER_HOURS"
    assert res["days_to_earnings"] == 7
    assert res["status_flag"] == "EARNINGS_APPROACHING"


def test_five_state_trend_cross_classification_and_s6_s7_verdict_parity():
    """All 5 trend cross states classify accurately and S6/S7/verdict copy never contradicts breakdown or death cross."""
    assert TooBusyEngine.classify_trend_cross({
        "current_close": 28500, "sma_20": 28200, "sma_50": 28000, "sma_250": 27000, "sma_50_slope_5d_pct": 0.4,
    })["state"] == "GOLDEN_INTACT"

    assert TooBusyEngine.classify_trend_cross({
        "current_close": 26900, "sma_20": 27200, "sma_50": 27800, "sma_250": 27000, "sma_50_slope_5d_pct": 0.1,
    })["state"] == "GOLDEN_SHAKEOUT"

    assert TooBusyEngine.classify_trend_cross({
        "current_close": 25980, "sma_20": 26860, "sma_50": 28390, "sma_250": 27616, "sma_50_slope_5d_pct": -1.34,
    })["state"] == "LATE_BULL_BREAKDOWN"

    assert TooBusyEngine.classify_trend_cross({
        "current_close": 26800, "sma_20": 26500, "sma_50": 26200, "sma_250": 27500, "sma_50_slope_5d_pct": 0.2,
    })["state"] == "EARLY_RECOVERY"

    assert TooBusyEngine.classify_trend_cross({
        "current_close": 25000, "sma_20": 25500, "sma_50": 26200, "sma_250": 27500, "sma_50_slope_5d_pct": -0.8,
    })["state"] == "DEATH_CROSS"

    # Under LATE_BULL_BREAKDOWN rebound, S6 & verdict must reflect Late-Bull Breakdown rather than "Golden Cross ... is intact"
    rebound = _dec10_breakdown_features(d_roc_5_pct=1.2, rsi_10=40.0, rvol_10_pct=26.0, vxn_level=34.14, vix_level=26.23)
    res_reb = TooBusyEngine.evaluate_from_features(rebound, strategy_mode="TOO_BUSY_LONG_ONLY")
    guide_reb = TooBusyEngine.build_beginner_decision_guide(res_reb)
    assert "Late-Bull Breakdown" in guide_reb["action_verdict"]["why_plain_en"]
    assert "is intact" not in guide_reb["action_verdict"]["why_plain_en"]
    s6 = next(s for s in res_reb["sub_strategies"] if s["id"] == "S6")
    assert "Late-Bull Breakdown" in s6["why_status_en"]

    # Under confirmed DEATH_CROSS, S7 next_trigger must show <= rather than hardcoded >
    death = _dec10_breakdown_features(sma_50=26500.0, sma_250=27616.59, rsi_10=30.0)
    res_death = TooBusyEngine.evaluate_from_features(death, strategy_mode="TOO_BUSY_DUAL")
    s7_death = next(s for s in res_death["sub_strategies"] if s["id"] == "S7")
    assert "<= 250D" in s7_death["next_trigger_en"]
    assert "<= 250日" in s7_death["next_trigger_zh"]


def test_premarket_macro_squeeze_elevated_caution_ppi_and_no_ah_rollover():
    """Macro liquidity squeeze triggers ELEVATED_CAUTION, PPI matches high-risk regex, and no-AH rollover uses PRIOR_CLOSE."""
    from backend.engines.pre_market_engine import _HIGH_RISK_EVENT_PATTERN

    assert _HIGH_RISK_EVENT_PATTERN.search("US Core PPI m/m") is not None

    today = datetime(2026, 12, 10).date()
    squeeze_quotes = {
        "NQ=F": {"change_pct": -0.3},
        "^VXN": {"price": 22.0},
        "^VIX": {"price": 19.0, "change_pct": 2.0},
        "^VIX3M": {"price": 20.5, "change_pct": 1.0},
        "^TNX": {"price": 4.92, "change_pct": 0.4},
        "DX-Y.NYB": {"price": 105.4, "change_pct": 0.3},
        "HYG": {"price": 78.0, "change_pct": -0.2},
    }
    sd = PreMarketEngine.evaluate_stand_down(
        squeeze_quotes,
        {"gap_sigma": 0.2, "overnight_gap_pct": -0.4},
        [],
        [],
        today,
    )
    assert sd["level"] == "ELEVATED_CAUTION"
    assert any("Macro liquidity stress" in r for r in sd["reasons_en"])

    # Post-close rollover with zero after-hours bars (e.g. TSX ETF or right at 16:01 ET) anchors cleanly to PRIOR_CLOSE
    ny_tz = ZoneInfo("America/New_York")
    def _ts(y, m, d, hh, mm):
        return int(datetime(y, m, d, hh, mm, tzinfo=ny_tz).astimezone(timezone.utc).timestamp())

    fake_prepost_no_ah = {
        "timestamp": [_ts(2026, 12, 10, 15, 55)],
        "indicators": {"quote": [{"open": [50.0], "high": [50.2], "low": [49.8], "close": [50.10], "volume": [1000]}]},
    }
    fake_daily = {
        "meta": {"currency": "CAD", "shortName": "TQQQ.TO", "regularMarketPrice": 50.10},
        "indicators": {"quote": [{"close": [49.0] * 20 + [50.10], "high": [50.0] * 20 + [50.5], "low": [48.0] * 20 + [49.5]}]},
    }
    now_1630 = datetime(2026, 12, 10, 16, 30, tzinfo=ny_tz)
    with patch.object(
        PreMarketEngine,
        "_fetch_yahoo_chart",
        side_effect=lambda sym, qs, timeout=5.0, force_refresh=False: fake_prepost_no_ah if "interval=5m" in qs else fake_daily,
    ):
        res = PreMarketEngine.predict_asset_range(
            "TQQQ.TO", is_leveraged_index=True, vxn_price=24.0, use_live=True, now_override=now_1630
        )
    assert res["prior_close"] == 50.10
    assert res["ref_price"] == 50.10
    assert res["ref_price_session"] == "PRIOR_CLOSE"
    assert res["overnight_gap_pct"] == 0.0
