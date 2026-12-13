"""
Automated Pytest Regression Suite for PL-751 (Epic 37: Closed-Loop TFSA Execution Ledger,
CRA Annual Trade Counter, Behavioral Override Attribution & Unified Family Barbell Risk Budget):
  TC-751-01 .. TC-751-08
"""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool

from backend.database import ensure_schema_migrations, get_session
from backend.engines.push_notifier import PushNotifier
from backend.main import app
from backend.models.db_models import (
    PriceAlertLogDB,
    PushAlertConfigDB,
    TradeExecutionLogDB,
    UserWatchlistDB,
)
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


def test_tc_751_01_schema_and_idempotent_migrations():
    """TC-751-01: TradeExecutionLogDB table exists and ensure_schema_migrations is idempotent."""
    ensure_schema_migrations()
    ensure_schema_migrations()
    from backend.database import engine as global_engine

    with global_engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(trade_execution_logs)")).fetchall()}

    expected_cols = {
        "id",
        "trade_date",
        "account_bucket",
        "symbol",
        "action",
        "shares",
        "fill_price",
        "currency",
        "fx_rate_cad",
        "commission_cad",
        "strategy_profile",
        "followed_model",
        "override_reason",
        "created_at",
    }
    assert expected_cols.issubset(cols)


def test_tc_751_02_execution_crud_and_validation(client: TestClient):
    """TC-751-02: POST/GET/DELETE /api/ledger/executions CRUD & invalid input handling."""
    res_bad = client.post(
        "/api/ledger/executions",
        json={
            "trade_date": "2026-03-10",
            "account_bucket": "TFSA_SELF",
            "symbol": "QQU.TO",
            "action": "BUY",
            "shares": 0,
            "fill_price": 24.5,
        },
    )
    assert res_bad.status_code in (400, 422)

    res_create = client.post(
        "/api/ledger/executions",
        json={
            "trade_date": "2026-03-10",
            "account_bucket": "TFSA_SELF",
            "symbol": "qqu.to",
            "action": "BUY",
            "shares": 100,
            "fill_price": 24.5,
            "currency": "CAD",
            "fx_rate_cad": 1.0,
            "commission_cad": 0.0,
            "strategy_profile": "PRISM_SHIELD_2X",
            "followed_model": True,
        },
    )
    assert res_create.status_code == 200
    created = res_create.json()["item"]
    assert created["symbol"] == "QQU.TO"
    assert created["notional_cad"] == 2450.0
    log_id = created["id"]

    res_list = client.get("/api/ledger/executions?account_bucket=TFSA_SELF")
    assert res_list.status_code == 200
    assert res_list.json()["count"] == 1

    res_del = client.delete(f"/api/ledger/executions/{log_id}")
    assert res_del.status_code == 200
    assert res_del.json()["deleted_id"] == log_id

    res_missing = client.delete(f"/api/ledger/executions/{log_id}")
    assert res_missing.status_code == 404


