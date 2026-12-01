"""
Automated Pytest Suite for PL-738 (`Issues #115 & #117`):
Covers 3-channel Discord action alert architecture, idempotent SQLite migrations,
live empty-list skip vs [TEST PREVIEW] isolation, 3-rule Holdings Exit Guard,
timezone-accurate 15:50 ET EOD Kanban scheduling, CHANGE_ONLY dedup, per-channel toggles,
and SSRF guard enforcement (`TC-738-01` .. `TC-738-09`).
"""

import json
import asyncio
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool
from sqlalchemy import text

from backend.main import app
from backend.database import get_session, ensure_schema_migrations
from backend.models.db_models import PushAlertConfigDB, UserWatchlistDB, ValuationAlertSettingsDB
from backend.engines.push_notifier import PushNotifier
from backend.services.alert_engine import PriceAlertEngine
from backend.services.notification_dispatcher import NotificationDispatcher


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
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def test_pl738_push_alert_config_additive_migration_and_api(client: TestClient):
    """TC-738-01: Additive migrations & GET/POST /api/push-alerts/config round-trip."""
    ensure_schema_migrations()
    from backend.database import engine as global_engine
    with global_engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(push_alert_configs)")).fetchall()}
    for col in (
        "enable_buy_alerts",
        "enable_exit_alerts",
        "enable_eod_kanban_alerts",
        "eod_kanban_mode",
        "eod_kanban_market",
        "last_eod_regime_hash",
    ):
        assert col in cols, f"Missing column {col}"

    res_get = client.get("/api/push-alerts/config")
    assert res_get.status_code == 200
    body = res_get.json()
    assert body["enable_buy_alerts"] is True
    assert body["enable_exit_alerts"] is True
    assert body["enable_eod_kanban_alerts"] is True
    assert body["eod_kanban_mode"] == "DAILY_1550"
    assert body["eod_kanban_market"] == "US"

    payload = {
        "discord_webhook_url": "https://discord.com/api/webhooks/111/abc",
        "is_discord_enabled": True,
        "enable_buy_alerts": True,
        "enable_exit_alerts": False,
        "enable_eod_kanban_alerts": True,
        "eod_kanban_mode": "CHANGE_ONLY",
        "eod_kanban_market": "BOTH",
    }
    res_post = client.post("/api/push-alerts/config", json=payload)
    assert res_post.status_code == 200
    cfg = res_post.json()["config"]
    assert cfg["enable_exit_alerts"] is False
    assert cfg["eod_kanban_mode"] == "CHANGE_ONLY"
    assert cfg["eod_kanban_market"] == "BOTH"


@patch("urllib.request.urlopen")
def test_pl738_live_buy_and_exit_skip_when_no_qualifying_stocks(mock_urlopen, session: Session):
    """TC-738-02: Live mode (is_test=False) never posts fake stocks when 0 qualify."""
    res_buy = PushNotifier.send_bundled_buy_alert(
        "https://discord.com/api/webhooks/111/abc", buy_stocks=[], lang="en", is_test=False
    )
    res_exit = PushNotifier.send_sell_danger_alert(
        "https://discord.com/api/webhooks/111/abc", sell_stocks=[], lang="en", is_test=False
    )
    assert res_buy["skipped"] is True and res_buy["success"] is True
    assert res_exit["skipped"] is True and res_exit["success"] is True
    assert mock_urlopen.call_count == 0


@patch("urllib.request.urlopen")
def test_pl738_test_preview_marks_sample_embeds_explicitly(mock_urlopen, client: TestClient):
    """TC-738-03: Test endpoints prefix [TEST PREVIEW] and use Paper & Vermilion colors."""
    captured = []

    def fake_urlopen(req, timeout=8):
        captured.append(json.loads(req.data.decode("utf-8")))
        resp = MagicMock()
        resp.status = 204
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = None
        return resp

    mock_urlopen.side_effect = fake_urlopen
    url = "https://discord.com/api/webhooks/123/preview"

    r_buy = client.post("/api/push-alerts/test/bundled-buy", json={"discord_webhook_url": url, "lang": "en"})
    r_exit = client.post("/api/push-alerts/test/sell-danger", json={"discord_webhook_url": url, "lang": "en"})
    r_eod = client.post("/api/push-alerts/test/eod-kanban", json={"discord_webhook_url": url, "lang": "en", "market": "US"})

    assert r_buy.status_code == 200 and r_exit.status_code == 200 and r_eod.status_code == 200
    assert len(captured) == 3
    for payload in captured:
        embed = payload["embeds"][0]
        assert embed["title"].startswith("[TEST PREVIEW]")
        assert embed["color"] in (0x3D6B58, 0xB84A27, 0x96381B, 0xB57C14)


