"""PL-761 (Epic 47): Phase 0-2 Spec Parity Closure Tests (TC-761-01 through TC-761-08)."""

from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlalchemy.pool import StaticPool

from backend.database import get_session
from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.pre_market.sweeps import _compute_volume_profile
from backend.engines.too_busy.backtest import _simulate_multi_asset_backtest_series
from backend.engines.too_busy_engine import TooBusyEngine
from backend.engines.too_busy_guide import build_sub_strategy_cards
from backend.main import app
from backend.models.db_models import TradeExecutionLogDB


def _create_isolated_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    def _override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = _override_session
    return TestClient(app), engine


def test_tc_761_01_nq_overnight_pct_and_zero_vol_vwap_exclusion():
    """TC-761-01: Zero-volume bars are excluded from VWAP/POC and NQ overnight % feeds Temp/StandDown."""
    bars = [
        {"high": 19005.0, "low": 18995.0, "close": 19000.0, "volume": 0.0},
        {"high": 21005.0, "low": 20995.0, "close": 21000.0, "volume": 500.0},
        {"high": 21002.0, "low": 20998.0, "close": 21000.0, "volume": 500.0},
    ]
    vp = _compute_volume_profile(bars, num_bins=24)
    assert vp["vwap_5d"] == 21000.0
    assert 20995.0 <= vp["poc"] <= 21005.0

    # Verify _parse_intraday_bars preserves volume=0 and slice_nq_sessions_and_profile computes overnight_change_pct
    ny_tz = ZoneInfo("America/New_York")
    ref_dt = datetime(2026, 12, 14, 9, 15, tzinfo=ny_tz)
    fake_chart = {
        "timestamp": [
            int(datetime(2026, 12, 13, 15, 45, tzinfo=ny_tz).timestamp()),
            int(datetime(2026, 12, 13, 20, 0, tzinfo=ny_tz).timestamp()),
            int(datetime(2026, 12, 14, 9, 0, tzinfo=ny_tz).timestamp()),
        ],
        "indicators": {
            "quote": [
                {
                    "open": [19980.0, 20100.0, 20300.0],
                    "high": [20010.0, 20200.0, 20450.0],
                    "low": [19970.0, 20050.0, 20250.0],
                    "close": [20000.0, 20150.0, 20400.0],
                    "volume": [500.0, 100.0, 0.0],
                }
            ]
        },
    }
    parsed = PreMarketEngine._parse_intraday_bars(fake_chart)
    assert len(parsed) == 3
    assert parsed[2]["volume"] == 0.0
    sess = PreMarketEngine.slice_nq_sessions_and_profile(parsed, ref_now_et=ref_dt)
    assert sess["prior_cash_close"] == 20000.0
    assert sess["current_nq"] == 20400.0
    assert sess["overnight_change_pct"] == 2.0

    # Consume overnight_change_pct even if futures_quotes["NQ=F"]["change_pct"] is 0.0
    nq_sess_down = {"sweep_status": "INSIDE_ASIA_RANGE", "overnight_change_pct": -3.5}
    futures_stale = {
        "NQ=F": {"change_pct": 0.0, "is_live": True},
        "ES=F": {"change_pct": 0.0, "is_live": True},
        "RTY=F": {"change_pct": 0.0, "is_live": True},
        "^VXN": {"price": 20.0, "is_live": True},
        "^VIX": {"price": 16.0, "change_pct": 0.0},
        "^VIX3M": {"price": 18.0},
    }
    temp_flat = PreMarketEngine.compute_temperature(
        futures_quotes=futures_stale,
        asia_indices=[],
        europe_indices=[],
        nq_sessions={"sweep_status": "INSIDE_ASIA_RANGE", "overnight_change_pct": 0.0},
        calendar_events=[],
        holdings_ranges=[],
        overnight_news=[],
        today_date=date(2026, 12, 14),
        calendar_source="DETERMINISTIC_OFFLINE",
    )
    temp_down = PreMarketEngine.compute_temperature(
        futures_quotes=futures_stale,
        asia_indices=[],
        europe_indices=[],
        nq_sessions=nq_sess_down,
        calendar_events=[],
        holdings_ranges=[],
        overnight_news=[],
        today_date=date(2026, 12, 14),
        calendar_source="DETERMINISTIC_OFFLINE",
    )
    assert temp_down["factors"][0]["score"] < temp_flat["factors"][0]["score"]

    sd = PreMarketEngine.evaluate_stand_down(
        futures_quotes=futures_stale,
        tqqq_range={"symbol": "QLD", "overnight_gap_pct": 0.0, "gap_sigma": 0.0},
        calendar_events=[],
        holdings_ranges=[],
        today_date=date(2026, 12, 14),
        leverage=2.0,
        calendar_source="FOREXFACTORY_LIVE",
        nq_sessions=nq_sess_down,
    )
    assert sd["level"] == "STAND_DOWN"


