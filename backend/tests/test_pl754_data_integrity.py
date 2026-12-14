"""
High-Rigor Data Integrity, Live FX Authority & State Sync Regression Tests (PL-754 / DI-01..DI-10).
"""

import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from backend.data_sources.data_provider import DataProviderManager, data_provider_manager
from backend.data_sources.fred_client import MacroDataClient
from backend.data_sources.sedar_parser import SEDARParser
from backend.database import engine
from backend.engines import macro_engine, too_busy_engine
from backend.engines.macro_engine import MacroEngine
from backend.engines.pricing_engine import PricingEngine
from backend.engines.push_notifier import PushNotifier
from backend.engines.recommendation_engine import RecommendationEngine
from backend.engines.too_busy_engine import TooBusyEngine
from backend.main import app
from backend.models.db_models import (
    DebateTranscriptDB,
    PriceAlertLogDB,
    PushAlertConfigDB,
    TradeExecutionLogDB,
    UserWatchlistDB,
)
from backend.routers import debate as debate_router
from backend.services import execution_ledger_service, fx_service
from backend.services.alert_engine import PriceAlertEngine
from backend.services.notification_dispatcher import NotificationDispatcher


@pytest.fixture
def clean_pl754_db():
    """Ensures isolated DB tables and caches for each PL-754 test case."""
    with Session(engine) as session:
        session.exec(delete(TradeExecutionLogDB))
        session.exec(delete(UserWatchlistDB))
        session.exec(delete(PriceAlertLogDB))
        session.exec(delete(PushAlertConfigDB))
        session.exec(delete(DebateTranscriptDB))
        session.commit()
    fx_service._FX_CACHE.invalidate()
    yield
    fx_service._FX_CACHE.invalidate()
    with Session(engine) as session:
        session.exec(delete(TradeExecutionLogDB))
        session.exec(delete(UserWatchlistDB))
        session.exec(delete(PriceAlertLogDB))
        session.exec(delete(PushAlertConfigDB))
        session.exec(delete(DebateTranscriptDB))
        session.commit()


# ---------------------------------------------------------------------------
# TC-754-01: Live CAD=X FX service provenance & GET /api/macro/fx-rate
# ---------------------------------------------------------------------------
def test_tc_754_01_fx_service_provenance_and_endpoint(monkeypatch, clean_pl754_db):
    offline = fx_service.get_usdcad_rate(use_live=False)
    assert offline["pair"] == "USD/CAD"
    assert offline["rate"] == pytest.approx(fx_service.DEFAULT_USDCAD_FALLBACK)
    assert offline["provenance"] == "FALLBACK_ESTIMATE"

    calls = {"count": 0}

    def _mock_fetch_json(url: str, **kwargs):
        calls["count"] += 1
        assert "CAD=X" in url
        return {
            "chart": {
                "result": [
                    {
                        "meta": {"regularMarketPrice": 1.4125},
                        "indicators": {"quote": [{"close": [1.410, 1.4125]}]},
                    }
                ]
            }
        }

    monkeypatch.setattr(fx_service, "fetch_json_resilient", _mock_fetch_json)

    live_res = fx_service.get_usdcad_rate(use_live=True, force_refresh=True)
    assert live_res["rate"] == pytest.approx(1.4125)
    assert live_res["provenance"] == "LIVE"
    assert calls["count"] == 1

    cached_res = fx_service.get_usdcad_rate(use_live=True, force_refresh=False)
    assert cached_res["rate"] == pytest.approx(1.4125)
    assert cached_res["provenance"] == "CACHED_LIVE"
    assert calls["count"] == 1

    client = TestClient(app)
    resp = client.get("/api/macro/fx-rate?use_live=true")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == "no-store"
    body = resp.json()
    assert body["pair"] == "USD/CAD"
    assert body["rate"] == pytest.approx(1.4125)
    assert body["provenance"] in ("LIVE", "CACHED_LIVE")


