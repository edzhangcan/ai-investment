"""
Automated Pytest Regression Suite for PL-741 (`Epic 27`, Issues #122-#126):
Pre-Market Kanban (`09:20 EST`), Overnight Session Slicing & Volume Profile,
5-Factor Temperature Gauge, Strictly-Holdings Intraday Range Predictor,
Stand-Down Gate, Zero-LLM Determinism, and Channel 4 Alert Scheduling & Deduplication.
"""

import json
import pathlib
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from unittest.mock import patch, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool
from sqlalchemy import text

from backend.main import app
from backend.database import get_session, ensure_schema_migrations
from backend.models.db_models import PushAlertConfigDB, UserWatchlistDB, PriceAlertLogDB
from backend.engines.pre_market_engine import PreMarketEngine, is_us_market_holiday
from backend.engines.push_notifier import PushNotifier
from backend.services.alert_engine import PriceAlertEngine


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


def test_tc_741_01_nq_session_slicer_sweeps_and_volume_profile():
    """TC-741-01: NQ=F 15m bars isolate Asia/Europe/US Pre-Market, sweeps, and VAL <= POC <= VAH."""
    ny_tz = ZoneInfo("America/New_York")
    bars = []
    # Prior cash bar (Dec 1 15:45 ET)
    bars.append({
        "ts": 1,
        "dt_et": datetime(2026, 12, 1, 15, 45, tzinfo=ny_tz),
        "open": 21000.0, "high": 21020.0, "low": 20980.0, "close": 21000.0, "volume": 5000.0,
    })
    # Asia session (Dec 1 20:00 - Dec 2 02:00 ET): high 21100, low 20950
    for h, o, hi, lo, cl in [
        (20, 21000.0, 21100.0, 20990.0, 21060.0),
        (23, 21060.0, 21080.0, 20950.0, 21010.0),
    ]:
        bars.append({
            "ts": h, "dt_et": datetime(2026, 12, 1, h, 0, tzinfo=ny_tz),
            "open": o, "high": hi, "low": lo, "close": cl, "volume": 3000.0,
        })
    # Europe probes above Asia High 21100 -> 21140, then rejects back below 21100 -> 21040
    bars.append({
        "ts": 100, "dt_et": datetime(2026, 12, 2, 4, 30, tzinfo=ny_tz),
        "open": 21020.0, "high": 21140.0, "low": 21010.0, "close": 21040.0, "volume": 4500.0,
    })
    # US Pre-Market stays below Asia High
    bars.append({
        "ts": 101, "dt_et": datetime(2026, 12, 2, 8, 30, tzinfo=ny_tz),
        "open": 21040.0, "high": 21065.0, "low": 21020.0, "close": 21030.0, "volume": 3500.0,
    })

    sliced = PreMarketEngine.slice_nq_sessions_and_profile(
        bars, ref_now_et=datetime(2026, 12, 2, 9, 15, tzinfo=ny_tz)
    )
    assert sliced["asia"]["high"] == 21100.0
    assert sliced["asia"]["low"] == 20950.0
    assert sliced["europe"]["high"] == 21140.0
    assert sliced["sweep_status"] == "SWEPT_ASIA_HIGH_REJECTED"
    vp = sliced["volume_profile"]
    assert vp["val"] <= vp["poc"] <= vp["vah"]
    assert vp["vwap_5d"] is not None


def test_tc_741_02_temperature_5_factor_monotonicity():
    """TC-741-02: Temperature Gauge stays in [0, 100] and shifts from WARM to FREEZE under stress."""
    today = datetime(2026, 12, 2).date()
    warm_fut = {
        "NQ=F": {"change_pct": 0.85}, "ES=F": {"change_pct": 0.65}, "RTY=F": {"change_pct": 0.55},
        "^VXN": {"price": 17.5}, "^VIX": {"change_pct": -3.2},
        "^TNX": {"change_pct": -1.8}, "DX-Y.NYB": {"change_pct": -0.6}, "JPY=X": {"change_pct": 0.3}, "BTC-USD": {"change_pct": 3.0},
    }
    asia_up = [{"change_pct": 1.1, "weight": 1.2}, {"change_pct": 0.9, "weight": 1.0}]
    eu_up = [{"change_pct": 0.8, "weight": 1.3}, {"change_pct": 0.7, "weight": 1.0}]
    t_warm = PreMarketEngine.compute_temperature(
        warm_fut, asia_up, eu_up, {"sweep_status": "SWEPT_ASIA_HIGH_AND_HELD"}, [], [], [], today
    )
    assert 60.0 <= t_warm["score"] <= 100.0
    assert t_warm["state"] in ("WARM", "HOT")
    assert len(t_warm["factors"]) == 5

    freeze_fut = {
        "NQ=F": {"change_pct": -1.8}, "ES=F": {"change_pct": -1.4}, "RTY=F": {"change_pct": -1.5},
        "^VXN": {"price": 37.0}, "^VIX": {"change_pct": 12.0},
        "^TNX": {"change_pct": 2.2}, "DX-Y.NYB": {"change_pct": 0.9}, "JPY=X": {"change_pct": -1.3}, "BTC-USD": {"change_pct": -4.0},
    }
    asia_dn = [{"change_pct": -1.7, "weight": 1.2}, {"change_pct": -1.3, "weight": 1.0}]
    eu_dn = [{"change_pct": -1.5, "weight": 1.3}, {"change_pct": -1.2, "weight": 1.0}]
    cal_hi = [{"is_today": True, "impact": "High"}, {"is_today": True, "impact": "High"}]
    t_freeze = PreMarketEngine.compute_temperature(
        freeze_fut, asia_dn, eu_dn, {"sweep_status": "SWEPT_ASIA_LOW_AND_HELD"}, cal_hi, [], [], today
    )
    assert 0.0 <= t_freeze["score"] < 25.0
    assert t_freeze["state"] == "FREEZE"