def test_tc_761_02_premarket_defaults_and_strategy_aware_capture():
    """TC-761-02: eod_regime_hint fixes profit_lock_mode=OFF and scorecard capture respects strategy_profile."""
    brief = PreMarketEngine.generate_pre_market_briefing(
        market="US", lang="en", strategy_profile="PRISM_SHIELD_2X", use_live=False
    )
    hint = brief["eod_regime_hint"]
    assert hint is not None
    assert hint["profit_lock_mode"] == "OFF"
    assert hint["vol_throttle_mode"] == "OFF"

    client, engine = _create_isolated_client()
    try:
        res = client.post("/api/pre-market/scorecard/capture?market=US&strategy_profile=CORE_1X_DEFENSIVE&use_live=false")
        assert res.status_code == 200
        rows = res.json()["scorecard"]["snapshots"]
        captured_syms = {r["symbol"] for r in rows}
        assert "QQQ" in captured_syms
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_tc_761_03_irx_rate_map_and_dynamic_audit_disclosures():
    """TC-761-03: Daily ^IRX rate overrides static calendar-year buckets and disclosures vary by profile."""
    res_1x = TooBusyEngine.run_backtest(
        strategy_profile="CORE_1X_DEFENSIVE", horizon="5Y_RECENT", use_live=False
    )
    assert "0x swap financing (unleveraged)" in res_1x["audit_disclosure_en"]
    assert "0.20%" in res_1x["audit_disclosure_en"]

    res_2x = TooBusyEngine.run_backtest(
        strategy_profile="PRISM_SHIELD_2X", horizon="5Y_RECENT", use_live=False
    )
    assert "2x Strategy Backtest Audit" in res_2x["audit_disclosure_en"]
    assert "1x historical ^IRX" in res_2x["audit_disclosure_en"]

    res_multi = TooBusyEngine.run_backtest(
        strategy_profile="MULTI_ASSET_1X_CONSERVATIVE", horizon="5Y_RECENT", use_live=False
    )
    assert "Cross-Asset 1x Strategy Audit" in res_multi["audit_disclosure_en"]
    assert "Weekly (W-FRI)" in res_multi["audit_disclosure_en"]

    # Check ^IRX live daily map alters financing cost vs identical-bars baseline
    from unittest.mock import patch
    dates = [(date(2022, 1, 3) + timedelta(days=k)).isoformat() for k in range(380)]
    bars = [(d, 100.0 * (1.0012 ** k)) for k, d in enumerate(dates)]

    def _mock_vol_hi(sym: str, use_live: bool = True, force_refresh: bool = False):
        if sym == "^IRX":
            return {d: 9.5 for d in dates}
        return {}

    def _mock_vol_lo(sym: str, use_live: bool = True, force_refresh: bool = False):
        if sym == "^IRX":
            return {d: 0.5 for d in dates}
        return {}

    with patch.object(TooBusyEngine, "get_ndx_daily_bars", return_value=bars), \
         patch.object(TooBusyEngine, "get_vol_daily_map", side_effect=_mock_vol_hi):
        res_hi_irx = TooBusyEngine.run_backtest(
            strategy_profile="PRISM_SHIELD_2X", horizon="5Y_RECENT", use_live=True
        )
    with patch.object(TooBusyEngine, "get_ndx_daily_bars", return_value=bars), \
         patch.object(TooBusyEngine, "get_vol_daily_map", side_effect=_mock_vol_lo):
        res_lo_irx = TooBusyEngine.run_backtest(
            strategy_profile="PRISM_SHIELD_2X", horizon="5Y_RECENT", use_live=True
        )
    assert res_hi_irx["realistic_net_cagr_pct"] < res_lo_irx["realistic_net_cagr_pct"]


