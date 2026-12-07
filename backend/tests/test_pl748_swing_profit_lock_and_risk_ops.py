"""
Automated Pytest Regression Matrix for PL-748 (Opt-In Leverage-Scaled T1/T2 Profit-Lock,
Display-Only 1.5-Sigma Daily Account Risk Warning & Calendar Fail-Safe Ops — Issues #143-#147):
  TC-748-01 .. TC-748-10
"""

from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.too_busy_engine import TooBusyEngine
from backend.main import app

client = TestClient(app)


def _bull_100_features(**overrides):
    """Healthy bull trend (above 50D & 250D SMAs, ROC_10 >= 1.5%) producing 100% target weight."""
    feat = {
        "current_close": 23500.0,
        "previous_close": 23400.0,
        "day_change_pts": 100.0,
        "ema_10": 23200.0,
        "sma_20": 23000.0,
        "sma_50": 22200.0,
        "sma_250": 20500.0,
        "prev_above_250": True,
        "ext_50_pct": 5.86,
        "ext_250_pct": 14.63,
        "roc_1_pct": 0.43,
        "roc_5_pct": 1.5,
        "roc_10_pct": 2.4,
        "roc_20_pct": 4.8,
        "d_roc_5_pct": 0.6,
        "z_bb_20": 1.1,
        "rsi_5": 60.0,
        "rsi_10": 58.0,
        "rvol_10_pct": 18.0,
        "vxn_level": 19.0,
        "vix_level": 14.5,
    }
    feat.update(overrides)
    return feat


def test_tc_748_01_profit_lock_off_preserves_exact_baseline():
    """TC-748-01: Default profit_lock_mode='OFF' preserves post-PL-747 weights and backtest curves identically."""
    feat = _bull_100_features()
    r_default = TooBusyEngine.evaluate_from_features(feat)
    r_off = TooBusyEngine.evaluate_from_features(
        feat,
        profit_lock_mode="OFF",
        profit_lock_state={"current_gain_pct": 50.0, "peak_gain_pct": 55.0, "t1_hit": True, "t2_hit": True},
    )
    assert r_default["target_long_pct"] == 100.0
    assert r_off["target_long_pct"] == 100.0
    assert r_off["profit_lock"]["mode"] == "OFF"
    assert r_off["profit_lock"]["stage"] == "OFF"
    assert r_off["profit_lock"]["is_triggered"] is False

    bt_off = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010", strategy_mode="TOO_BUSY_LONG_ONLY", use_live=False, profit_lock_mode="OFF"
    )
    assert bt_off["profit_lock_mode"] == "OFF"
    assert bt_off["profit_lock_comparison"][0]["profit_lock_mode"] == "OFF"
    assert bt_off["profit_lock_comparison"][0]["is_selected"] is True


def test_tc_748_02_balanced_3x_t1_and_t2_caps():
    """TC-748-02: BALANCED 3x (TQQQ) caps <=75% at T1 (+20%) with BE floor and <=55% at T2 (+40%) with +17% floor."""
    feat = _bull_100_features()
    r_standby = TooBusyEngine.evaluate_from_features(
        feat, profit_lock_mode="BALANCED", profit_lock_state={"current_gain_pct": 12.0, "peak_gain_pct": 12.0}
    )
    assert r_standby["target_long_pct"] == 100.0
    assert r_standby["profit_lock"]["stage"] == "STANDBY"
    assert r_standby["profit_lock"]["is_triggered"] is False

    r_t1 = TooBusyEngine.evaluate_from_features(
        feat, profit_lock_mode="BALANCED", profit_lock_state={"current_gain_pct": 21.0, "peak_gain_pct": 21.0}
    )
    assert r_t1["target_long_pct"] == 75.0
    assert r_t1["target_cash_pct"] == 25.0
    assert r_t1["profit_lock"]["stage"] == "T1_ACTIVE"
    assert r_t1["profit_lock"]["floor_stop_pct"] == 0.0
    assert r_t1["profit_lock"]["is_triggered"] is True

    r_t2 = TooBusyEngine.evaluate_from_features(
        feat, profit_lock_mode="BALANCED", profit_lock_state={"current_gain_pct": 42.0, "peak_gain_pct": 42.0}
    )
    assert r_t2["target_long_pct"] == 55.0
    assert r_t2["target_cash_pct"] == 45.0
    assert r_t2["profit_lock"]["stage"] == "T2_ACTIVE"
    assert r_t2["profit_lock"]["floor_stop_pct"] == 17.0
    assert r_t2["profit_lock"]["is_triggered"] is True