# ---------------------------------------------------------------------------
# TC-754-02: PricingEngine & ExecutionLedgerService consume live FX rate
# ---------------------------------------------------------------------------
def test_tc_754_02_pricing_and_ledger_consume_live_fx(monkeypatch, clean_pl754_db):
    monkeypatch.setattr(
        fx_service,
        "get_usdcad_rate",
        lambda use_live=None, force_refresh=False: {
            "pair": "USD/CAD",
            "rate": 1.425,
            "provenance": "LIVE",
            "as_of_utc": "2026-12-13T12:00:00Z",
        },
    )

    with Session(engine) as session:
        created = execution_ledger_service.create_execution(
            session,
            {
                "symbol": "AAPL",
                "action": "BUY",
                "shares": 10,
                "fill_price": 200.0,
                "account_bucket": "TFSA_SELF",
                "trade_date": "2026-12-13",
            },
        )
    assert created["currency"] == "USD"
    assert created["fx_rate_cad"] == pytest.approx(1.425)
    assert created["notional_cad"] == pytest.approx(10 * 200.0 * 1.425)

    stock_payload = {
        "symbol": "CNQ.TO",
        "market": "CA",
        "currency": "CAD",
        "financial_currency": "USD",
        "current_price": 45.0,
        "free_cash_flow": 5_000_000_000.0,
        "shares_outstanding": 2_000_000_000.0,
        "fifty_day_sma": 44.0,
        "two_hundred_day_sma": 42.0,
        "beta": 1.1,
    }
    pricing_live = PricingEngine.evaluate_pricing_and_entry_zone(stock_payload, lang="en")
    assert pricing_live.get("dcf_fair_value", 0) > 0


# ---------------------------------------------------------------------------
# TC-754-03: RecommendationEngine skips missing non-fallback symbols (no hash(symbol))
# ---------------------------------------------------------------------------
def test_tc_754_03_recommendation_engine_skips_missing_without_hash_seed(monkeypatch, clean_pl754_db):
    monkeypatch.setattr(
        MacroEngine,
        "analyze_macro_environment",
        classmethod(
            lambda cls, lang="en", country="US", **kw: {
                "cycle_stage": "Mid Expansion",
                "cycle_code": "MID_EXPANSION",
                "plain_explanation": "Growth expansion",
                "recommended_overweights": ["Technology"],
            }
        ),
    )
    monkeypatch.setattr("backend.data_sources.data_provider.FALLBACK_STOCK_DATA", {})
    monkeypatch.setattr(
        "backend.engines.recommendation_engine._fetch_1y_daily_closes",
        lambda sym, use_live=True: [],
    )
    monkeypatch.setattr(
        DataProviderManager,
        "get_stock_data",
        classmethod(
            lambda cls, sym, force_refresh=False: (
                {
                    "is_valid": True,
                    "symbol": "NVDA",
                    "company_name": "NVIDIA Corp",
                    "market": "US",
                    "currency": "USD",
                    "current_price": 135.0,
                    "fifty_day_sma": 130.0,
                    "two_hundred_day_sma": 115.0,
                    "free_cash_flow": 30_000_000_000.0,
                    "shares_outstanding": 24_500_000_000.0,
                    "revenue_growth": 0.55,
                    "pe_ratio": 42.0,
                }
                if sym == "NVDA"
                else None
            )
        ),
    )

    payload = RecommendationEngine.refresh_stock_universe_job(force=True, lang="en", country="US")
    all_syms = {
        s["symbol"]
        for bucket in (
            payload["sector_overweight_stocks"],
            payload["overall_recommended_stocks"],
            payload["gold_nugget_stocks"],
        )
        for s in bucket
    }
    assert all_syms == {"NVDA"}


# ---------------------------------------------------------------------------
# TC-754-04: TooBusyEngine price provenance + MacroEngine PARTIAL_FALLBACK
# ---------------------------------------------------------------------------
def test_tc_754_04_price_provenance_and_partial_fallback(monkeypatch):
    too_busy_engine._ETF_PRICE_CACHE.invalidate()
    macro_engine._QUANT_REGIME_CACHE.invalidate()

    px_off, prov_off = TooBusyEngine.fetch_live_price_with_provenance("QLD", use_live=False)
    assert px_off > 0
    assert prov_off == "FALLBACK_DEFAULT"

    def _partial_yahoo(symbol: str, query: str = "", timeout: float = 3.5, force_refresh: bool = False):
        if symbol in ("QLD", "^NDX"):
            return {
                "meta": {"regularMarketPrice": 112.34},
                "indicators": {"quote": [{"close": [110.0, 112.34]}]},
            }
        return None

    monkeypatch.setattr(TooBusyEngine, "_fetch_yahoo_chart_json", _partial_yahoo)
    px_live, prov_live = TooBusyEngine.fetch_live_price_with_provenance("QLD", use_live=True)
    assert px_live == pytest.approx(112.34)
    assert prov_live == "LIVE"

    px_cached, prov_cached = TooBusyEngine.fetch_live_price_with_provenance("QLD", use_live=True)
    assert px_cached == pytest.approx(112.34)
    assert prov_cached == "CACHED_LIVE"

    regime = MacroEngine.get_quant_regime(use_live=True, force_refresh=True, lang="en")
    assert regime["source"] == "PARTIAL_FALLBACK"
    assert 0 < regime["live_assets_count"] < regime["total_assets_count"]


