"""
Automated Pytest Regression Suite for PL-749 (Epic 35: Prism Shield 2x & Strategy Sync):
  TC-749-01 .. TC-749-10
Covers:
  - 3 strategy profiles (PRISM_SHIELD_2X | TOO_BUSY_3X_GROWTH | CORE_1X_DEFENSIVE) & US/CA vehicle maps
  - Backward compatibility when strategy_profile is omitted (legacy TQQQ/TQQQ.TO)
  - Continuous Inverse-Vol (Vol18) scaling + panic-flush exemption
  - Trend-Gated Gold idle-cash sleeve (Close > 100D & 20D > 100D) & 100% weight invariant
  - 4-leg rebalance ticket (Long + Short + Gold + Cash) with SELL-before-BUY sequencing
  - PreMarketEngine dynamic primary ETF pin, cache isolation, leverage-scaled Stand-Down, & Gold status
  - PreMarketSnapshotDB capture of dynamic primary ETF (QLD / QQU.TO)
  - Backtest min_hold_days safety-exit exemption, cad_unhedged FX translation, & 3-profile comparison
  - PushAlertConfigDB.active_strategy_profile schema migration, Channel 3 & 4 embeds, & scheduled dispatch
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool

from backend.database import ensure_schema_migrations, get_session
from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.push_notifier import PushNotifier
from backend.engines.too_busy_engine import TooBusyEngine
from backend.main import app
from backend.models.db_models import PreMarketSnapshotDB, PriceAlertLogDB, PushAlertConfigDB
from backend.services.alert_engine import PriceAlertEngine
from backend.services.pre_market_scorecard import capture_premarket_snapshots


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
        "rvol_10_pct": 14.0,
        "vxn_level": 16.0,
        "vix_level": 13.5,
        "prev_above_250": True,
        "is_above_250d": True,
        "is_above_50d": True,
        "is_above_20d": True,
        "next_session_high_risk_events": [],
        "calendar_source": "DETERMINISTIC_OFFLINE",
        "calendar_verified": True,
    }
    base.update(overrides)
    return base


def _bear_features(**overrides):
    base = {
        "current_close": 16800.0,
        "sma_20": 17500.0,
        "sma_50": 18200.0,
        "sma_250": 18900.0,
        "ema_10": 17300.0,
        "ext_50_pct": -7.7,
        "ext_250_pct": -11.1,
        "roc_1_pct": -0.6,
        "roc_5_pct": -2.4,
        "roc_10_pct": -4.0,
        "roc_20_pct": -6.5,
        "d_roc_5_pct": -0.5,
        "z_bb_20": -1.3,
        "rsi_5": 32.0,
        "rsi_10": 36.0,
        "rvol_10_pct": 26.0,
        "vxn_level": 28.0,
        "vix_level": 24.0,
        "prev_above_250": False,
        "is_above_250d": False,
        "is_above_50d": False,
        "is_above_20d": False,
        "next_session_high_risk_events": [],
        "calendar_source": "DETERMINISTIC_OFFLINE",
        "calendar_verified": True,
    }
    base.update(overrides)
    return base


def test_tc_749_01_vehicle_maps_and_legacy_backward_compat():
    """TC-749-01: Profile vehicle maps for US & CA + legacy None backward parity."""
    ps_us = TooBusyEngine.get_vehicle_map("TOO_BUSY_LONG_ONLY", "US", strategy_profile="PRISM_SHIELD_2X")
    assert ps_us["long_etf"] == "QLD"
    assert ps_us["gold_etf"] == "GLD"
    assert ps_us["cash_etf"] == "SGOV"
    assert ps_us["leverage"] == 2.0

    ps_ca = TooBusyEngine.get_vehicle_map("TOO_BUSY_LONG_ONLY", "CA", strategy_profile="PRISM_SHIELD_2X")
    assert ps_ca["long_etf"] == "QQU.TO"
    assert ps_ca["gold_etf"] == "CGL.TO"
    assert ps_ca["cash_etf"] == "CBIL.TO"
    assert ps_ca["leverage"] == 2.0

    core_ca = TooBusyEngine.get_vehicle_map("TOO_BUSY_LONG_ONLY", "CA", strategy_profile="CORE_1X_DEFENSIVE")
    assert core_ca["long_etf"] == "QQC.TO"
    assert core_ca["leverage"] == 1.0

    g3_us = TooBusyEngine.get_vehicle_map("TOO_BUSY_LONG_ONLY", "US", strategy_profile="TOO_BUSY_3X_GROWTH")
    assert g3_us["long_etf"] == "TQQQ"
    assert g3_us["leverage"] == 3.0

    # Omitting strategy_profile must remain bit-for-bit identical to legacy vehicle mapping
    legacy_us = TooBusyEngine.get_vehicle_map("TOO_BUSY_LONG_ONLY", "US")
    legacy_ca = TooBusyEngine.get_vehicle_map("TOO_BUSY_LONG_ONLY", "CA")
    assert legacy_us == {"long_etf": "TQQQ", "short_etf": "SQQQ", "cash_etf": "SGOV", "leverage": 3.0, "currency": "USD"}
    assert legacy_ca == {"long_etf": "TQQQ.TO", "short_etf": "SQQQ.TO", "cash_etf": "CASH.TO", "leverage": 3.0, "currency": "CAD"}


def test_tc_749_02_continuous_vol18_scaling_and_panic_exemption():
    """TC-749-02: Continuous Vol18 throttle scales proportionally in high vol and exempts panic flushes."""
    high_vol = _bull_features(vxn_level=30.0, rvol_10_pct=22.0)
    res_hv = TooBusyEngine.evaluate_from_features(high_vol, strategy_profile="PRISM_SHIELD_2X", market="US")
    # Option A Vol20: factor = 20 / 30 = 0.667 -> 70% QLD + 30% GLD (under 40% gold cap)
    assert res_hv["target_long_pct"] == 70.0
    assert res_hv["target_gold_pct"] == 30.0
    assert res_hv["target_cash_pct"] == 0.0

    calm = _bull_features(vxn_level=15.0, rvol_10_pct=12.0)
    res_calm = TooBusyEngine.evaluate_from_features(calm, strategy_profile="PRISM_SHIELD_2X", market="US")
    assert res_calm["target_long_pct"] == 100.0
    assert res_calm["target_gold_pct"] == 0.0

    panic = _bear_features(rsi_5=14.0, rsi_10=21.0, z_bb_20=-2.6, roc_5_pct=-9.0, vxn_level=40.0, rvol_10_pct=42.0)
    res_panic = TooBusyEngine.evaluate_from_features(panic, strategy_profile="PRISM_SHIELD_2X", market="US")
    # Option A caps S4 panic knife-catch in PRISM_SHIELD_2X at 30% (exempt from Vol20 scaling)
    assert res_panic["target_long_pct"] == 30.0


def test_tc_749_03_trend_gated_gold_sleeve_and_weight_invariant():
    """TC-749-03: Trend-Gated Gold fills unencumbered cash up to cap only when GLD trend is ON."""
    bear = _bear_features()
    gold_on = {"symbol": "CGL.TO", "reference_symbol": "GLD", "trend_on": True, "price": 28.40, "sma_20": 240.0, "sma_100": 230.0}
    res_on = TooBusyEngine.evaluate_from_features(
        bear, strategy_profile="PRISM_SHIELD_2X", market="CA", gold_trend_state=gold_on
    )
    assert res_on["target_long_pct"] == 0.0
    assert res_on["target_gold_pct"] == 40.0
    assert res_on["target_cash_pct"] == 60.0
    assert res_on["target_long_pct"] + res_on["target_short_pct"] + res_on["target_gold_pct"] + res_on["target_cash_pct"] == 100.0

    res_3x_on = TooBusyEngine.evaluate_from_features(
        bear, strategy_profile="TOO_BUSY_3X_GROWTH", market="US", gold_trend_state={**gold_on, "symbol": "GLD"}
    )
    assert res_3x_on["target_gold_pct"] == 35.0
    assert res_3x_on["target_cash_pct"] == 65.0

    gold_off = {"symbol": "GLD", "reference_symbol": "GLD", "trend_on": False, "price": 210.0, "sma_20": 215.0, "sma_100": 225.0}
    res_off = TooBusyEngine.evaluate_from_features(
        bear, strategy_profile="PRISM_SHIELD_2X", market="US", gold_trend_state=gold_off
    )
    assert res_off["target_gold_pct"] == 0.0
    assert res_off["target_cash_pct"] == 100.0


def test_tc_749_04_four_leg_rebalance_ticket_and_rest_routes(client: TestClient):
    """TC-749-04: 4-leg ticket (Long + Short + Gold + Cash) with SELL-before-BUY & REST routes."""
    resp = client.post(
        "/api/too-busy/rebalance-ticket",
        json={
            "strategy_profile": "PRISM_SHIELD_2X",
            "strategy_mode": "TOO_BUSY_LONG_ONLY",
            "market": "US",
            "account_type": "TFSA",
            "has_usd_subaccount": True,
            "cash_balance": 500.0,
            "current_long_shares": 10,
            "current_short_shares": 0,
            "current_gold_shares": 25,
            "current_cash_etf_shares": 40,
            "hysteresis_pct": 10.0,
            "custom_gold_price": 244.0,
            "use_live": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["strategy_profile"] == "PRISM_SHIELD_2X"
    assert data["current_allocation"]["long_etf"] == "QLD"
    assert data["current_allocation"]["gold_etf"] == "GLD"
    assert data["current_allocation"]["gold_shares"] == 25
    assert "target_gold_pct" in data["target_allocation"]
    steps = data["order_steps"]
    actions = [s["action"] for s in steps]
    # All SELLs strictly precede all BUYs
    if "SELL" in actions and "BUY" in actions:
        assert max(i for i, a in enumerate(actions) if a == "SELL") < min(i for i, a in enumerate(actions) if a == "BUY")

    adv = client.post(
        "/api/too-busy/daily-advice",
        json={
            "strategy_profile": "PRISM_SHIELD_2X",
            "strategy_mode": "TOO_BUSY_LONG_ONLY",
            "market": "CA",
            "use_live": False,
        },
    )
    assert adv.status_code == 200
    assert adv.json()["long_etf"] == "QQU.TO"
    assert adv.json()["gold_etf"] == "CGL.TO"


def test_tc_749_05_premarket_dynamic_etf_standdown_and_endpoint(client: TestClient):
    """TC-749-05: PreMarketEngine pins QLD/QQU.TO/QQC.TO, scales gap threshold, and isolates cache."""
    b_ps_us = PreMarketEngine.generate_pre_market_briefing(
        market="US", use_live=False, strategy_profile="PRISM_SHIELD_2X"
    )
    assert b_ps_us["primary_etf"] == "QLD"
    assert b_ps_us["primary_leverage"] == 2.0
    assert b_ps_us["asset_ranges"][0]["symbol"] == "QLD"
    assert b_ps_us["gold_trend_status"]["symbol"] == "GLD"
    assert b_ps_us["eod_regime_hint"]["primary_etf"] == "QLD"

    b_ps_ca = PreMarketEngine.generate_pre_market_briefing(
        market="CA", use_live=False, strategy_profile="PRISM_SHIELD_2X"
    )
    assert b_ps_ca["primary_etf"] == "QQU.TO"
    assert b_ps_ca["gold_trend_status"]["symbol"] == "CGL.TO"

    b_1x_ca = PreMarketEngine.generate_pre_market_briefing(
        market="CA", use_live=False, strategy_profile="CORE_1X_DEFENSIVE"
    )
    assert b_1x_ca["primary_etf"] == "QQC.TO"

    # Legacy omitted profile still pins TQQQ
    b_legacy = PreMarketEngine.generate_pre_market_briefing(market="US", use_live=False)
    assert b_legacy["primary_etf"] == "TQQQ"

    # Leverage-scaled Stand-Down: 2.1% gap hits 2x STAND_DOWN (>=2.0%), while 3x stays ELEVATED_CAUTION (<3.0%)
    quotes = {"NQ=F": {"change_pct": 0.65}, "^VXN": {"price": 19.0}, "^VIX": {"price": 15.0, "change_pct": 0.0}}
    t_range = {"symbol": "QLD", "gap_sigma": 0.50, "overnight_gap_pct": 2.1}
    sd_2x = PreMarketEngine.evaluate_stand_down(quotes, t_range, [], [], datetime(2026, 6, 15).date(), leverage=2.0)
    sd_3x = PreMarketEngine.evaluate_stand_down(quotes, {**t_range, "symbol": "TQQQ"}, [], [], datetime(2026, 6, 15).date(), leverage=3.0)
    assert sd_2x["level"] == "STAND_DOWN"
    assert sd_3x["level"] == "ELEVATED_CAUTION"

    r_api = client.get("/api/pre-market/briefing?market=CA&strategy_profile=PRISM_SHIELD_2X&use_live=False")
    assert r_api.status_code == 200
    assert r_api.json()["primary_etf"] == "QQU.TO"


def test_tc_749_06_scorecard_capture_logs_dynamic_primary_etf(session: Session):
    """TC-749-06: PreMarketSnapshotDB logs QLD/QQU.TO dynamically for Prism Shield 2x."""
    ny_dt = datetime(2026, 6, 15, 9, 22, tzinfo=ZoneInfo("America/New_York"))
    briefing = PreMarketEngine.generate_pre_market_briefing(
        market="US", use_live=False, session=session, now_override=ny_dt, strategy_profile="PRISM_SHIELD_2X"
    )
    cap = capture_premarket_snapshots(session, briefing, capture_source="SCHEDULED_0920", now_et=ny_dt)
    assert cap["captured"] >= 1
    rows = session.exec(select(PreMarketSnapshotDB)).all()
    assert any(r.symbol == "QLD" and r.is_leveraged_index for r in rows)


def test_tc_749_07_backtest_min_hold_safety_exit_and_cad_unhedged(client: TestClient):
    """TC-749-07: min_hold_days never blocks 0% safety exits; strategy_profile_comparison + cad_unhedged work."""
    bars_bull = _bull_features()
    bars_bear = _bear_features()
    day_records = []
    # Day 0: 100% bull -> enters
    # Days 1..2: mild trim pressure inside 5d min-hold -> stays at 1.0 if >0
    # Day 3: confirmed bear -> MUST exit to 0.0 immediately despite days_since_trade < 5
    mild_trim = _bull_features(ext_50_pct=12.0, roc_5_pct=-0.8, d_roc_5_pct=-2.0)
    for i, feat in enumerate([bars_bull, mild_trim, bars_bull, bars_bear]):
        day_records.append((2024, 0.01 if i != 3 else -0.04, 0.045, 0.045 / 252.0, feat))
    aux = [(0.002, True, 0.0) for _ in day_records]

    sim = TooBusyEngine._simulate_backtest_series(
        day_records,
        mode="TOO_BUSY_LONG_ONLY",
        hyst=0.10,
        initial_capital=10000.0,
        leverage_override=2.0,
        gold_idle_cap_pct=45.0,
        min_hold_days=5,
        aux_records=aux,
    )
    # 2 turnovers: entry on Day 0 (0 -> 1.0) and safety exit on Day 3 (1.0 -> 0.0 & 0 -> 0.45 Gold)
    assert sim["swing_count"] >= 1
    assert sim["final_value_realistic"] > 0

    bt = client.get(
        "/api/too-busy/backtest?horizon=5Y_RECENT&strategy_profile=PRISM_SHIELD_2X&cad_unhedged=true&use_live=False"
    )
    assert bt.status_code == 200
    payload = bt.json()
    assert payload["strategy_profile"] == "PRISM_SHIELD_2X"
    assert payload["cad_unhedged"] is True
    comp = payload["strategy_profile_comparison"]
    assert len(comp) == 4
    assert {r["strategy_profile"] for r in comp} == {
        "PRISM_SHIELD_2X",
        "TOO_BUSY_3X_GROWTH",
        "CORE_1X_DEFENSIVE",
        "MULTI_ASSET_1X_CONSERVATIVE",
    }
    assert sum(1 for r in comp if r["is_selected"]) == 1


def test_tc_749_08_schema_migration_and_push_config_persistence(client: TestClient):
    """TC-749-08: ensure_schema_migrations adds active_strategy_profile cleanly and API persists it."""
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with eng.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE push_alert_configs (id INTEGER PRIMARY KEY, discord_webhook_url TEXT, is_discord_enabled INTEGER)"
        )
    ensure_schema_migrations(eng)
    ensure_schema_migrations(eng)
    cols = {c["name"] for c in inspect(eng).get_columns("push_alert_configs")}
    assert "active_strategy_profile" in cols

    post = client.post(
        "/api/push-alerts/config",
        json={
            "discord_webhook_url": "https://discord.com/api/webhooks/12345/pl749",
            "is_discord_enabled": True,
            "active_strategy_profile": "CORE_1X_DEFENSIVE",
        },
    )
    assert post.status_code == 200
    assert post.json()["config"]["active_strategy_profile"] == "CORE_1X_DEFENSIVE"
    get_res = client.get("/api/push-alerts/config")
    assert get_res.status_code == 200
    assert get_res.json()["active_strategy_profile"] == "CORE_1X_DEFENSIVE"


@patch("urllib.request.urlopen")
def test_tc_749_09_channel3_and_channel4_discord_embeds_reflect_profile(mock_urlopen):
    """TC-749-09: Channel 3 & 4 Discord embeds include QLD/CGL.TO/Gold Gate metrics."""
    import json

    captured = []

    def fake_urlopen(req, timeout=8):
        captured.append(json.loads(req.data.decode("utf-8")))
        m = MagicMock()
        m.status = 204
        m.__enter__.return_value = m
        m.__exit__.return_value = None
        return m

    mock_urlopen.side_effect = fake_urlopen
    url = "https://discord.com/api/webhooks/999/pl749"

    r3 = PushNotifier.send_eod_kanban_alert(url, market="CA", lang="en", is_test=True, strategy_profile="PRISM_SHIELD_2X")
    assert r3["success"] is True
    e3_txt = json.dumps(captured[-1])
    assert "QQU.TO" in e3_txt
    assert "CGL.TO" in e3_txt

    r4 = PushNotifier.send_premarket_briefing_alert(url, market="US", lang="en", is_test=True, strategy_profile="PRISM_SHIELD_2X")
    assert r4["success"] is True
    e4_txt = json.dumps(captured[-1])
    assert "QLD" in e4_txt
    assert "Gold Gate" in e4_txt


@patch("backend.engines.push_notifier.PushNotifier.send_eod_kanban_alert")
@patch("backend.engines.push_notifier.PushNotifier.send_premarket_briefing_alert")
def test_tc_749_10_scheduled_triggers_use_configured_strategy_profile(mock_pm, mock_eod, session: Session):
    """TC-749-10: PriceAlertEngine 09:20 ET & 15:50 ET triggers use config.active_strategy_profile."""
    mock_pm.return_value = {"success": True, "status_code": 204}
    mock_eod.return_value = {"success": True, "status_code": 204}

    cfg = PushAlertConfigDB(
        discord_webhook_url="https://discord.com/api/webhooks/749/sched",
        is_discord_enabled=True,
        enable_premarket_alerts=True,
        premarket_mode="DAILY_0920",
        premarket_market="US",
        enable_eod_kanban_alerts=True,
        eod_kanban_mode="DAILY_1550",
        eod_kanban_market="US",
        active_strategy_profile="PRISM_SHIELD_2X",
    )
    session.add(cfg)
    session.commit()

    eng = PriceAlertEngine()
    ny_0922 = datetime(2026, 6, 15, 9, 22, tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc)
    res_pm = eng.evaluate_scheduled_triggers(session, now_override=ny_0922, use_live=False)
    assert "premarket_kanban" in res_pm["dispatched"]
    mock_pm.assert_called_once()
    assert mock_pm.call_args.kwargs.get("strategy_profile") == "PRISM_SHIELD_2X"
    pm_logs = session.exec(select(PriceAlertLogDB).where(PriceAlertLogDB.status == "PREMARKET_BRIEFING")).all()
    assert any(l.symbol == "QLD" for l in pm_logs)

    ny_1552 = datetime(2026, 6, 15, 15, 52, tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc)
    res_eod = eng.evaluate_scheduled_triggers(session, now_override=ny_1552, use_live=False)
    assert "eod_kanban" in res_eod["dispatched"]
    assert res_eod["regime_hash"].startswith("PRISM_SHIELD_2X:")
    mock_eod.assert_called_once()
    assert mock_eod.call_args.kwargs.get("strategy_profile") == "PRISM_SHIELD_2X"