def test_tc_748_03_breakeven_and_t1_floor_ratchet_exit():
    """TC-748-03: Once T1/T2 reached, slipping below 0% (T1) or +17% (T2) exits cleanly to 0% (SGOV)."""
    feat = _bull_100_features()
    r_be = TooBusyEngine.evaluate_from_features(
        feat,
        profit_lock_mode="BALANCED",
        profit_lock_state={"current_gain_pct": -1.5, "peak_gain_pct": 23.0, "t1_hit": True, "t2_hit": False},
    )
    assert r_be["target_long_pct"] == 0.0
    assert r_be["target_cash_pct"] == 100.0
    assert r_be["profit_lock"]["stage"] == "FLOOR_STOP_TRIGGERED"
    assert r_be["profit_lock"]["floor_stop_pct"] == 0.0
    assert r_be["profit_lock"]["is_triggered"] is True

    r_t2_floor = TooBusyEngine.evaluate_from_features(
        feat,
        profit_lock_mode="BALANCED",
        profit_lock_state={"current_gain_pct": 14.0, "peak_gain_pct": 44.0, "t1_hit": True, "t2_hit": True},
    )
    assert r_t2_floor["target_long_pct"] == 0.0
    assert r_t2_floor["target_cash_pct"] == 100.0
    assert r_t2_floor["profit_lock"]["stage"] == "FLOOR_STOP_TRIGGERED"
    assert r_t2_floor["profit_lock"]["floor_stop_pct"] == 17.0


def test_tc_748_04_leverage_auto_scaling_1x_2x_3x():
    """TC-748-04: Thresholds scale automatically to 1x (+10%/+20%) and 2x (+15%/+30%) modes."""
    feat = _bull_100_features()
    r_1x = TooBusyEngine.evaluate_from_features(
        feat,
        strategy_mode="CORE_1X",
        profit_lock_mode="BALANCED",
        profit_lock_state={"current_gain_pct": 11.0, "peak_gain_pct": 11.0},
    )
    assert r_1x["profit_lock"]["leverage_tier"] == 1.0
    assert r_1x["profit_lock"]["t1_trigger_pct"] == 10.0
    assert r_1x["profit_lock"]["t2_trigger_pct"] == 20.0
    assert r_1x["profit_lock"]["stage"] == "T1_ACTIVE"
    assert r_1x["target_long_pct"] == 75.0

    r_2x = TooBusyEngine.evaluate_from_features(
        feat,
        strategy_mode="TOO_BUSY_LONG_ONLY",
        profit_lock_mode="BALANCED",
        profit_lock_state={"leverage": 2.0, "current_gain_pct": 16.0, "peak_gain_pct": 16.0},
    )
    assert r_2x["profit_lock"]["leverage_tier"] == 2.0
    assert r_2x["profit_lock"]["t1_trigger_pct"] == 15.0
    assert r_2x["profit_lock"]["t2_trigger_pct"] == 30.0
    assert r_2x["profit_lock"]["stage"] == "T1_ACTIVE"