# ---------------------------------------------------------------------------
# TC-754-05: SEDAR & FRED static/estimated provenance honesty
# ---------------------------------------------------------------------------
def test_tc_754_05_sedar_and_fred_provenance(monkeypatch):
    monkeypatch.setattr(
        fx_service,
        "get_usdcad_rate",
        lambda use_live=None, force_refresh=False: {
            "pair": "USD/CAD",
            "rate": 1.401,
            "provenance": "LIVE",
            "as_of_utc": "2026-12-13T12:00:00Z",
        },
    )
    sedar = SEDARParser.extract_sedar_metrics("SU.TO")
    assert sedar["source_mode"] == "ESTIMATED_FALLBACK"
    assert sedar["historical_5yr_filings_parsed"] is False

    fred = MacroDataClient.get_latest_macro_data()
    assert fred["source_mode"] == "STATIC_POLICY_BENCHMARK"
    assert fred["fx_provenance"] == "LIVE"
    assert fred["ca_macro"]["usdcad_exchange_rate"] == pytest.approx(1.401)


# ---------------------------------------------------------------------------
# TC-754-06: Watchlist HOLDING <-> TradeExecutionLogDB atomic sync + reconcile
# ---------------------------------------------------------------------------
def test_tc_754_06_watchlist_ledger_atomic_sync_and_reconcile(monkeypatch, clean_pl754_db):
    monkeypatch.setattr(
        fx_service,
        "get_usdcad_rate",
        lambda use_live=None, force_refresh=False: {
            "pair": "USD/CAD",
            "rate": 1.385,
            "provenance": "LIVE",
            "as_of_utc": "2026-12-13T12:00:00Z",
        },
    )
    with Session(engine) as session:
        session.add(
            UserWatchlistDB(
                symbol="QLD",
                company_name="ProShares Ultra QQQ",
                bucket="WATCHLIST",
                target_buy_price=90.0,
            )
        )
        session.add(
            UserWatchlistDB(
                symbol="CGL.TO",
                company_name="iShares Gold Bullion ETF",
                bucket="HOLDING",
                buy_in_price=24.0,
                shares_held=50.0,
            )
        )
        session.commit()

    client = TestClient(app)

    buy_resp = client.post(
        "/api/watchlist/set-bucket",
        json={
            "symbol": "QLD",
            "bucket": "HOLDING",
            "buy_in_price": 95.5,
            "shares_held": 20.0,
            "record_to_ledger": True,
            "account_bucket": "TFSA_SELF",
        },
    )
    assert buy_resp.status_code == 200

    sell_resp = client.post(
        "/api/watchlist/sell-holding",
        json={
            "symbol": "QLD",
            "sell_off_price": 105.0,
            "sell_off_date": "2026-12-13",
            "post_sell_bucket": "TRADING_SOLD",
            "record_to_ledger": True,
            "account_bucket": "TFSA_SELF",
        },
    )
    assert sell_resp.status_code == 200

    with Session(engine) as session:
        logs = session.exec(
            select(TradeExecutionLogDB).where(TradeExecutionLogDB.symbol == "QLD").order_by(TradeExecutionLogDB.id.asc())
        ).all()
    assert len(logs) == 2
    assert logs[0].action == "BUY"
    assert logs[0].shares == pytest.approx(20.0)
    assert logs[0].fill_price == pytest.approx(95.5)
    assert logs[0].fx_rate_cad == pytest.approx(1.385)
    assert logs[1].action == "SELL"
    assert logs[1].shares == pytest.approx(20.0)
    assert logs[1].fill_price == pytest.approx(105.0)

    rec1 = client.post("/api/ledger/reconcile-holdings?account_bucket=TFSA_SELF")
    assert rec1.status_code == 200
    assert rec1.json()["inserted_count"] == 1
    assert rec1.json()["items"][0]["symbol"] == "CGL.TO"

    rec2 = client.post("/api/ledger/reconcile-holdings?account_bucket=TFSA_SELF")
    assert rec2.status_code == 200
    assert rec2.json()["inserted_count"] == 0
    assert rec2.json()["skipped_count"] == 1