def test_tc_741_03_tqqq_us_and_ca_range_invariants():
    """TC-741-03: Both TQQQ (US) and TQQQ.TO (CA) satisfy strict predicted range invariants."""
    for sym in ("TQQQ", "TQQQ.TO"):
        rng = PreMarketEngine.predict_asset_range(
            sym, is_leveraged_index=True, vxn_price=22.0, holding_meta=None, use_live=False
        )
        assert rng["symbol"] == sym
        assert rng["stress_low"] < rng["expected_low"] < rng["ref_price"] < rng["expected_high"] < rng["stretch_high"]
        assert rng["em_1sigma_pct"] >= 0.6
        assert rng["gap_sigma"] >= 0.0


def test_tc_741_04_strictly_holdings_only_excludes_watchlist_and_regular(
    client: TestClient, session: Session
):
    """TC-741-04: Pre-Market Briefing includes TQQQ + HOLDINGs ONLY (0 WATCHLIST / REGULAR rows)."""
    session.add(UserWatchlistDB(symbol="NVDA", company_name="NVIDIA", bucket="HOLDING", buy_in_price=120.0, shares_held=10))
    session.add(UserWatchlistDB(symbol="AAPL", company_name="Apple", bucket="WATCHLIST", target_buy_price=210.0))
    session.add(UserWatchlistDB(symbol="MSFT", company_name="Microsoft", bucket="WATCHLIST", target_buy_price=400.0))
    session.add(UserWatchlistDB(symbol="KO", company_name="Coca-Cola", bucket="REGULAR"))
    session.commit()

    res = client.get("/api/pre-market/briefing?market=US&lang=en&use_live=false")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"
    body = res.json()
    syms = [r["symbol"] for r in body["asset_ranges"]]
    assert syms == ["TQQQ", "NVDA"]
    assert "AAPL" not in syms
    assert "MSFT" not in syms
    assert "KO" not in syms


def test_tc_741_05_stand_down_gate_triggers_on_major_catalyst_or_vol_shock():
    """TC-741-05: Stand-Down elevates on CPI/FOMC day, >=1.5% NQ gap, or ^VXN >= 32."""
    today = datetime(2026, 12, 2).date()
    tqqq_normal = {"gap_sigma": 0.30}
    sd_cpi = PreMarketEngine.evaluate_stand_down(
        {"NQ=F": {"change_pct": 0.4}, "^VXN": {"price": 20.0}, "^VIX": {"change_pct": 0.0}},
        tqqq_normal,
        [{"is_today": True, "impact": "High", "is_high_risk_event": True, "country": "USD", "title": "CPI m/m", "time_et": "08:30"}],
        [],
        today,
    )
    assert sd_cpi["level"] == "STAND_DOWN"
    assert len(sd_cpi["reasons_en"]) >= 1 and len(sd_cpi["reasons_zh"]) >= 1

    sd_vol = PreMarketEngine.evaluate_stand_down(
        {"NQ=F": {"change_pct": -1.65}, "^VXN": {"price": 34.0}, "^VIX": {"change_pct": 5.0}},
        {"gap_sigma": 0.90},
        [],
        [],
        today,
    )
    assert sd_vol["level"] == "STAND_DOWN"


@patch("urllib.request.urlopen")
def test_tc_741_06_0920_et_schedule_and_restart_safe_dedup(mock_urlopen, session: Session):
    """TC-741-06: 09:20-09:29 ET fires Discord + PriceAlertLogDB once, surviving engine restart."""
    captured = []

    def fake_urlopen(req, timeout=8):
        captured.append(json.loads(req.data.decode("utf-8")))
        resp = MagicMock()
        resp.status = 204
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = None
        return resp

    mock_urlopen.side_effect = fake_urlopen

    session.add(PushAlertConfigDB(
        discord_webhook_url="https://discord.com/api/webhooks/999/premarket",
        is_discord_enabled=True,
        enable_premarket_alerts=True,
        premarket_mode="DAILY_0920",
        premarket_market="US",
    ))
    session.commit()

    ny_tz = ZoneInfo("America/New_York")
    # Wednesday Dec 2, 2026 at 09:22 ET (regular non-holiday trading day)
    dt_0922 = datetime(2026, 12, 2, 9, 22, tzinfo=ny_tz).astimezone(timezone.utc)
    dt_0925 = datetime(2026, 12, 2, 9, 25, tzinfo=ny_tz).astimezone(timezone.utc)

    eng1 = PriceAlertEngine()
    res1 = eng1.evaluate_scheduled_triggers(session, now_override=dt_0922, use_live=False)
    assert "premarket_kanban" in res1["dispatched"]
    assert len(captured) == 1
    assert "PRE-MARKET KANBAN 09:20 EST" in captured[0]["embeds"][0]["title"]

    logs = session.exec(select(PriceAlertLogDB).where(PriceAlertLogDB.status == "PREMARKET_BRIEFING")).all()
    assert len(logs) == 1

    # Fresh instance simulating server restart at 09:25 ET same day -> MUST NOT double-send!
    eng2 = PriceAlertEngine()
    res2 = eng2.evaluate_scheduled_triggers(session, now_override=dt_0925, use_live=False)
    assert res2["dispatched"] == []
    assert len(captured) == 1