def test_tc_761_04_cad_fx_isolation_for_cad_sleeves():
    """TC-761-04: CAD FX shock must NOT alter CAD-hedged CGL.TO/CBIL.TO defensive returns."""
    # Craft 2-day records where equity = 0% (w_l == 0) and gold + cash hold 100%
    day_features = {
        "date_str": "2024-06-03",
        "current_close": 80.0,
        "prev_above_250": False,
        "ema_10": 85.0,
        "sma_20": 90.0,
        "sma_50": 95.0,
        "sma_50_slope_5d_pct": -0.5,
        "sma_250": 100.0,
        "ext_50_pct": -15.0,
        "ext_250_pct": -20.0,
        "roc_1_pct": -0.5,
        "roc_5_pct": -2.0,
        "roc_10_pct": -4.0,
        "roc_20_pct": -6.0,
        "d_roc_5_pct": -1.0,
        "z_bb_20": -1.2,
        "rsi_5": 45.0,
        "rsi_10": 45.0,
        "rvol_10_pct": 18.0,
        "rvol_20_pct": 18.0,
        "vxn_level": 20.0,
        "vix_level": 18.0,
    }
    day_records = [(2024, -0.01, 0.04, 0.04 / 252.0, day_features) for _ in range(130)]
    aux_records = [(0.01, True, 0.05) for _ in range(130)]  # Huge +5%/day USD/CAD shock

    sim_usd = TooBusyEngine._simulate_backtest_series(
        day_records,
        "TOO_BUSY_LONG_ONLY",
        hyst=0.10,
        initial_capital=10000.0,
        leverage_override=2.0,
        gold_idle_cap_pct=40.0,
        cad_unhedged=False,
        aux_records=aux_records,
    )
    sim_cad = TooBusyEngine._simulate_backtest_series(
        day_records,
        "TOO_BUSY_LONG_ONLY",
        hyst=0.10,
        initial_capital=10000.0,
        leverage_override=2.0,
        gold_idle_cap_pct=40.0,
        cad_unhedged=True,
        aux_records=aux_records,
    )
    assert sim_cad["avg_equity_pct"] == 0.0
    assert sim_cad["final_value_realistic"] == pytest.approx(sim_usd["final_value_realistic"], rel=1e-9)

    # Confirm USD equity sleeve DOES pick up FX shock when invested
    bull_features = dict(day_features, current_close=120.0, prev_above_250=True, sma_20=115.0, sma_50=110.0, sma_50_slope_5d_pct=0.5)
    bull_records = [(2024, 0.002, 0.04, 0.04 / 252.0, bull_features) for _ in range(130)]
    sim_bull_usd = TooBusyEngine._simulate_backtest_series(
        bull_records, "TOO_BUSY_LONG_ONLY", hyst=0.10, initial_capital=10000.0,
        leverage_override=2.0, gold_idle_cap_pct=40.0, cad_unhedged=False, aux_records=aux_records,
    )
    sim_bull_cad = TooBusyEngine._simulate_backtest_series(
        bull_records, "TOO_BUSY_LONG_ONLY", hyst=0.10, initial_capital=10000.0,
        leverage_override=2.0, gold_idle_cap_pct=40.0, cad_unhedged=True, aux_records=aux_records,
    )
    assert sim_bull_cad["final_value_realistic"] > sim_bull_usd["final_value_realistic"]