# ---------------------------------------------------------------------------
# TC-754-07: PATCH /api/push-alerts/strategy persists & rejects invalid
# ---------------------------------------------------------------------------
def test_tc_754_07_patch_push_alert_strategy(clean_pl754_db):
    client = TestClient(app)
    ok_resp = client.patch("/api/push-alerts/strategy", json={"strategy_profile": "TOO_BUSY_3X_GROWTH"})
    assert ok_resp.status_code == 200
    assert ok_resp.json()["active_strategy_profile"] == "TOO_BUSY_3X_GROWTH"

    with Session(engine) as session:
        cfg = session.exec(select(PushAlertConfigDB)).first()
        assert cfg is not None
        assert cfg.active_strategy_profile == "TOO_BUSY_3X_GROWTH"

    bad_resp = client.patch("/api/push-alerts/strategy", json={"strategy_profile": "NONEXISTENT_STRAT"})
    assert bad_resp.status_code == 422


# ---------------------------------------------------------------------------
# TC-754-08: /api/alerts/history immutability, live_price, BARBELL_RISK skip & limit
# ---------------------------------------------------------------------------
def test_tc_754_08_alerts_history_immutable_and_skips_system_symbols(monkeypatch, clean_pl754_db):
    base_time = datetime.now(timezone.utc)
    with Session(engine) as session:
        session.add(
            PriceAlertLogDB(
                symbol="NVDA",
                company_name="NVIDIA",
                current_price=100.0,
                target_buy_price=95.0,
                notification_channel="IN_APP",
                status="SENT",
                message="Historical buy zone",
                triggered_at=base_time - timedelta(minutes=2),
            )
        )
        session.add(
            PriceAlertLogDB(
                symbol="BARBELL_RISK",
                company_name="Unified Family Risk Budget",
                current_price=1.32,
                target_buy_price=1.20,
                notification_channel="IN_APP",
                status="RISK_GUARDRAIL_BREACH",
                message="Beta breach",
                triggered_at=base_time - timedelta(minutes=1),
            )
        )
        session.add(
            PriceAlertLogDB(
                symbol="AAPL",
                company_name="Apple",
                current_price=190.0,
                target_buy_price=185.0,
                notification_channel="IN_APP",
                status="SENT",
                message="AAPL alert",
                triggered_at=base_time,
            )
        )
        session.commit()

    def _mock_quote(cls, sym: str, force_refresh: bool = False):
        if sym == "BARBELL_RISK":
            raise AssertionError("BARBELL_RISK must never trigger live stock quote lookup")
        return {"current_price": 140.0 if sym == "NVDA" else 210.0}

    monkeypatch.setattr(DataProviderManager, "get_stock_data", classmethod(_mock_quote))

    client = TestClient(app)
    resp = client.get("/api/alerts/history?limit=10")
    assert resp.status_code == 200
    rows = {r["symbol"]: r for r in resp.json()}

    assert rows["NVDA"]["current_price"] == pytest.approx(100.0)
    assert rows["NVDA"]["target_buy_price"] == pytest.approx(95.0)
    assert rows["NVDA"]["live_price"] == pytest.approx(140.0)
    assert rows["BARBELL_RISK"]["live_price"] is None

    limited = client.get("/api/alerts/history?limit=2")
    assert limited.status_code == 200
    assert len(limited.json()) == 2