def test_tc_748_05_rebalance_ticket_user_avg_entry_anchor():
    """TC-748-05: Supplying avg_long_entry_price computes real unrealized gain & triggers USER_AVG_ENTRY lock."""
    mock_reg = TooBusyEngine.evaluate_from_features(_bull_100_features(), profit_lock_mode="BALANCED")
    mock_reg["live_etf_prices"] = {"TQQQ": 72.0, "SGOV": 100.0, "SQQQ": 25.0}
    mock_reg["as_of_date"] = "2026-12-04"
    with patch.object(TooBusyEngine, "evaluate_live_regime", return_value=mock_reg):
        tkt = TooBusyEngine.compute_rebalance_ticket(
            strategy_mode="TOO_BUSY_LONG_ONLY",
            profit_lock_mode="BALANCED",
            current_long_shares=100,
            current_cash_etf_shares=0,
            cash_balance=0.0,
            avg_long_entry_price=50.0,  # +44.0% gain >= +40% T2 trigger
            use_live=False,
        )
    assert tkt["profit_lock"]["anchor_source"] == "USER_AVG_ENTRY"
    assert tkt["profit_lock"]["stage"] == "T2_ACTIVE"
    assert tkt["profit_lock"]["current_gain_pct"] == 44.0
    assert tkt["target_allocation"]["target_long_pct"] == 55.0


def test_tc_748_06_display_only_1_5sigma_risk_warning_no_weight_mutation():
    """TC-748-06: High RVol_10 fires HIGH_RISK 1.5-sigma warning with $ risk while NEVER mutating weight."""
    w_warn = TooBusyEngine._compute_daily_risk_warning(
        target_long_pct=60.0,
        rvol_10_pct=50.0,
        leverage=3.0,
        total_equity=10000.0,
        long_etf="TQQQ",
    )
    assert w_warn["display_only"] is True
    assert w_warn["level"] == "HIGH_RISK"
    assert w_warn["is_triggered"] is True
    assert 8.0 <= w_warn["projected_1_5sigma_account_risk_pct"] <= 9.0
    assert 800.0 <= w_warn["projected_1_5sigma_dollar_risk"] <= 900.0

    # Above 50D healthy bull with RVol_10=38%: weight MUST remain 100% even though HIGH_RISK fires
    hi_vol_bull = _bull_100_features(rvol_10_pct=38.0)
    res = TooBusyEngine.evaluate_from_features(hi_vol_bull, strategy_mode="TOO_BUSY_LONG_ONLY")
    assert res["target_long_pct"] == 100.0
    assert res["daily_risk_warning"]["level"] == "HIGH_RISK"


def test_tc_748_07_backtest_expectancy_kpis_and_profit_lock_comparison():
    """TC-748-07: Backtest emits payoff_ratio/profit_factor/worst_5d_return_pct and 3-row profit_lock_comparison."""
    bt = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010", strategy_mode="TOO_BUSY_LONG_ONLY", use_live=False, profit_lock_mode="OFF"
    )
    assert bt["swing_count"] > 0
    assert bt["win_rate_pct"] > 0.0
    assert bt["payoff_ratio"] > 0.0
    assert bt["profit_factor"] > 1.0
    assert bt["worst_5d_return_pct"] < 0.0
    comp = bt["profit_lock_comparison"]
    assert [row["profit_lock_mode"] for row in comp] == ["OFF", "BALANCED", "CONSERVATIVE"]
    # BALANCED reduces peak MaxDD vs OFF baseline on historical data
    assert comp[1]["max_drawdown_pct"] <= comp[0]["max_drawdown_pct"]


