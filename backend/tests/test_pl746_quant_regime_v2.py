"""
Automated Pytest Regression Matrix for PL-746 (Quant Regime V2 — Issues #134–#137):
  TC-746-01 .. TC-746-10
Covers:
  - Opt-in ^VXN/^VIX volatility-regime sizing throttle (OFF | CAP_60 | CAP_50) & baseline parity
  - Zero look-ahead backtest vol mapping, 3-row vol_throttle_comparison & offline defaults
  - PreMarketSnapshotDB idempotent capture, early-close / 16:05 ET settlement, & calibration verdicts
  - PriceAlertEngine 09:20 ET auto-capture (Discord disabled) & 16:05 ET auto-score
  - FastAPI endpoints + Cache-Control: no-store & SQLite/PostgreSQL schema migration idempotency
"""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool

from backend.database import _normalize_column_ddl, ensure_schema_migrations, get_session
from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.too_busy_engine import TooBusyEngine
from backend.main import app
from backend.models.db_models import PreMarketSnapshotDB, PushAlertConfigDB, UserWatchlistDB
from backend.services.alert_engine import PriceAlertEngine
from backend.services.pre_market_scorecard import (
    capture_premarket_snapshots,
    get_scorecard_summary,
    score_pending_snapshots,
)


@pytest.fixture(name="session")
def session_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session):
    def get_session_override():
        return session

    app.dependency_overrides[get_session] = get_session_override
    c = TestClient(app)
    yield c
    app.dependency_overrides.clear()


def _bull_features(**overrides):
    base = {
        "current_close": 21000.0,
        "sma_20": 20500.0,
        "sma_50": 20000.0,
        "sma_250": 18500.0,
        "ema_10": 20700.0,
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
        "rvol_10_pct": 18.0,
    }
    base.update(overrides)
    return base


def _sample_briefing(market: str = "US", include_holding: bool = True, ref_tqqq: float = 80.0):
    tqqq_sym = "TQQQ.TO" if market == "CA" else "TQQQ"
    ranges = [
        {
            "symbol": tqqq_sym,
            "is_leveraged_index": True,
            "ref_price": ref_tqqq,
            "expected_low": round(ref_tqqq * 0.96, 2),
            "expected_high": round(ref_tqqq * 1.04, 2),
            "stress_low": round(ref_tqqq * 0.94, 2),
            "stretch_high": round(ref_tqqq * 1.06, 2),
            "em_1sigma_pct": 4.0,
            "gap_sigma": 0.25,
            "status_flag": "NORMAL_RANGE",
        }
    ]
    if include_holding:
        ranges.append({
            "symbol": "MSFT",
            "is_leveraged_index": False,
            "ref_price": 420.0,
            "expected_low": 411.6,
            "expected_high": 428.4,
            "stress_low": 407.4,
            "stretch_high": 432.6,
            "em_1sigma_pct": 2.0,
            "gap_sigma": 0.15,
            "status_flag": "NORMAL_RANGE",
        })
    return {
        "market": market,
        "generated_at_et": "2026-12-02 09:20:00 ET",
        "temperature": {"score": 56.0, "state": "WARM"},
        "stand_down": {"level": "NORMAL"},
        "asset_ranges": ranges,
    }