# ---------------------------------------------------------------------------
# TC-754-09: PushNotifier exit-rule parity with adaptive falsification floor
# ---------------------------------------------------------------------------
def test_tc_754_09_push_notifier_exit_rule_parity(monkeypatch, clean_pl754_db):
    posted = []
    webhook = "https://discord.com/api/webhooks/1234567890/fake-token-for-unit-test"

    class _FakeUrlopenResp:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def getcode(self):
            return 204

    def _mock_urlopen(req, timeout=8):
        posted.append(req.data.decode("utf-8"))
        return _FakeUrlopenResp()

    monkeypatch.setattr("urllib.request.urlopen", _mock_urlopen)

    with Session(engine) as session:
        session.add(
            UserWatchlistDB(
                symbol="QLD",
                company_name="ProShares Ultra QQQ",
                bucket="HOLDING",
                buy_in_price=90.0,
                shares_held=20.0,
                target_sell_price=120.0,
            )
        )
        session.commit()

    live_px = {"val": 92.0}
    monkeypatch.setattr(
        DataProviderManager,
        "get_stock_data",
        classmethod(
            lambda cls, sym, force_refresh=False: {
                "is_valid": True,
                "symbol": sym,
                "company_name": "ProShares Ultra QQQ",
                "current_price": live_px["val"],
                "fifty_day_sma": 95.0,
                "two_hundred_day_sma": 110.0,
                "currency": "USD",
            }
        ),
    )

    # Bought at $90 while 200D SMA is $110 -> adaptive floor anchors below buy-in (no false Day-0 breakdown)
    res_safe = PushNotifier.send_sell_danger_alert(webhook, sell_stocks=None, lang="en")
    assert res_safe.get("success") is True
    assert res_safe.get("skipped") is True
    assert len(posted) == 0

    # Dropping below adaptive floor ($86.4) & hard stop-loss fires exit alert
    live_px["val"] = 82.0
    res_stop = PushNotifier.send_sell_danger_alert(webhook, sell_stocks=None, lang="en")
    assert res_stop.get("success") is True
    assert len(posted) == 1
    assert "Breached adaptive exit floor" in posted[0]

    # Buy alert deep link must point to valid ?tab=portfolio (not removed ?tab=radar)
    res_buy = PushNotifier.send_bundled_buy_alert(
        webhook,
        buy_stocks=[{
            "symbol": "QLD",
            "company_name": "ProShares Ultra QQQ",
            "current_price": 88.0,
            "target_buy_price": 90.0,
            "dcf_fair_value": 100.0,
            "mos_pct": 12.0,
            "discount_pct": 2.2,
            "currency": "USD",
            "trend_state": "WARM",
            "batting_zone": "RIGHT_SIDE",
            "starter_cap": "2.0%–4.0%",
        }],
        lang="en",
    )
    assert res_buy.get("success") is True
    assert "tab=portfolio" in posted[1]
    assert "tab=radar" not in posted[1]


# ---------------------------------------------------------------------------
# TC-754-10: Cooldown commits only after delivery; DELIVERY_FAILED permits retry
# ---------------------------------------------------------------------------
def test_tc_754_10_delivery_failed_allows_retry_within_cooldown(monkeypatch, clean_pl754_db):
    with Session(engine) as session:
        session.add(
            PushAlertConfigDB(
                is_discord_enabled=True,
                discord_webhook_url="https://discord.com/api/webhooks/1234567890/fake-token",
            )
        )
        session.add(
            UserWatchlistDB(
                symbol="MSFT",
                company_name="Microsoft",
                bucket="WATCHLIST",
                target_buy_price=400.0,
            )
        )
        session.commit()

    async def _mock_async_quote(sym: str, **kwargs):
        return {
            "is_valid": True,
            "symbol": sym,
            "company_name": "Microsoft",
            "current_price": 390.0,
            "fifty_day_sma": 380.0,
            "two_hundred_day_sma": 350.0,
            "free_cash_flow": 60_000_000_000.0,
            "shares_outstanding": 7_400_000_000.0,
            "rsi_14": 48.0,
        }

    monkeypatch.setattr(data_provider_manager, "get_stock_quote_async", _mock_async_quote)
    monkeypatch.setattr(
        PricingEngine,
        "evaluate_pricing_and_entry_zone",
        classmethod(lambda cls, q, **kw: {"ideal_buy_range_max": 420.0}),
    )

    should_fail = {"val": True}

    async def _mock_dispatch(self, **kwargs):
        if should_fail["val"]:
            return {"discord_dispatch": {"success": False, "error": "webhook 500"}}
        return {"discord_dispatch": {"success": True}}

    monkeypatch.setattr(NotificationDispatcher, "dispatch_price_alert", _mock_dispatch)

    eng = PriceAlertEngine()
    monkeypatch.setattr(
        eng,
        "evaluate_symbol_trend_temperature",
        lambda q: {"is_right_side": True, "state": "WARM"},
    )

    with Session(engine) as session:
        triggered_1 = asyncio.run(eng.evaluate_watchlist_alerts(session))
        assert len(triggered_1) == 1
        row_1 = session.get(PriceAlertLogDB, triggered_1[0]["log_id"])
        assert row_1 is not None and row_1.status == "DELIVERY_FAILED"

        should_fail["val"] = False
        triggered_2 = asyncio.run(eng.evaluate_watchlist_alerts(session))
        assert len(triggered_2) == 1
        row_2 = session.get(PriceAlertLogDB, triggered_2[0]["log_id"])
        assert row_2 is not None and row_2.status == "BUY_TRIGGERED"

        # Within cooldown after BUY_TRIGGERED, third tick is suppressed
        triggered_3 = asyncio.run(eng.evaluate_watchlist_alerts(session))
        assert len(triggered_3) == 0