def test_tc_761_05_multi_asset_weekly_cadence_and_crash_override():
    """TC-761-05: Multi-Asset 1x holds intra-week positions until Friday W-FRI unless crash override trips."""
    # Build 280 weekday-aligned dates starting on a Monday
    start = date(2024, 1, 1)  # Monday
    dates = []
    cur = start
    while len(dates) < 280:
        if cur.weekday() < 5:
            dates.append(cur.isoformat())
        cur += timedelta(days=1)

    n = len(dates)
    ndx = [100.0 + k * 0.25 for k in range(n)]
    spy = [100.0 + k * 0.20 for k in range(n)]
    gld = [100.0 + k * 0.05 for k in range(n)]
    tlt = [100.0 - k * 0.01 for k in range(n)]
    cad = [1.35] * n
    vix = [15.0] * n
    vix3m = [17.0] * n

    # Steady bull: W-FRI gating keeps turnover very low
    sim_steady = _simulate_multi_asset_backtest_series(
        TooBusyEngine, dates, ndx, spy, gld, tlt, cad, vix, vix3m,
        start_year=2024, initial_capital=10000.0, hyst=0.05, min_hold_days=0,
    )
    # Trigger VIX/VIX3M >= 1.02 crash override on a non-Friday mid-week bar (index 262 = Wednesday)
    vix_shock = list(vix)
    vix_shock[261] = 25.0  # > 17.0 * 1.02
    sim_crash = _simulate_multi_asset_backtest_series(
        TooBusyEngine, dates, ndx, spy, gld, tlt, cad, vix_shock, vix3m,
        start_year=2024, initial_capital=10000.0, hyst=0.05, min_hold_days=0,
    )
    assert sim_crash["trades_per_year"] > sim_steady["trades_per_year"]
    assert sim_crash["avg_equity_pct"] < sim_steady["avg_equity_pct"]


def test_tc_761_06_decoupled_gold_cadence_prevents_midmonth_churn():
    """TC-761-06: gold_monthly_only prevents intra-month gold churn when equity doesn't shift >=15%."""
    base_feat = {
        "current_close": 80.0, "prev_above_250": False, "ema_10": 85.0, "sma_20": 90.0,
        "sma_50": 95.0, "sma_50_slope_5d_pct": -0.5, "sma_250": 100.0, "ext_50_pct": -15.0,
        "ext_250_pct": -20.0, "roc_1_pct": 0.0, "roc_5_pct": -1.0, "roc_10_pct": -2.0,
        "roc_20_pct": -3.0, "d_roc_5_pct": -0.5, "z_bb_20": -1.0, "rsi_5": 45.0,
        "rsi_10": 45.0, "rvol_10_pct": 18.0, "rvol_20_pct": 18.0,
    }
    # 130 days all in same month YYYY-MM with gold signal oscillating daily
    day_records = [(2024, 0.0, 0.04, 0.04 / 252.0, dict(base_feat, date_str=f"2024-06-{(k % 20) + 1:02d}" if k < 20 else "2024-06-28")) for k in range(130)]
    aux_osc = [(0.0, (k % 2 == 0), 0.0) for k in range(130)]

    sim_daily_gold = TooBusyEngine._simulate_backtest_series(
        day_records, "TOO_BUSY_LONG_ONLY", hyst=0.10, initial_capital=10000.0,
        leverage_override=2.0, gold_idle_cap_pct=40.0, aux_records=aux_osc, gold_monthly_only=False,
    )
    sim_monthly_gold = TooBusyEngine._simulate_backtest_series(
        day_records, "TOO_BUSY_LONG_ONLY", hyst=0.10, initial_capital=10000.0,
        leverage_override=2.0, gold_idle_cap_pct=40.0, aux_records=aux_osc, gold_monthly_only=True,
    )
    assert sim_monthly_gold["trades_per_year"] < sim_daily_gold["trades_per_year"]