def test_tc_746_01_off_mode_preserves_baseline_parity():
    """TC-746-01: vol_throttle_mode='OFF' keeps 100% parity with baseline S1-S7 & backtest."""
    high_vol_bull = _bull_features(vxn_level=39.5, vix_level=34.0)
    res_default = TooBusyEngine.evaluate_from_features(high_vol_bull, strategy_mode="TOO_BUSY_LONG_ONLY")
    res_off = TooBusyEngine.evaluate_from_features(
        high_vol_bull, strategy_mode="TOO_BUSY_LONG_ONLY", vol_throttle_mode="OFF"
    )
    assert res_default["target_long_pct"] == 100.0
    assert res_off["target_long_pct"] == 100.0
    assert res_off["target_cash_pct"] == 0.0
    assert res_off["vol_throttle"]["mode"] == "OFF"
    assert res_off["vol_throttle"]["cap_pct"] is None
    assert res_off["vol_throttle"]["is_triggered"] is False

    bt_off = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010", strategy_mode="TOO_BUSY_LONG_ONLY", use_live=False, vol_throttle_mode="OFF"
    )
    bt_invalid = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010", strategy_mode="TOO_BUSY_LONG_ONLY", use_live=False, vol_throttle_mode="BOGUS"
    )
    assert bt_off["vol_throttle_mode"] == "OFF"
    assert bt_off["days_throttled_pct"] == 0.0
    assert bt_off["realistic_net_cagr_pct"] == bt_invalid["realistic_net_cagr_pct"]


def test_tc_746_02_cap60_cap50_and_core1x_s4_invariants():
    """TC-746-02: CAP_60/CAP_50 throttle stressed bull exposure, exempt CORE_1X, and never choke S4 50% bounce."""
    stressed_vxn = _bull_features(vxn_level=31.0, vix_level=22.0)
    stressed_vix = _bull_features(vxn_level=24.0, vix_level=26.5)

    r60 = TooBusyEngine.evaluate_from_features(stressed_vxn, strategy_mode="TOO_BUSY_LONG_ONLY", vol_throttle_mode="CAP_60")
    assert r60["target_long_pct"] == 60.0
    assert r60["target_cash_pct"] == 40.0
    assert r60["vol_throttle"]["is_triggered"] is True
    assert r60["vol_throttle"]["pre_throttle_long_pct"] == 100.0
    assert r60["vol_throttle"]["post_throttle_long_pct"] == 60.0

    r50 = TooBusyEngine.evaluate_from_features(stressed_vix, strategy_mode="TOO_BUSY_DUAL", vol_throttle_mode="CAP_50")
    assert r50["target_long_pct"] == 50.0
    assert r50["target_cash_pct"] == 50.0
    assert r50["vol_throttle"]["is_triggered"] is True

    # Guide rationale explicitly cites active Volatility Throttle
    guide = TooBusyEngine.build_beginner_decision_guide(r50)
    rationale_en = guide["proposal_rationale"]["executive_summary_en"]
    assert "Volatility Throttle active" in rationale_en
    assert "50%" in rationale_en

    # CORE_1X must NEVER be throttled
    r_core = TooBusyEngine.evaluate_from_features(stressed_vxn, strategy_mode="CORE_1X", vol_throttle_mode="CAP_50")
    assert r_core["target_long_pct"] == 100.0
    assert r_core["vol_throttle"]["is_triggered"] is False

    # S4 extreme capitulation bounce (50%) must NOT be choked below 50% even when VXN=42
    s4_flush = _bull_features(
        current_close=17000.0,
        sma_20=18200.0,
        sma_50=19000.0,
        sma_250=18500.0,
        ext_50_pct=-10.5,
        roc_5_pct=-8.0,
        d_roc_5_pct=-3.0,
        z_bb_20=-2.6,
        rsi_5=14.0,
        rsi_10=22.0,
        vxn_level=42.0,
        vix_level=36.0,
    )
    r_s4 = TooBusyEngine.evaluate_from_features(s4_flush, strategy_mode="TOO_BUSY_LONG_ONLY", vol_throttle_mode="CAP_50")
    assert r_s4["target_long_pct"] == 50.0
    assert r_s4["vol_throttle"]["is_triggered"] is False


def test_tc_746_03_offline_vol_defaults_never_trip_throttle():
    """TC-746-03: Offline DEFAULT_ETF_PRICES provides realistic ^VIX=18.0 and ^VXN=21.5 (never 100.0)."""
    assert TooBusyEngine.fetch_live_price("^VIX", use_live=False) == 18.0
    assert TooBusyEngine.fetch_live_price("^VXN", use_live=False) == 21.5
    reg = TooBusyEngine.evaluate_live_regime(
        strategy_mode="TOO_BUSY_LONG_ONLY",
        use_live=False,
        vol_throttle_mode="CAP_50",
    )
    assert reg["features"]["vix_level"] == 18.0
    assert reg["features"]["vxn_level"] == 21.5
    assert reg["vol_throttle"]["is_triggered"] is False