# ---------------------------------------------------------------------------
# TC-754-11: Word-boundary sentiment regex prevents substring false positives
# ---------------------------------------------------------------------------
def test_tc_754_11_sentiment_word_boundary_precision(monkeypatch):
    too_busy_engine._MARKET_NEWS_CACHE.clear()
    payload = json.dumps(
        {
            "news": [
                {
                    "title": "US inflation rises in Asia as stocks slump in China",
                    "publisher": "Reuters",
                    "link": "https://example.com/news-1",
                    "providerPublishTime": 1797163200,
                },
                {
                    "title": "US industrial giant in buyback discussions",
                    "publisher": "MarketWatch",
                    "link": "https://example.com/news-2",
                    "providerPublishTime": 1797163200,
                },
            ]
        }
    ).encode("utf-8")

    class _FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return payload

    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **kw: _FakeResp())

    items = TooBusyEngine.fetch_market_news(use_live=True, force_refresh=True)
    assert len(items) == 2
    assert items[0]["sentiment"] == "CAUTION"
    # "US" and "in" and "buyback" must NOT falsely trigger word-boundary "buy" / "gains"
    assert items[1]["sentiment"] == "NEUTRAL"


# ---------------------------------------------------------------------------
# TC-754-12: debate.py closes owned DB Session & PricingChart has zero Math.sin
# ---------------------------------------------------------------------------
def test_tc_754_12_debate_session_cleanup_and_no_synthetic_chart(monkeypatch):
    mock_session = MagicMock()
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_session
    mock_cm.__exit__.return_value = False

    monkeypatch.setattr(debate_router, "Session", lambda eng: mock_cm)
    monkeypatch.setattr(
        debate_router,
        "_run_debate_for_ticker",
        lambda ticker, lang="en", force_refresh=False: {
            "symbol": ticker,
            "bull_argument": {"key_points": ["Strong moat"]},
            "bear_argument": {"key_points": ["High multiple"]},
            "cio_verdict": {"verdict": "HOLD", "risk_reward_ratio": 1.8, "judge_summary": "Balanced"},
            "provenance": {"source_mode": "LIVE"},
        },
    )

    out = debate_router.run_and_save_debate("NVDA", lang="en", force_refresh=False, session=None)
    assert out["symbol"] == "NVDA"
    assert mock_cm.__enter__.called
    assert mock_cm.__exit__.called
    assert mock_session.commit.called

    pricing_chart = (
        Path(__file__).resolve().parents[2] / "frontend" / "src" / "components" / "PricingChart.tsx"
    ).read_text(encoding="utf-8")
    assert "Math.sin" not in pricing_chart
    assert "Math.cos" not in pricing_chart