@patch("urllib.request.urlopen")
@patch("backend.data_sources.data_provider.DataProviderManager.get_stock_data")
def test_pl738_holdings_exit_guard_covers_falsification_stoploss_and_profit(
    mock_get_stock, mock_urlopen
):
    """TC-738-04: Channel 2 scans all 3 rules (200D falsification, -7% stop-loss, profit target) with P&L."""
    captured = []

    def fake_urlopen(req, timeout=8):
        captured.append(json.loads(req.data.decode("utf-8")))
        resp = MagicMock()
        resp.status = 204
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = None
        return resp

    mock_urlopen.side_effect = fake_urlopen

    mem_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(mem_engine)
    with Session(mem_engine) as s:
        s.add(UserWatchlistDB(symbol="AAA", company_name="Alpha", bucket="HOLDING", shares_held=10, buy_in_price=100.0))
        s.add(UserWatchlistDB(symbol="BBB", company_name="Beta", bucket="HOLDING", shares_held=20, buy_in_price=100.0))
        s.add(UserWatchlistDB(symbol="CCC", company_name="Gamma", bucket="HOLDING", shares_held=5, buy_in_price=80.0, target_sell_price=120.0))
        s.add(ValuationAlertSettingsDB(ticker_overrides_json="{}"))
        s.commit()

    def fake_quote(sym):
        if sym == "AAA":
            return {"is_valid": True, "company_name": "Alpha", "current_price": 94.0, "two_hundred_day_sma": 100.0, "currency": "USD"}
        if sym == "BBB":
            return {"is_valid": True, "company_name": "Beta", "current_price": 92.0, "two_hundred_day_sma": 80.0, "currency": "USD"}
        if sym == "CCC":
            return {"is_valid": True, "company_name": "Gamma", "current_price": 125.0, "two_hundred_day_sma": 100.0, "currency": "USD"}
        return {"is_valid": False}

    mock_get_stock.side_effect = fake_quote
    with patch("backend.database.engine", mem_engine):
        res = PushNotifier.send_sell_danger_alert("https://discord.com/api/webhooks/123/exit", lang="en", is_test=False)
    assert res["success"] is True
    assert len(captured) == 1
    fields = captured[0]["embeds"][0]["fields"]
    joined = "\n".join(f"{f['name']} {f['value']}" for f in fields)
    assert "AAA" in joined and "FALSIFICATION" in joined
    assert "BBB" in joined and "STOP_LOSS" in joined
    assert "CCC" in joined and "PROFIT_TARGET" in joined


@patch("backend.engines.push_notifier.PushNotifier.send_eod_kanban_alert")
@patch("backend.engines.too_busy_engine.TooBusyEngine.evaluate_live_regime")
def test_pl738_eod_kanban_scheduled_1550_et_weekday_and_dst_accuracy(mock_regime, mock_send, session: Session):
    """TC-738-05: Scheduled trigger fires once per trading day in 15:50–15:59 ET across both EST & EDT."""
    mock_regime.return_value = {"regime_code": "BULL_EXPANSION", "target_long_pct": 100.0, "target_short_pct": 0.0}
    mock_send.return_value = {"success": True, "status_code": 204}

    cfg = PushAlertConfigDB(
        discord_webhook_url="https://discord.com/api/webhooks/123/sched",
        is_discord_enabled=True,
        enable_eod_kanban_alerts=True,
        eod_kanban_mode="DAILY_1550",
        eod_kanban_market="US",
    )
    session.add(cfg)
    session.commit()

    eng = PriceAlertEngine()
    # Wednesday Dec 2, 2026 at 15:52 EST = 20:52 UTC
    wed_est = datetime(2026, 12, 2, 20, 52, tzinfo=timezone.utc)
    r1 = eng.evaluate_scheduled_triggers(session, now_override=wed_est)
    assert r1["dispatched"] == ["eod_kanban"]

    # Same day 15:56 EST -> deduplicated
    wed_est_2 = datetime(2026, 12, 2, 20, 56, tzinfo=timezone.utc)
    r2 = eng.evaluate_scheduled_triggers(session, now_override=wed_est_2)
    assert r2["dispatched"] == []

    # Wednesday July 15, 2026 at 15:52 EDT (UTC-4) = 19:52 UTC
    wed_edt = datetime(2026, 7, 15, 19, 52, tzinfo=timezone.utc)
    r3 = eng.evaluate_scheduled_triggers(session, now_override=wed_edt)
    assert r3["dispatched"] == ["eod_kanban"]
    assert mock_send.call_count == 2