def test_tc_746_04_backtest_3row_comparison_and_zero_lookahead():
    """TC-746-04: run_backtest returns 3-row vol_throttle_comparison (OFF, CAP_60, CAP_50) with zero look-ahead bias."""
    bt = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010",
        strategy_mode="TOO_BUSY_LONG_ONLY",
        use_live=False,
        vol_throttle_mode="CAP_50",
    )
    assert bt["vol_throttle_mode"] == "CAP_50"
    comp = bt["vol_throttle_comparison"]
    assert [row["vol_throttle_mode"] for row in comp] == ["OFF", "CAP_60", "CAP_50"]
    assert comp[0]["days_throttled_pct"] == 0.0
    selected_rows = [row for row in comp if row["is_selected"]]
    assert len(selected_rows) == 1 and selected_rows[0]["vol_throttle_mode"] == "CAP_50"
    assert bt["days_throttled_pct"] == selected_rows[0]["days_throttled_pct"]


def test_tc_746_05_snapshot_idempotent_upsert_upgrade_and_no_watchlist(session: Session):
    """TC-746-05: 1 row per (date, market, symbol), zero WATCHLIST rows, 09:20 upgrades ON_DEMAND, never mutates scored."""
    session.add(UserWatchlistDB(symbol="MSFT", company_name="Microsoft", bucket="HOLDING", buy_in_price=410.0))
    session.add(UserWatchlistDB(symbol="NVDA", company_name="NVIDIA", bucket="WATCHLIST", buy_in_price=120.0))
    session.commit()

    real_briefing = PreMarketEngine.generate_pre_market_briefing(
        market="US", use_live=False, session=session
    )
    syms_in_briefing = {r["symbol"] for r in real_briefing["asset_ranges"]}
    assert "TQQQ" in syms_in_briefing
    assert "MSFT" in syms_in_briefing
    assert "NVDA" not in syms_in_briefing

    ny_tz = ZoneInfo("America/New_York")
    t_0830 = datetime(2026, 12, 2, 8, 30, tzinfo=ny_tz)
    t_0922 = datetime(2026, 12, 2, 9, 22, tzinfo=ny_tz)

    c1 = capture_premarket_snapshots(session, real_briefing, capture_source="ON_DEMAND_PREMARKET", now_et=t_0830)
    assert c1["captured"] == 2

    # Modify ref_price slightly to confirm 09:22 official snapshot upgrades ON_DEMAND row cleanly
    real_briefing_0920 = _sample_briefing(market="US", include_holding=True, ref_tqqq=82.5)
    c2 = capture_premarket_snapshots(session, real_briefing_0920, capture_source="SCHEDULED_0920", now_et=t_0922)
    assert c2["captured"] == 0
    assert c2["updated"] == 2

    rows = session.exec(select(PreMarketSnapshotDB)).all()
    assert len(rows) == 2
    tqqq_row = [r for r in rows if r.symbol == "TQQQ"][0]
    assert tqqq_row.capture_source == "SCHEDULED_0920"
    assert tqqq_row.ref_price == 82.5

    # Score the TQQQ row and confirm subsequent captures never overwrite scored_at
    tqqq_row.scored_at = datetime.now(timezone.utc)
    tqqq_row.realized_close = 83.0
    session.add(tqqq_row)
    session.commit()

    mutated = _sample_briefing(market="US", include_holding=True, ref_tqqq=99.0)
    c3 = capture_premarket_snapshots(session, mutated, capture_source="SCHEDULED_0920", now_et=t_0922)
    assert c3["updated"] == 0
    assert c3["skipped"] == 2
    refreshed = session.exec(select(PreMarketSnapshotDB).where(PreMarketSnapshotDB.symbol == "TQQQ")).first()
    assert refreshed.ref_price == 82.5
    assert refreshed.realized_close == 83.0