def test_tc_761_07_router_hydrates_days_since_last_entry_from_ledger():
    """TC-761-07: POST /rebalance-ticket & /daily-advice auto-hydrate days_since_last_entry from TradeExecutionLogDB."""
    client, engine = _create_isolated_client()
    try:
        today_et = datetime.now(ZoneInfo("America/New_York")).date()
        buy_date = (today_et - timedelta(days=3)).isoformat()
        with Session(engine) as session:
            session.add(
                TradeExecutionLogDB(
                    trade_date=buy_date,
                    account_bucket="TFSA_SELF",
                    symbol="QLD",
                    action="BUY",
                    shares=10.0,
                    fill_price=95.0,
                    currency="USD",
                    strategy_profile="PRISM_SHIELD_2X",
                )
            )
            session.commit()

        payload = {
            "strategy_profile": "PRISM_SHIELD_2X",
            "strategy_mode": "TOO_BUSY_LONG_ONLY",
            "market": "US",
            "account_type": "ROTH_IRA",
            "cash_balance": 2000.0,
            "current_long_shares": 10,
            "current_cash_etf_shares": 20,
            "min_hold_days": 10,
            "use_live": False,
        }
        r_ticket = client.post("/api/too-busy/rebalance-ticket", json=payload)
        assert r_ticket.status_code == 200
        assert r_ticket.json()["days_since_last_entry"] == 3
        assert r_ticket.json()["entry_hold_blocked"] is True

        r_advice = client.post("/api/too-busy/daily-advice", json=payload)
        assert r_advice.status_code == 200
        assert r_advice.json()["days_since_last_entry"] == 3
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_tc_761_08_s3_blocked_breakdown_card_and_ui_parity():
    """TC-761-08: S3 breakdown block emits BLOCKED_BREAKDOWN and stale strings / UI badges are aligned."""
    features = {
        "current_close": 19500.0, "sma_20": 19800.0, "sma_50": 20500.0, "sma_250": 20000.0,
        "ext_50_pct": -4.88, "ext_250_pct": -2.5, "roc_5_pct": -1.2, "roc_10_pct": -2.5,
        "roc_20_pct": -4.0, "d_roc_5_pct": 0.4, "z_bb_20": -1.1, "rsi_5": 38.0, "rsi_10": 41.0,
        "ema_10": 19700.0, "rvol_10_pct": 22.0, "trend_cross_state": "LATE_BULL_BREAKDOWN",
    }
    scores = {
        "s1_state": "STANDBY", "s1_weight": 0.0,
        "s2_state": "STANDBY", "s2_weight": 0.0,
        "s3_state": "STANDBY", "s3_weight": 0.0, "s3_breakdown_blocked": True,
        "s4_state": "STANDBY", "s4_weight": 0.0,
        "s5_state": "STANDBY", "s5_cap_pct": None, "s5_effect": "No Trim",
        "s6_weight": 0.0, "s7_weight": 0.0, "would_allocate_short_pct": 0.0,
        "target_long_pct": 0.0, "target_short_pct": 0.0, "target_cash_pct": 100.0,
    }
    vehicles = {"long_etf": "QLD", "short_etf": "QID", "cash_etf": "SGOV", "leverage": 2.0}
    cards = build_sub_strategy_cards(features, scores, vehicles, "TOO_BUSY_LONG_ONLY")
    s3 = next(c for c in cards if c["id"] == "S3")
    assert s3["status"] == "BLOCKED_BREAKDOWN"
    assert s3["tag_tone"] == "AMBER"
    assert s3["tag_label_en"] == "BLOCKED (LATE-BULL BREAKDOWN)"

    root = Path(__file__).resolve().parents[2]
    guide_src = (root / "backend/engines/too_busy_guide.py").read_text(encoding="utf-8")
    assert "Friday's +40%" not in guide_src
    assert "上周五的 +40%" not in guide_src

    macro_src = (root / "frontend/src/components/MacroDashboard.tsx").read_text(encoding="utf-8")
    assert "STATIC POLICY BENCHMARK" in macro_src

    range_tbl_src = (root / "frontend/src/components/pre-market/PreMarketRangeTable.tsx").read_text(encoding="utf-8")
    assert "earnings_iv_warning" in range_tbl_src

    pre_view_src = (root / "frontend/src/components/PreMarketView.tsx").read_text(encoding="utf-8")
    assert "Vol20 / Vol16" in pre_view_src
    assert "activeStrategy={activeStrategy}" in pre_view_src