@patch("backend.engines.push_notifier.PushNotifier.send_eod_kanban_alert")
def test_pl738_eod_kanban_blocked_on_weekends_and_outside_window(mock_send, session: Session):
    """TC-738-06: Zero dispatches on weekends or outside 15:50–15:59 ET."""
    session.add(PushAlertConfigDB(
        discord_webhook_url="https://discord.com/api/webhooks/123/wknd",
        is_discord_enabled=True,
        enable_eod_kanban_alerts=True,
    ))
    session.commit()

    eng = PriceAlertEngine()
    # Saturday Dec 5, 2026 15:52 EST (20:52 UTC)
    sat_est = datetime(2026, 12, 5, 20, 52, tzinfo=timezone.utc)
    # Wednesday 15:40 EST (20:40 UTC) and 16:05 EST (21:05 UTC)
    early_est = datetime(2026, 12, 2, 20, 40, tzinfo=timezone.utc)
    late_est = datetime(2026, 12, 2, 21, 5, tzinfo=timezone.utc)

    for dt in (sat_est, early_est, late_est):
        res = eng.evaluate_scheduled_triggers(session, now_override=dt)
        assert res["dispatched"] == []
    assert mock_send.call_count == 0


@patch("backend.engines.push_notifier.PushNotifier.send_eod_kanban_alert")
@patch("backend.engines.too_busy_engine.TooBusyEngine.evaluate_live_regime")
def test_pl738_eod_kanban_change_only_mode_deduplicates_unchanged_regime(mock_regime, mock_send, session: Session):
    """TC-738-07: CHANGE_ONLY suppresses duplicate regime hashes and fires when target weights flip."""
    mock_send.return_value = {"success": True, "status_code": 204}
    mock_regime.return_value = {"regime_code": "BEAR_CASH_SHIELD", "target_long_pct": 0.0, "target_short_pct": 0.0}

    cfg = PushAlertConfigDB(
        discord_webhook_url="https://discord.com/api/webhooks/123/chg",
        is_discord_enabled=True,
        enable_eod_kanban_alerts=True,
        eod_kanban_mode="CHANGE_ONLY",
        last_eod_regime_hash="BEAR_CASH_SHIELD:0.0:0.0",
    )
    session.add(cfg)
    session.commit()

    eng = PriceAlertEngine()
    dt1 = datetime(2026, 12, 2, 20, 52, tzinfo=timezone.utc)
    r1 = eng.evaluate_scheduled_triggers(session, now_override=dt1)
    assert r1["status"] == "skipped_unchanged" and r1["dispatched"] == []
    assert mock_send.call_count == 0

    # Next day regime flips to 40% Bridge
    mock_regime.return_value = {"regime_code": "GOLDEN_CROSS_REBOUND_BRIDGE", "target_long_pct": 40.0, "target_short_pct": 0.0}
    dt2 = datetime(2026, 12, 3, 20, 52, tzinfo=timezone.utc)
    r2 = eng.evaluate_scheduled_triggers(session, now_override=dt2)
    assert r2["dispatched"] == ["eod_kanban"]
    assert mock_send.call_count == 1
    session.refresh(cfg)
    assert cfg.last_eod_regime_hash == "GOLDEN_CROSS_REBOUND_BRIDGE:40.0:0.0"


@patch("backend.engines.push_notifier.PushNotifier.send_discord_alert")
def test_pl738_per_channel_switches_gate_notification_dispatcher(mock_send, session: Session):
    """TC-738-08: Per-channel toggles independently gate BUY vs EXIT Discord webhooks."""
    mock_send.return_value = {"status": "ok", "success": True}
    session.add(PushAlertConfigDB(
        discord_webhook_url="https://discord.com/api/webhooks/123/gate",
        is_discord_enabled=True,
        enable_buy_alerts=False,
        enable_exit_alerts=True,
    ))
    session.commit()

    nd = NotificationDispatcher()
    r_buy = asyncio.run(nd.dispatch_price_alert("NVDA", "NVIDIA", 120.0, 125.0, session=session, alert_type="BUY"))
    assert r_buy["discord_dispatch"] is None
    assert mock_send.call_count == 0

    r_exit = asyncio.run(nd.dispatch_price_alert("INTC", "Intel", 18.0, 20.0, session=session, alert_type="FALSIFICATION"))
    assert r_exit["discord_dispatch"] is not None
    assert mock_send.call_count == 1


def test_pl738_webhook_ssrf_guard_enforced_on_eod_kanban(client: TestClient):
    """TC-738-09: SSRF guard blocks loopback and metadata endpoints on /test/eod-kanban."""
    for bad_url in ("http://127.0.0.1:8000/hook", "http://169.254.169.254/latest/meta-data"):
        res = client.post("/api/push-alerts/test/eod-kanban", json={"discord_webhook_url": bad_url, "lang": "en"})
        assert res.status_code == 400