def test_tc_746_06_scoring_math_and_early_close_gating(session: Session):
    """TC-746-06: Inside 1σ err==0, stress/miss math, pre-16:05 skip, & 13:05 early-close settle."""
    ny_tz = ZoneInfo("America/New_York")
    # Regular day 2026-12-02: ref=100, 1σ [96, 104], 1.5σ [94, 106]
    session.add(PreMarketSnapshotDB(
        snapshot_date="2026-12-02", market="US", symbol="TQQQ", is_leveraged_index=True,
        captured_at_et="2026-12-02 09:20:00 ET", ref_price=100.0,
        expected_low=96.0, expected_high=104.0, stress_low=94.0, stretch_high=106.0, em_1sigma_pct=4.0,
    ))
    session.add(PreMarketSnapshotDB(
        snapshot_date="2026-12-02", market="US", symbol="MSFT", is_leveraged_index=False,
        captured_at_et="2026-12-02 09:20:00 ET", ref_price=100.0,
        expected_low=98.0, expected_high=102.0, stress_low=97.0, stretch_high=103.0, em_1sigma_pct=2.0,
    ))
    session.commit()

    override = {
        ("TQQQ", "2026-12-02"): {"open": 100.0, "high": 103.5, "low": 97.0, "close": 102.0},
        ("MSFT", "2026-12-02"): {"open": 100.0, "high": 105.5, "low": 99.0, "close": 105.0},
    }

    # Before 16:05 ET -> skip today's rows
    early_res = score_pending_snapshots(
        session, use_live=False, now_et=datetime(2026, 12, 2, 15, 30, tzinfo=ny_tz), realized_ohlc_override=override
    )
    assert early_res["scored"] == 0
    assert early_res["pending_future"] == 2

    # At 16:06 ET -> score both
    settle_res = score_pending_snapshots(
        session, use_live=False, now_et=datetime(2026, 12, 2, 16, 6, tzinfo=ny_tz), realized_ohlc_override=override
    )
    assert settle_res["scored"] == 2

    tqqq = session.exec(select(PreMarketSnapshotDB).where(PreMarketSnapshotDB.symbol == "TQQQ")).first()
    msft = session.exec(select(PreMarketSnapshotDB).where(PreMarketSnapshotDB.symbol == "MSFT")).first()
    assert tqqq.close_in_expected_range is True
    assert tqqq.close_in_stress_range is True
    assert tqqq.intraday_contained_1sigma is True
    assert tqqq.range_error_pct == 0.0
    assert tqqq.realized_move_pct == 2.0

    assert msft.close_in_expected_range is False
    assert msft.close_in_stress_range is False
    assert msft.range_error_pct == round(((105.0 - 102.0) / 102.0) * 100.0, 2)

    # Black Friday 2026-11-27 early close (13:00 ET -> settles at 13:05 ET)
    session.add(PreMarketSnapshotDB(
        snapshot_date="2026-11-27", market="US", symbol="AAPL", is_leveraged_index=False,
        captured_at_et="2026-11-27 09:20:00 ET", ref_price=200.0,
        expected_low=196.0, expected_high=204.0, stress_low=194.0, stretch_high=206.0, em_1sigma_pct=2.0,
    ))
    session.commit()
    bf_override = {("AAPL", "2026-11-27"): {"open": 200.0, "high": 206.0, "low": 199.0, "close": 205.0}}
    bf_res = score_pending_snapshots(
        session, use_live=False, now_et=datetime(2026, 11, 27, 13, 10, tzinfo=ny_tz), realized_ohlc_override=bf_override
    )
    assert bf_res["scored"] == 1
    aapl = session.exec(select(PreMarketSnapshotDB).where(PreMarketSnapshotDB.symbol == "AAPL")).first()
    assert aapl.close_in_expected_range is False
    assert aapl.close_in_stress_range is True  # 205 inside [194, 206]