def test_tc_748_08_calendar_static_fallback_protects_fomc_eve_during_outage():
    """TC-748-08: When ForexFactory fails on 2026-12-08 (FOMC eve), static fallback still caps fragile setup <=20%."""
    ny_tz = ZoneInfo("America/New_York")
    fomc_eve = datetime(2026, 12, 8, 15, 50, tzinfo=ny_tz)
    with patch("backend.engines.pre_market_engine.fetch_json_resilient", return_value=None):
        cal, src = PreMarketEngine.fetch_economic_calendar(use_live=True, force_refresh=True, now_override=fomc_eve)
        ev_info = PreMarketEngine.get_next_session_macro_events(now_et=fomc_eve, use_live=True, force_refresh=True)
    assert src == "STATIC_FALLBACK"
    assert len(cal) >= 1
    assert ev_info["target_date_et"] == "2026-12-09"
    assert ev_info["calendar_verified"] is False
    assert len(ev_info["high_risk_events"]) >= 1

    fragile_fomc_eve = _bull_100_features(
        current_close=27610.0,
        sma_50=28700.0,
        sma_250=27500.0,
        prev_above_250=True,
        ext_50_pct=-3.8,
        rvol_10_pct=45.0,
        next_session_date_et=ev_info["target_date_et"],
        next_session_high_risk_events=ev_info["high_risk_events"],
        calendar_source=ev_info["calendar_source"],
        calendar_verified=ev_info["calendar_verified"],
    )
    reg = TooBusyEngine.evaluate_from_features(fragile_fomc_eve, event_guardrail_enabled=True)
    assert reg["target_long_pct"] == 20.0
    assert reg["event_guardrail"]["status"] == "BINARY_EVENT_CAP_ACTIVE"
    assert reg["event_guardrail"]["calendar_verified"] is False


def test_tc_748_09_unverified_calendar_never_silent_clear():
    """TC-748-09: Empty/offline calendar on non-Tier-1 day marks status=UNVERIFIED_CALENDAR (never CLEAR)."""
    quiet_res = TooBusyEngine.evaluate_from_features(
        _bull_100_features(
            next_session_high_risk_events=[],
            calendar_source="UNAVAILABLE",
            calendar_verified=False,
        ),
        event_guardrail_enabled=True,
    )
    assert quiet_res["target_long_pct"] == 100.0
    assert quiet_res["event_guardrail"]["is_triggered"] is False
    assert quiet_res["event_guardrail"]["status"] == "UNVERIFIED_CALENDAR"
    assert quiet_res["event_guardrail"]["calendar_verified"] is False


def test_tc_748_10_mental_reset_and_rest_endpoints():
    """TC-748-10: Post-loss mental reset fires on roc_1_pct <= -3% and REST endpoints return 200 no-store."""
    shock = TooBusyEngine.evaluate_from_features(_bull_100_features(roc_1_pct=-3.6, roc_5_pct=-4.2))
    assert shock["mental_reset"]["is_triggered"] is True
    assert shock["mental_reset"]["severity"] == "COOLDOWN"

    calm = TooBusyEngine.evaluate_from_features(_bull_100_features(roc_1_pct=-0.4, roc_5_pct=1.2))
    assert calm["mental_reset"]["is_triggered"] is False
    assert calm["mental_reset"]["severity"] == "CLEAR"

    r1 = client.get("/api/too-busy/regime?strategy_mode=TOO_BUSY_LONG_ONLY&profit_lock_mode=BALANCED&use_live=false")
    assert r1.status_code == 200
    assert r1.headers.get("cache-control") == "no-store"
    b1 = r1.json()
    assert b1["profit_lock"]["mode"] == "BALANCED"
    assert "daily_risk_warning" in b1
    assert "mental_reset" in b1

    r2 = client.post(
        "/api/too-busy/rebalance-ticket",
        json={
            "strategy_mode": "TOO_BUSY_LONG_ONLY",
            "profit_lock_mode": "BALANCED",
            "avg_long_entry_price": 45.0,
            "current_long_shares": 50,
            "use_live": False,
        },
    )
    assert r2.status_code == 200
    assert r2.headers.get("cache-control") == "no-store"
    b2 = r2.json()
    assert "daily_risk_warning" in b2
    assert "profit_lock" in b2

    r3 = client.get("/api/too-busy/backtest?horizon=16Y_POST_2010&strategy_mode=TOO_BUSY_LONG_ONLY&profit_lock_mode=BALANCED&use_live=false")
    assert r3.status_code == 200
    b3 = r3.json()
    assert b3["profit_lock_mode"] == "BALANCED"
    assert len(b3["profit_lock_comparison"]) == 3
    assert b3["payoff_ratio"] > 0

    r4 = client.get("/api/pre-market/briefing?market=US&use_live=false")
    assert r4.status_code == 200
    assert "calendar_verified" in r4.json()