# ---------------------------------------------------------------------------
# TC-754-13: Macro paired US/CA tickers, Watchlist symbol validation & Sniper MtM
# ---------------------------------------------------------------------------
def test_tc_754_13_ux_defects_macro_tickers_and_symbol_validation(monkeypatch, clean_pl754_db):
    from backend.services.stock_pick_scorecard import capture_daily_sniper_picks, get_stock_pick_scorecard_summary

    regime = MacroEngine.get_quant_regime(use_live=False, force_refresh=True, lang="en")
    matrix = {r["symbol"]: r for r in regime["cross_asset_matrix"]}
    assert "GLD" in matrix
    assert "CGL.TO" in matrix["GLD"]["tickers_ca"]
    assert "QQC.TO" in matrix["^NDX"]["tickers_ca"]

    client = TestClient(app)
    bad = client.get("/api/watchlist/validate-symbol?symbol=ZZZFAKE999")
    assert bad.status_code == 200
    assert bad.json()["valid"] is False

    bad_post = client.post(
        "/api/watchlist/set-bucket",
        json={"symbol": "ZZZFAKE999", "bucket": "WATCHLIST", "validate_symbol": True},
    )
    assert bad_post.status_code == 400

    ok_val = client.get("/api/watchlist/validate-symbol?symbol=NVDA")
    assert ok_val.status_code == 200
    assert ok_val.json()["valid"] is True
    assert ok_val.json()["current_price"] > 0

    with Session(engine) as session:
        cap = capture_daily_sniper_picks(
            session,
            recommendations_payload={
                "sector_overweight_stocks": [],
                "overall_recommended_stocks": [
                    {
                        "symbol": "NVDA",
                        "company_name": "NVIDIA Corp",
                        "action_status": "IN_BUY_ZONE",
                        "batting_zone": "RIGHT_SIDE",
                        "current_price": 120.0,
                        "currency": "USD",
                    }
                ],
                "gold_nugget_stocks": [],
            },
            country="US",
            pick_date="2026-12-10",
            use_live=False,
        )
        assert cap["captured_count"] == 1
        sc = get_stock_pick_scorecard_summary(session, country="US")
        assert sc["snapshots"][0]["days_elapsed"] >= 0


# ---------------------------------------------------------------------------
# TC-754-14: EOD calibrated VXN/VIX thresholds + Cash % + PreMarket 0.5-sigma insights
# ---------------------------------------------------------------------------
def test_tc_754_14_eod_cash_waterfall_and_premarket_half_sigma_insights(clean_pl754_db):
    from backend.engines.too_busy_engine import TooBusyEngine
    from backend.models.db_models import PreMarketSnapshotDB
    from backend.services.pre_market_scorecard import get_scorecard_summary

    assert TooBusyEngine.VOL_THROTTLE_VXN_THRESHOLD == 28.0
    assert TooBusyEngine.VOL_THROTTLE_VIX_THRESHOLD == 23.0
    assert TooBusyEngine.BELOW_50D_EXTREME_VXN_CAP_THRESHOLD == 32.0
    assert TooBusyEngine.BELOW_50D_EXTREME_VIX_CAP_THRESHOLD == 27.0

    bt = TooBusyEngine.run_backtest(
        horizon="16Y_POST_2010",
        strategy_mode="TOO_BUSY_LONG_ONLY",
        strategy_profile="PRISM_SHIELD_2X",
        profit_lock_mode="BALANCED",
        use_live=False,
    )
    pl_labels = [row["label_en"] for row in bt["profit_lock_comparison"]]
    assert any("T1 +15% / T2 +30%" in lbl for lbl in pl_labels)
    prof_rows = {row["strategy_profile"]: row for row in bt["strategy_profile_comparison"]}
    assert "avg_cash_pct" in prof_rows["PRISM_SHIELD_2X"]
    assert prof_rows["PRISM_SHIELD_2X"]["avg_cash_pct"] > 0

    now_utc = datetime.now(timezone.utc)
    today_str = now_utc.date().isoformat()
    with Session(engine) as session:
        for i, close_p in enumerate((100.4, 100.8, 104.0)):
            d_str = (now_utc.date() - timedelta(days=i + 1)).isoformat()
            session.add(
                PreMarketSnapshotDB(
                    snapshot_date=d_str,
                    market="US",
                    symbol="QLD",
                    is_leveraged_index=True,
                    captured_at_et=f"{d_str} 09:20:00 ET",
                    ref_price=100.0,
                    expected_low=98.0,
                    expected_high=102.0,
                    stress_low=97.0,
                    stretch_high=103.0,
                    em_1sigma_pct=2.0,
                    realized_close=close_p,
                    realized_move_pct=round(close_p - 100.0, 2),
                    close_in_expected_range=(98.0 <= close_p <= 102.0),
                    close_in_stress_range=(97.0 <= close_p <= 103.0),
                    intraday_contained_1sigma=(98.0 <= close_p <= 102.0),
                    scored_at=now_utc,
                )
            )
        session.commit()
        pm = get_scorecard_summary(session, market="US", days=30)
        assert pm["summary"]["target_half_sigma_pct"] == 38.3
        # 2/3 closes (100.4, 100.8) fall inside +/-0.5*2.0% = +/-1.0% of 100.0 -> 66.7%
        assert pm["summary"]["close_hit_rate_half_sigma_pct"] == pytest.approx(66.7)
        assert len(pm["summary"]["insights"]) >= 2