@patch("urllib.request.urlopen")
def test_tc_741_07_weekend_holiday_and_high_risk_only_gates(mock_urlopen, session: Session):
    """TC-741-07: Skips weekends, NYSE holidays, and calm days under HIGH_RISK_ONLY."""
    session.add(PushAlertConfigDB(
        discord_webhook_url="https://discord.com/api/webhooks/999/premarket",
        is_discord_enabled=True,
        enable_premarket_alerts=True,
        premarket_mode="HIGH_RISK_ONLY",
        premarket_market="US",
    ))
    session.commit()

    ny_tz = ZoneInfo("America/New_York")
    eng = PriceAlertEngine()

    # 1. Saturday 09:22 ET -> skipped
    sat = datetime(2026, 12, 5, 9, 22, tzinfo=ny_tz).astimezone(timezone.utc)
    assert eng.evaluate_scheduled_triggers(session, now_override=sat, use_live=False)["dispatched"] == []

    # 2. Christmas Day (Fri Dec 25, 2026) 09:22 ET -> holiday skipped
    xmas = datetime(2026, 12, 25, 9, 22, tzinfo=ny_tz).astimezone(timezone.utc)
    assert is_us_market_holiday(datetime(2026, 12, 25).date()) is True
    assert eng.evaluate_scheduled_triggers(session, now_override=xmas, use_live=False)["dispatched"] == []

    # 3. Calm normal Wednesday 09:22 ET under HIGH_RISK_ONLY -> suppressed
    wed = datetime(2026, 12, 2, 9, 22, tzinfo=ny_tz).astimezone(timezone.utc)
    res_calm = eng.evaluate_scheduled_triggers(session, now_override=wed, use_live=False)
    assert res_calm["dispatched"] == []
    assert res_calm.get("premarket_status") == "skipped_calm_high_risk_only"
    assert mock_urlopen.call_count == 0


@patch("urllib.request.urlopen")
def test_tc_741_08_channel4_config_migration_and_preview_api(mock_urlopen, client: TestClient):
    """TC-741-08: Channel 4 SQLite migrations, /config round-trip & /test/premarket endpoint."""
    ensure_schema_migrations()
    from backend.database import engine as global_engine
    with global_engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(push_alert_configs)")).fetchall()}
    for col in ("enable_premarket_alerts", "premarket_mode", "premarket_market", "last_premarket_dispatch_date"):
        assert col in cols

    resp = MagicMock()
    resp.status = 204
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = None
    mock_urlopen.return_value = resp

    post_cfg = client.post("/api/push-alerts/config", json={
        "discord_webhook_url": "https://discord.com/api/webhooks/111/test",
        "is_discord_enabled": True,
        "enable_premarket_alerts": True,
        "premarket_mode": "HIGH_RISK_ONLY",
        "premarket_market": "BOTH",
    })
    assert post_cfg.status_code == 200
    cfg = post_cfg.json()["config"]
    assert cfg["enable_premarket_alerts"] is True
    assert cfg["premarket_mode"] == "HIGH_RISK_ONLY"
    assert cfg["premarket_market"] == "BOTH"

    prev = client.post("/api/push-alerts/test/premarket", json={
        "discord_webhook_url": "https://discord.com/api/webhooks/111/test",
        "market": "CA",
        "lang": "zh",
    })
    assert prev.status_code == 200
    assert prev.json()["success"] is True


def test_tc_741_09_zero_llm_and_bilingual_integrity():
    """TC-741-09: Verify zero LLM imports in pre_market_engine.py and full en/zh/hybrid payloads."""
    src = pathlib.Path("backend/engines/pre_market_engine.py").read_text(encoding="utf-8").lower()
    for banned in ("openai", "google.generativeai", "genai", "anthropic"):
        assert banned not in src, f"Unexpected LLM reference found: {banned}"

    for lang in ("en", "zh", "hybrid"):
        br = PreMarketEngine.generate_pre_market_briefing(market="US", lang=lang, use_live=False)
        assert br["daily_thesis"]["bias_en"] and br["daily_thesis"]["bias_zh"]
        assert len(br["global_markets"]["asia"]) == 6
        assert len(br["global_markets"]["europe"]) == 4
        assert len(br["global_markets"]["cross_assets"]) == 11