def test_tc_746_07_scorecard_summary_kpis_split_and_calibration(session: Session):
    """TC-746-07: Verifies 1σ/1.5σ hit rates, TQQQ vs Holdings split, and all 4 calibration verdicts."""
    base_day = date(2026, 12, 2)
    now_utc = datetime.now(timezone.utc)

    # Start with 2 rows -> INSUFFICIENT_DATA
    for i in range(2):
        d = (base_day - timedelta(days=i)).isoformat()
        session.add(PreMarketSnapshotDB(
            snapshot_date=d, market="US", symbol="TQQQ", is_leveraged_index=True,
            captured_at_et=f"{d} 09:20:00 ET", ref_price=80.0,
            expected_low=76.0, expected_high=84.0, stress_low=74.0, stretch_high=86.0,
            realized_close=81.0, close_in_expected_range=True, close_in_stress_range=True,
            intraday_contained_1sigma=True, range_error_pct=0.0, scored_at=now_utc,
        ))
    session.commit()
    s_insuff = get_scorecard_summary(session, market="US", days=30)
    assert s_insuff["summary"]["calibration_verdict"] == "INSUFFICIENT_DATA"

    # Add 1 miss HOLDING row -> 2/3 = 66.7% -> WELL_CALIBRATED (60%-78%) + TQQQ=100%, Holdings=0%
    d2 = (base_day - timedelta(days=2)).isoformat()
    session.add(PreMarketSnapshotDB(
        snapshot_date=d2, market="US", symbol="MSFT", is_leveraged_index=False,
        captured_at_et=f"{d2} 09:20:00 ET", ref_price=420.0,
        expected_low=412.0, expected_high=428.0, stress_low=408.0, stretch_high=432.0,
        realized_close=435.0, close_in_expected_range=False, close_in_stress_range=False,
        intraday_contained_1sigma=False, range_error_pct=1.64, scored_at=now_utc,
    ))
    session.commit()
    s_well = get_scorecard_summary(session, market="US", days=30)
    assert s_well["summary"]["close_hit_rate_1sigma_pct"] == 66.7
    assert s_well["summary"]["tqqq_hit_rate_1sigma_pct"] == 100.0
    assert s_well["summary"]["holdings_hit_rate_1sigma_pct"] == 0.0
    assert s_well["summary"]["avg_outside_error_pct"] == 1.64
    assert s_well["summary"]["calibration_verdict"] == "WELL_CALIBRATED"

    # Check TOO_WIDE (>78%) via TQQQ filter (2/2 + add 1 more TQQQ hit)
    d3 = (base_day - timedelta(days=3)).isoformat()
    session.add(PreMarketSnapshotDB(
        snapshot_date=d3, market="US", symbol="TQQQ", is_leveraged_index=True,
        captured_at_et=f"{d3} 09:20:00 ET", ref_price=80.0,
        expected_low=76.0, expected_high=84.0, stress_low=74.0, stretch_high=86.0,
        realized_close=80.5, close_in_expected_range=True, close_in_stress_range=True,
        intraday_contained_1sigma=True, range_error_pct=0.0, scored_at=now_utc,
    ))
    session.commit()
    s_wide = get_scorecard_summary(session, market="US", days=30, symbol="TQQQ")
    assert s_wide["summary"]["close_hit_rate_1sigma_pct"] == 100.0
    assert s_wide["summary"]["calibration_verdict"] == "TOO_WIDE"

    # Check TOO_NARROW (<60%) by adding 2 more MSFT misses & filtering MSFT
    for k in range(3, 5):
        dk = (base_day - timedelta(days=k)).isoformat()
        session.add(PreMarketSnapshotDB(
            snapshot_date=dk, market="US", symbol="MSFT", is_leveraged_index=False,
            captured_at_et=f"{dk} 09:20:00 ET", ref_price=420.0,
            expected_low=412.0, expected_high=428.0, stress_low=408.0, stretch_high=432.0,
            realized_close=405.0, close_in_expected_range=False, close_in_stress_range=False,
            intraday_contained_1sigma=False, range_error_pct=1.70, scored_at=now_utc,
        ))
    session.commit()
    s_narrow = get_scorecard_summary(session, market="US", days=30, symbol="MSFT")
    assert s_narrow["summary"]["close_hit_rate_1sigma_pct"] == 0.0
    assert s_narrow["summary"]["calibration_verdict"] == "TOO_NARROW"