def test_tc_751_03_csv_import_valid_and_malformed_rows(client: TestClient):
    """TC-751-03: POST /api/ledger/import-csv parses valid rows and reports malformed rows safely."""
    csv_payload = (
        "trade_date,account_bucket,symbol,action,shares,fill_price,currency,fx_rate_cad,followed_model,override_reason\n"
        "2026-02-01,TFSA_SELF,QQU.TO,BUY,50,24.00,CAD,1.0,true,\n"
        "2026-02-15,TFSA_SPOUSE,QLD,BUY,20,90.00,USD,1.35,false,Bought early before EOD signal\n"
        "2026-02-20,TFSA_SELF,,BUY,-5,10.00,CAD,1.0,true,\n"
    )
    res = client.post(
        "/api/ledger/import-csv",
        json={"csv_text": csv_payload, "default_account_bucket": "TFSA_SELF", "default_fx_rate_cad": 1.368},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["inserted_count"] == 2
    assert data["skipped_count"] == 1
    assert len(data["errors"]) == 1

    rows = client.get("/api/ledger/executions").json()["items"]
    assert len(rows) == 2


def test_tc_751_04_cad_equity_attribution_and_monthly_retro(client: TestClient):
    """TC-751-04: GET /api/ledger/attribution computes CAD NAV, realized/unrealized P&L, and monthly retro."""
    # Buy 100 QQU.TO at 20.00 CAD, sell 50 at 26.00 CAD (+300 realized), hold 50 marked at DEFAULT_ETF_PRICES['QQU.TO'] = 24.50 CAD
    trades = [
        {
            "trade_date": "2026-01-10",
            "account_bucket": "TFSA_SELF",
            "symbol": "QQU.TO",
            "action": "BUY",
            "shares": 100,
            "fill_price": 20.0,
            "currency": "CAD",
            "fx_rate_cad": 1.0,
            "commission_cad": 5.0,
            "followed_model": True,
        },
        {
            "trade_date": "2026-01-22",
            "account_bucket": "TFSA_SELF",
            "symbol": "QQU.TO",
            "action": "SELL",
            "shares": 50,
            "fill_price": 26.0,
            "currency": "CAD",
            "fx_rate_cad": 1.0,
            "commission_cad": 5.0,
            "followed_model": True,
        },
    ]
    for payload in trades:
        assert client.post("/api/ledger/executions", json=payload).status_code == 200

    res = client.get("/api/ledger/attribution?year=2026&initial_capital_cad=25000&use_live=false")
    assert res.status_code == 200
    data = res.json()
    # Realized: (26 - 20)*50 - 5 = 295.0 (buy comm factored into avg cost = (2000+5)/100 = 20.05 -> (26 - 20.05)*50 - 5 = 292.5)
    assert data["total_realized_pnl_cad"] == pytest.approx(292.5, abs=0.2)
    assert data["total_commissions_cad"] == pytest.approx(10.0, abs=0.01)
    assert len(data["open_positions"]) == 1
    assert data["open_positions"][0]["shares"] == pytest.approx(50.0)
    from backend.engines.too_busy_engine import TooBusyEngine

    assert data["open_positions"][0]["mark_price_cad"] == pytest.approx(TooBusyEngine.DEFAULT_ETF_PRICES["QQU.TO"])
    assert len(data["equity_curve"]) == 2
    assert len(data["monthly_retro"]) == 1
    assert data["monthly_retro"][0]["month"] == "2026-01"
    assert data["monthly_retro"][0]["trade_count"] == 2


def test_tc_751_05_cra_annual_tfsa_trade_counter_zones(client: TestClient, session: Session):
    """TC-751-05: CRA counter maps <=24 GREEN, 25-39 CAUTION, >=40 HIGH_CHURN_WARNING and excludes RRSP."""
    # Insert 10 RRSP trades + 12 TFSA_SELF + 12 TFSA_SPOUSE (=24 TFSA trades -> GREEN)
    for i in range(10):
        session.add(
            TradeExecutionLogDB(
                trade_date=f"2026-01-{(i % 28) + 1:02d}",
                account_bucket="RRSP",
                symbol="QLD",
                action="BUY",
                shares=10,
                fill_price=90.0,
                currency="USD",
                fx_rate_cad=1.35,
            )
        )
    for i in range(12):
        session.add(
            TradeExecutionLogDB(
                trade_date=f"2026-02-{(i % 28) + 1:02d}",
                account_bucket="TFSA_SELF",
                symbol="QQU.TO",
                action="BUY",
                shares=10,
                fill_price=24.0,
                currency="CAD",
                fx_rate_cad=1.0,
            )
        )
        session.add(
            TradeExecutionLogDB(
                trade_date=f"2026-03-{(i % 28) + 1:02d}",
                account_bucket="TFSA_SPOUSE",
                symbol="CGL.TO",
                action="BUY",
                shares=10,
                fill_price=28.0,
                currency="CAD",
                fx_rate_cad=1.0,
            )
        )
    session.commit()

    green = client.get("/api/ledger/attribution?year=2026").json()["cra_tfsa_counter"]
    assert green["tfsa_trade_count_ytd"] == 24
    assert green["rrsp_ytd"] == 10
    assert green["zone"] == "GREEN"

    # RRSP-filtered attribution should show 0 CRA TFSA risk count
    rrsp_view = client.get("/api/ledger/attribution?year=2026&account_bucket=RRSP").json()["cra_tfsa_counter"]
    assert rrsp_view["tfsa_trade_count_ytd"] == 0
    assert rrsp_view["zone"] == "GREEN"

    # Add 5 more TFSA_SELF trades -> 29 TFSA trades -> CAUTION
    for i in range(5):
        session.add(
            TradeExecutionLogDB(
                trade_date=f"2026-04-0{i + 1}",
                account_bucket="TFSA_SELF",
                symbol="QQU.TO",
                action="SELL",
                shares=5,
                fill_price=25.0,
                currency="CAD",
                fx_rate_cad=1.0,
            )
        )
    session.commit()
    caution = client.get("/api/ledger/attribution?year=2026").json()["cra_tfsa_counter"]
    assert caution["tfsa_trade_count_ytd"] == 29
    assert caution["zone"] == "CAUTION"

    # Add 11 more TFSA_SPOUSE trades -> 40 TFSA trades -> HIGH_CHURN_WARNING
    for i in range(11):
        session.add(
            TradeExecutionLogDB(
                trade_date=f"2026-05-{(i % 28) + 1:02d}",
                account_bucket="TFSA_SPOUSE",
                symbol="CBIL.TO",
                action="BUY",
                shares=10,
                fill_price=50.0,
                currency="CAD",
                fx_rate_cad=1.0,
            )
        )
    session.commit()
    high_churn = client.get("/api/ledger/attribution?year=2026").json()["cra_tfsa_counter"]
    assert high_churn["tfsa_trade_count_ytd"] == 40
    assert high_churn["zone"] == "HIGH_CHURN_WARNING"


def test_tc_751_06_behavioral_override_attribution(client: TestClient):
    """TC-751-06: Compares model-followed P&L vs manual override P&L (override_alpha_cad)."""
    payloads = [
        # Model-followed winner (+400 CAD)
        {
            "trade_date": "2026-03-01",
            "account_bucket": "TFSA_SELF",
            "symbol": "QQU.TO",
            "action": "BUY",
            "shares": 100,
            "fill_price": 22.0,
            "currency": "CAD",
            "fx_rate_cad": 1.0,
            "followed_model": True,
        },
        {
            "trade_date": "2026-03-10",
            "account_bucket": "TFSA_SELF",
            "symbol": "QQU.TO",
            "action": "SELL",
            "shares": 100,
            "fill_price": 26.0,
            "currency": "CAD",
            "fx_rate_cad": 1.0,
            "followed_model": True,
        },
        # Manual override loser (-250 CAD)
        {
            "trade_date": "2026-03-12",
            "account_bucket": "TFSA_SPOUSE",
            "symbol": "CGL.TO",
            "action": "BUY",
            "shares": 100,
            "fill_price": 29.0,
            "currency": "CAD",
            "fx_rate_cad": 1.0,
            "followed_model": False,
            "override_reason": "Panic chased intraday gold spike",
        },
        {
            "trade_date": "2026-03-15",
            "account_bucket": "TFSA_SPOUSE",
            "symbol": "CGL.TO",
            "action": "SELL",
            "shares": 100,
            "fill_price": 26.5,
            "currency": "CAD",
            "fx_rate_cad": 1.0,
            "followed_model": False,
            "override_reason": "Stop out after reversal",
        },
    ]
    for p in payloads:
        assert client.post("/api/ledger/executions", json=p).status_code == 200

    beh = client.get("/api/ledger/attribution?year=2026").json()["behavioral_attribution"]
    assert beh["followed_trades"] == 2
    assert beh["override_trades"] == 2
    assert beh["model_followed_pnl_cad"] == pytest.approx(400.0)
    assert beh["override_pnl_cad"] == pytest.approx(-250.0)
    assert beh["override_alpha_cad"] == pytest.approx(-650.0)


def test_tc_751_07_unified_family_risk_budget_and_breaches(client: TestClient, session: Session):
    """TC-751-07: Combines Tab 3 HOLDING stocks + Tab 2 index sleeve & detects barbell/beta breaches."""
    # Seed oversized NVDA holding: 100 shares @ $140 USD * 1.368 = ~19,152 CAD vs 20,000 CAD index sleeve (~48.9% weight)
    session.add(
        UserWatchlistDB(
            symbol="NVDA",
            company_name="NVIDIA Corp",
            bucket="HOLDING",
            buy_in_price=140.0,
            shares_held=100.0,
            portfolio_allocation_pct=15.0,
        )
    )
    session.commit()

    mock_regime = {
        "target_long_pct": 100.0,
        "vehicles": {"leverage": 2.0},
        "features": {"rvol_10_pct": 22.0},
    }
    with patch("backend.engines.too_busy_engine.TooBusyEngine.evaluate_live_regime", return_value=mock_regime):
        res = client.get(
            "/api/ledger/risk-budget?strategy_profile=PRISM_SHIELD_2X&index_equity_cad=20000&use_live=false"
        )
    assert res.status_code == 200
    budget = res.json()
    codes = {b["code"] for b in budget["breaches"]}
    assert "SINGLE_STOCK_OVER_4PCT" in codes
    assert "SATELLITES_OVER_20PCT" in codes
    assert budget["is_barbell_compliant"] is False
    assert budget["projected_1_5sigma_cad"] > 0.0
    assert budget["effective_ndx_beta"] > 0.0


def test_tc_751_08_barbell_alert_dispatch_and_scheduler_hook(client: TestClient, session: Session):
    """TC-751-08: POST /api/ledger/risk-budget/check-alert + daily scheduler hook dispatch mocked Discord & log DB."""
    session.add(
        PushAlertConfigDB(
            discord_webhook_url="https://discord.com/api/webhooks/123456/test-hook",
            is_discord_enabled=True,
            active_strategy_profile="PRISM_SHIELD_2X",
        )
    )
    session.add(
        UserWatchlistDB(
            symbol="NVDA",
            company_name="NVIDIA Corp",
            bucket="HOLDING",
            buy_in_price=150.0,
            shares_held=120.0,
        )
    )
    session.commit()

    mock_regime = {
        "target_long_pct": 100.0,
        "vehicles": {"leverage": 3.0},
        "features": {"rvol_10_pct": 24.0},
    }
    with (
        patch("backend.engines.too_busy_engine.TooBusyEngine.evaluate_live_regime", return_value=mock_regime),
        patch("backend.engines.too_busy_engine.TooBusyEngine.fetch_live_price", return_value=150.0),
        patch.object(PushNotifier, "send_portfolio_risk_alert", return_value={"success": True}) as mock_send,
    ):
        res = client.post(
            "/api/ledger/risk-budget/check-alert",
            json={"strategy_profile": "LEGACY_TQQQ_3X", "index_equity_cad": 20000.0, "beta_cap": 2.0, "lang": "en"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "breach_detected"
        assert body["dispatched"] is True
        assert mock_send.call_count == 1

        logs = session.exec(
            select(PriceAlertLogDB).where(PriceAlertLogDB.status == "RISK_GUARDRAIL_BREACH")
        ).all()
        assert len(logs) == 1
        assert logs[0].symbol == "BARBELL_RISK"

        # Also verify scheduler daily hook evaluates barbell risk budget
        engine_inst = PriceAlertEngine()
        with (
            patch.object(engine_inst, "evaluate_watchlist_alerts", new=AsyncMock(return_value=[])),
            patch.object(engine_inst, "evaluate_scheduled_triggers", return_value={"dispatched": []}),
        ):
            sched_out = asyncio.run(engine_inst.evaluate_scheduled_and_conditional_alerts(session))
            assert sched_out["barbell_risk_budget"]["status"] == "breach_detected"
            assert mock_send.call_count == 2