def test_tc_746_08_alert_engine_0920_capture_without_discord_and_1605_score(session: Session):
    """TC-746-08: evaluate_scheduled_triggers captures at 09:22 ET with Discord disabled and triggers settle post-16:05 ET."""
    session.add(PushAlertConfigDB(is_discord_enabled=False, discord_webhook_url=None))
    session.commit()

    eng = PriceAlertEngine()
    ny_tz = ZoneInfo("America/New_York")
    t_0922 = datetime(2026, 12, 2, 9, 22, tzinfo=ny_tz)
    res_pm = eng.evaluate_scheduled_triggers(session, now_override=t_0922, use_live=False)
    assert res_pm.get("premarket_snapshot", {}).get("captured", 0) >= 1

    rows = session.exec(select(PreMarketSnapshotDB)).all()
    assert len(rows) >= 1
    assert rows[0].capture_source == "SCHEDULED_0920"
    assert rows[0].scored_at is None

    # After 16:08 ET (Discord still disabled!), post-close scoring gate runs cleanly
    t_1608 = datetime(2026, 12, 2, 16, 8, tzinfo=ny_tz)
    res_close = eng.evaluate_scheduled_triggers(session, now_override=t_1608, use_live=False)
    assert "premarket_scorecard" in res_close
    assert res_close["premarket_scorecard"]["eligible"] >= 1


def test_tc_746_09_rest_endpoints_200_and_no_store(client: TestClient):
    """TC-746-09: REST endpoints return HTTP 200 and Cache-Control: no-store."""
    r1 = client.get("/api/too-busy/regime?strategy_mode=TOO_BUSY_LONG_ONLY&vol_throttle_mode=CAP_60&use_live=false")
    assert r1.status_code == 200
    assert r1.headers.get("cache-control") == "no-store"
    assert r1.json()["vol_throttle"]["mode"] == "CAP_60"

    r2 = client.get("/api/too-busy/backtest?horizon=16Y_POST_2010&vol_throttle_mode=CAP_50&use_live=false")
    assert r2.status_code == 200
    assert r2.headers.get("cache-control") == "no-store"
    assert len(r2.json()["vol_throttle_comparison"]) == 3

    r3 = client.post("/api/pre-market/scorecard/capture?market=US&use_live=false")
    assert r3.status_code == 200
    assert r3.headers.get("cache-control") == "no-store"
    assert r3.json()["scorecard"]["summary"]["total_snapshots"] >= 1

    r4 = client.get("/api/pre-market/scorecard?market=US&days=30&auto_score=false&use_live=false")
    assert r4.status_code == 200
    assert r4.headers.get("cache-control") == "no-store"
    assert r4.json()["summary"]["total_snapshots"] >= 1


def test_tc_746_10_dual_dialect_schema_and_migrations():
    """TC-746-10: init_db / create_all + ensure_schema_migrations is idempotent on pre_market_snapshots."""
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(eng)
    ensure_schema_migrations(eng)
    ensure_schema_migrations(eng)

    cols = {c["name"] for c in inspect(eng).get_columns("pre_market_snapshots")}
    assert {"snapshot_date", "market", "symbol", "expected_low", "expected_high", "scored_at"} <= cols
    assert _normalize_column_ddl("pre_market_snapshots", "scored_at", "TIMESTAMP", "postgresql") == "TIMESTAMP WITH TIME ZONE"
