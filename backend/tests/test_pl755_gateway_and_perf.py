"""
Unified Market Data Gateway, Non-Blocking Event Loop & Backend Async Performance Tests (`PL-755`).
Covers Issues #176-#179 (TC-755-01 through TC-755-08).
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import time
from typing import Any, Dict, List

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from backend.core import market_time
from backend.core.resilience import BoundedTTLCache, get_system_diagnostics
from backend.data_sources.data_provider import DataProviderManager, data_provider_manager
from backend.data_sources.market_gateway import MarketDataGateway, _GATEWAY_CHART_CACHE
from backend.database import engine
from backend.engines import backtest_engine, recommendation_engine
from backend.engines.push_notifier import PushNotifier
from backend.engines.recommendation_engine import RecommendationEngine
from backend.engines.too_busy_engine import TooBusyEngine
from backend.main import app, _run_alert_cycle_sync, _run_universe_refresh_sync
from backend.models.db_models import (
    PriceAlertLogDB,
    PushAlertConfigDB,
    RecommendationSnapshotDB,
    TradeExecutionLogDB,
    UserWatchlistDB,
    get_utc_now,
)
from backend.services import execution_ledger_service, fx_service
from backend.services.alert_engine import alert_engine
from backend.services.notification_dispatcher import dispatcher


@pytest.fixture
def clean_pl755_state():
    """Isolates SQLite rows and in-memory caches for each PL-755 test case."""
    MarketDataGateway.clear_caches()
    with DataProviderManager._LOCK:
        DataProviderManager._CACHE.clear()
        DataProviderManager._CACHE_TIMESTAMPS.clear()
    with recommendation_engine._RECOMMENDATION_LOCK:
        recommendation_engine._MEM_RECOMMENDATION_CACHE.clear()
        recommendation_engine._SNAPSHOT_LAST_UPDATE.clear()
    with Session(engine) as session:
        session.exec(delete(UserWatchlistDB))
        session.exec(delete(PriceAlertLogDB))
        session.exec(delete(PushAlertConfigDB))
        session.exec(delete(TradeExecutionLogDB))
        session.commit()
    yield
    MarketDataGateway.clear_caches()
    with DataProviderManager._LOCK:
        DataProviderManager._CACHE.clear()
        DataProviderManager._CACHE_TIMESTAMPS.clear()
    with Session(engine) as session:
        session.exec(delete(UserWatchlistDB))
        session.exec(delete(PriceAlertLogDB))
        session.exec(delete(PushAlertConfigDB))
        session.exec(delete(TradeExecutionLogDB))
        session.commit()


def _sample_chart_payload(symbol: str = "NVDA", closes: List[float] | None = None) -> Dict[str, Any]:
    vals = closes or [110.0, 112.0, 115.0, 118.0, 120.0, 122.0]
    ts = [1700000000 + i * 86400 for i in range(len(vals))]
    return {
        "chart": {
            "result": [
                {
                    "meta": {
                        "symbol": symbol,
                        "regularMarketPrice": vals[-1],
                        "previousClose": vals[-2],
                        "currency": "USD",
                    },
                    "timestamp": ts,
                    "indicators": {
                        "quote": [
                            {
                                "open": [v * 0.99 for v in vals],
                                "high": [v * 1.01 for v in vals],
                                "low": [v * 0.98 for v in vals],
                                "close": vals,
                                "volume": [1_000_000 for _ in vals],
                            }
                        ]
                    },
                }
            ]
        }
    }


def test_tc_755_01_gateway_single_flight_and_cross_window_reuse(monkeypatch, clean_pl755_state):
    """TC-755-01: Single-flight coalescing + cross-window reuse + canonical market_time."""
    call_count = 0

    def _fake_fetch(url: str, **kwargs):
        nonlocal call_count
        call_count += 1
        time.sleep(0.05)
        return _sample_chart_payload("NVDA")

    monkeypatch.setattr("backend.data_sources.market_gateway.fetch_json_resilient", _fake_fetch)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(
            pool.map(
                lambda _: MarketDataGateway.fetch_chart("NVDA", range_str="1y", interval="1d"),
                range(8),
            )
        )
    assert all(isinstance(r, dict) for r in results)
    assert call_count == 1, f"Expected single-flight coalescing to execute 1 network call, got {call_count}"

    # Shorter daily windows on the same symbol reuse the cached 1y chart without extra HTTP calls
    chart_1mo = MarketDataGateway.fetch_chart("NVDA", range_str="1mo", interval="1d")
    chart_5d = MarketDataGateway.fetch_chart("NVDA", range_str="5d", interval="1d")
    assert chart_1mo is not None and chart_5d is not None
    assert MarketDataGateway.extract_closes(chart_5d)[-1] == 122.0
    assert call_count == 1

    # Shared market_time utilities sanity
    assert market_time.get_ny_tz() is not None
    assert market_time.is_us_market_holiday(date(2026, 12, 25)) is True
    assert market_time.is_ca_market_holiday(date(2026, 7, 1)) is True
    assert market_time.is_us_early_close_day(date(2026, 11, 27)) is True  # Friday after US Thanksgiving
    is_opex, is_quad = market_time.is_opex_day(date(2026, 12, 18))  # 3rd Friday of Dec
    assert is_opex is True and is_quad is True


def test_tc_755_02_unified_http_gateway_no_stray_yahoo_or_urlopen(monkeypatch, clean_pl755_state):
    """TC-755-02: Zero stray Yahoo v8 chart URLs or raw urlopen outside resilience/push_notifier."""
    backend_root = Path("backend")
    allowed_urlopen = {"resilience.py", "push_notifier.py"}
    allowed_yahoo_v8 = {"market_gateway.py"}

    stray_urlopen: List[str] = []
    stray_yahoo: List[str] = []
    for py_file in backend_root.rglob("*.py"):
        if "venv" in py_file.parts or "tests" in py_file.parts:
            continue
        text = py_file.read_text(encoding="utf-8")
        if "urllib.request.urlopen(" in text and py_file.name not in allowed_urlopen:
            stray_urlopen.append(str(py_file))
        # Ignore docstring mentions in data_provider header by checking actual code lines
        for idx, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if "query1.finance.yahoo.com/v8/finance/chart" in stripped and py_file.name not in allowed_yahoo_v8:
                if not stripped.startswith("`"):
                    stray_yahoo.append(f"{py_file}:{idx}")

    assert not stray_urlopen, f"Unexpected raw urllib.request.urlopen callers: {stray_urlopen}"
    assert not stray_yahoo, f"Unexpected direct Yahoo v8 URL callers: {stray_yahoo}"

    # Verify fx_service and TooBusyEngine route through MarketDataGateway
    seen_symbols: List[str] = []

    def _spy_chart(sym: str, **kwargs):
        seen_symbols.append(sym)
        return _sample_chart_payload(sym, [1.38, 1.385, 1.39])["chart"]["result"][0]

    monkeypatch.setattr(MarketDataGateway, "fetch_chart", _spy_chart)
    fx_service._FX_CACHE.invalidate()
    fx = fx_service.get_usdcad_rate(use_live=True, force_refresh=True)
    assert fx["provenance"] == "LIVE"
    assert fx["rate"] == 1.39
    assert "CAD=X" in seen_symbols

    res = TooBusyEngine._fetch_yahoo_chart_json("QQQ", "interval=1d&range=5d")
    assert isinstance(res, dict) and res.get("meta", {}).get("symbol") == "QQQ"


def test_tc_755_03_async_event_loop_non_blocking_alerts(monkeypatch, clean_pl755_state):
    """TC-755-03: Slow alert dispatch & /api/alerts/trigger-check never stall concurrent /api/health."""
    with Session(engine) as session:
        session.add(
            PushAlertConfigDB(
                discord_webhook_url="https://discord.com/api/webhooks/123456/fake",
                discord_enabled=True,
                is_active=True,
                active_strategy_profile="PRISM_SHIELD_2X",
            )
        )
        session.commit()

    def _slow_discord(**kwargs):
        time.sleep(0.35)
        return {"success": True, "status": 204}

    async def _slow_watchlist_eval(session: Session):
        time.sleep(0.35)
        return []

    monkeypatch.setattr(PushNotifier, "send_discord_alert", _slow_discord)
    monkeypatch.setattr(alert_engine, "evaluate_watchlist_alerts", _slow_watchlist_eval)

    async def _probe():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            async def _timed_health():
                t0 = time.perf_counter()
                resp = await ac.get("/api/health")
                return resp.status_code, time.perf_counter() - t0

            notify_task = asyncio.create_task(
                ac.post(
                    "/api/alerts/notify-falsification",
                    json={"symbol": "NVDA", "current_price": 95.0, "bottom_threshold": 100.0},
                )
            )
            trigger_task = asyncio.create_task(ac.post("/api/alerts/trigger-check"))
            await asyncio.sleep(0.03)
            health_results = await asyncio.gather(*[_timed_health() for _ in range(4)])
            notify_resp, trigger_resp = await asyncio.gather(notify_task, trigger_task)

        assert notify_resp.status_code == 200
        assert trigger_resp.status_code == 200
        assert all(code == 200 for code, _ in health_results)
        max_health_s = max(dt for _, dt in health_results)
        assert max_health_s < 0.15, f"Event loop blocked! Concurrent /api/health took {max_health_s:.3f}s"

        # Also ensure direct async dispatcher doesn't block a sibling coroutine
        tick_counter = 0

        async def _ticker():
            nonlocal tick_counter
            for _ in range(5):
                await asyncio.sleep(0.05)
                tick_counter += 1

        with Session(engine) as session:
            await asyncio.gather(
                dispatcher.dispatch_price_alert(
                    symbol="AAPL",
                    company_name="Apple Inc",
                    current_price=180.0,
                    target_buy_price=185.0,
                    session=session,
                ),
                _ticker(),
            )
        assert tick_counter >= 3, f"Dispatcher blocked asyncio loop (ticker ran only {tick_counter} times)"

    asyncio.run(_probe())


def test_tc_755_04_universe_refresh_scans_once_per_country(monkeypatch, clean_pl755_state):
    """TC-755-04: Universe background refresh scans US & CA once per country (2x instead of 6x)."""
    monkeypatch.setattr(recommendation_engine, "US_SECTOR_SYMBOLS", ["NVDA"])
    monkeypatch.setattr(recommendation_engine, "US_OVERALL_SYMBOLS", ["AAPL"])
    monkeypatch.setattr(recommendation_engine, "US_GOLD_SYMBOLS", ["AMD"])
    monkeypatch.setattr(recommendation_engine, "US_STOCK_SYMBOLS", ["NVDA", "AAPL", "AMD"])

    monkeypatch.setattr(recommendation_engine, "CA_SECTOR_SYMBOLS", ["SU.TO"])
    monkeypatch.setattr(recommendation_engine, "CA_OVERALL_SYMBOLS", ["RY.TO"])
    monkeypatch.setattr(recommendation_engine, "CA_GOLD_SYMBOLS", ["CLS.TO"])
    monkeypatch.setattr(recommendation_engine, "CA_STOCK_SYMBOLS", ["SU.TO", "RY.TO", "CLS.TO"])

    fetch_counts: Dict[str, int] = {}

    def _fake_stock_data(sym: str, force_refresh: bool = False):
        fetch_counts[sym] = fetch_counts.get(sym, 0) + 1
        is_ca = sym.endswith(".TO")
        return {
            "symbol": sym,
            "company_name": f"{sym} Corp",
            "market": "CA" if is_ca else "US",
            "currency": "CAD" if is_ca else "USD",
            "current_price": 100.0,
            "fifty_day_sma": 95.0,
            "two_hundred_day_sma": 90.0,
            "free_cash_flow": 1_000_000_000,
            "pe_ratio": 20.0,
            "is_valid": True,
        }

    monkeypatch.setattr(DataProviderManager, "get_stock_data", classmethod(lambda cls, sym, **kw: _fake_stock_data(sym)))
    monkeypatch.setattr(
        recommendation_engine,
        "_fetch_1y_daily_closes",
        lambda *a, **kw: [(f"2026-0{(i // 28) + 1}-{(i % 28) + 1:02d}", 90.0 + i) for i in range(40)],
    )

    _run_universe_refresh_sync()

    for sym in ["NVDA", "AAPL", "AMD", "SU.TO", "RY.TO", "CLS.TO"]:
        assert fetch_counts.get(sym) == 1, f"Expected 1 scan for {sym} across 3 langs, got {fetch_counts.get(sym)}"

    with Session(engine) as session:
        for country in ("US", "CA"):
            for lang in ("en", "zh", "hybrid"):
                rows = session.exec(
                    select(RecommendationSnapshotDB).where(
                        RecommendationSnapshotDB.country == country,
                        RecommendationSnapshotDB.lang == lang,
                    )
                ).all()
                assert len(rows) == 3, f"Missing persisted snapshot rows for {country}/{lang}"


def test_tc_755_05_bounded_ttl_cache_ttl_override_works(monkeypatch, clean_pl755_state):
    """TC-755-05: BoundedTTLCache.get(ttl_override=...) enforces custom TTL & bounded eviction."""
    now_ref = [1000.0]
    monkeypatch.setattr("backend.core.resilience.time.monotonic", lambda: now_ref[0])

    cache = BoundedTTLCache("unit_test_ttl", max_size=2, default_ttl=100.0)
    cache.set("k1", {"v": 1})
    now_ref[0] = 1010.0

    # Shorter ttl_override expires key before default_ttl (100s)
    assert cache.get("k1", ttl_override=5.0) is None
    # Key recreated and read with longer ttl_override survives past a short default_ttl
    short_cache = BoundedTTLCache("unit_test_ttl_short", max_size=2, default_ttl=5.0)
    short_cache.set("k2", {"v": 2})
    now_ref[0] = 1020.0
    assert short_cache.get("k2", ttl_override=30.0) == {"v": 2}
    assert short_cache.get("k2") is None

    # Eviction respects max_size=2
    bound = BoundedTTLCache("unit_test_bound", max_size=2, default_ttl=60.0)
    bound.set("a", 1)
    bound.set("b", 2)
    bound.set("c", 3)
    assert bound.stats()["size"] == 2
    assert bound.get("a") is None
    assert bound.get("b") == 2 and bound.get("c") == 3


def test_tc_755_06_recommendation_post_commit_cache_visibility(monkeypatch, clean_pl755_state):
    """TC-755-06: Failed SQLite commit never writes uncommitted snapshots into memory cache."""
    monkeypatch.setattr(recommendation_engine, "US_SECTOR_SYMBOLS", ["NVDA"])
    monkeypatch.setattr(recommendation_engine, "US_OVERALL_SYMBOLS", ["AAPL"])
    monkeypatch.setattr(recommendation_engine, "US_GOLD_SYMBOLS", ["AMD"])
    monkeypatch.setattr(recommendation_engine, "US_STOCK_SYMBOLS", ["NVDA", "AAPL", "AMD"])
    monkeypatch.setattr(
        recommendation_engine,
        "_fetch_1y_daily_closes",
        lambda *a, **kw: [(f"2026-0{(i // 28) + 1}-{(i % 28) + 1:02d}", 95.0 + i * 0.1) for i in range(30)],
    )
    monkeypatch.setattr(
        DataProviderManager,
        "get_stock_data",
        classmethod(
            lambda cls, sym, **kw: {
                "symbol": sym,
                "company_name": sym,
                "market": "US",
                "currency": "USD",
                "current_price": 120.0,
                "fifty_day_sma": 115.0,
                "two_hundred_day_sma": 100.0,
                "free_cash_flow": 500_000_000,
                "pe_ratio": 21.0,
                "is_valid": True,
            }
        ),
    )

    orig_commit = Session.commit
    monkeypatch.setattr(Session, "commit", lambda self: (_ for _ in ()).throw(RuntimeError("sqlite locked")))

    RecommendationEngine.refresh_stock_universe_job(force=True, lang="en", country="US")
    assert "US_en" not in recommendation_engine._MEM_RECOMMENDATION_CACHE
    assert "en" not in recommendation_engine._MEM_RECOMMENDATION_CACHE
    assert "US_en" not in recommendation_engine._SNAPSHOT_LAST_UPDATE

    # Restore real commit -> now memory cache updates cleanly
    monkeypatch.setattr(Session, "commit", orig_commit)
    payload = RecommendationEngine.refresh_stock_universe_job(force=True, lang="en", country="US")
    assert payload["country"] == "US"
    assert "US_en" in recommendation_engine._MEM_RECOMMENDATION_CACHE
    assert "US_en" in recommendation_engine._SNAPSHOT_LAST_UPDATE


def test_tc_755_07_bounded_caches_diagnostics_and_public_quote_api(monkeypatch, clean_pl755_state):
    """TC-755-07: DataProviderManager.get_cached_quote() & /api/health/diagnostics cache inventory."""
    with DataProviderManager._LOCK:
        DataProviderManager._CACHE["NVDA"] = {"symbol": "NVDA", "current_price": 145.5}
        DataProviderManager._CACHE_TIMESTAMPS["NVDA"] = time.time()

    copy_q = DataProviderManager.get_cached_quote("nvda")
    assert copy_q is not None and copy_q["current_price"] == 145.5
    copy_q["current_price"] = -999.0
    assert DataProviderManager.get_cached_quote("NVDA")["current_price"] == 145.5

    # Expired entry is filtered by get_cached_quote
    with DataProviderManager._LOCK:
        DataProviderManager._CACHE_TIMESTAMPS["NVDA"] = time.time() - (DataProviderManager._CACHE_TTL_SECONDS + 5)
    assert DataProviderManager.get_cached_quote("NVDA") is None

    # Historical backtest cache respects bound
    monkeypatch.setattr(backtest_engine, "_HISTORICAL_CACHE_MAX", 3)
    backtest_engine._HISTORICAL_CACHE.clear()
    for sym in ["T1", "T2", "T3", "T4", "T5"]:
        backtest_engine.BacktestEngine.get_symbol_annual_returns(sym, use_live_data=False)
    assert len(backtest_engine._HISTORICAL_CACHE) <= 3

    diag = get_system_diagnostics()
    assert "caches" in diag
    client = TestClient(app)
    resp = client.get("/api/health/diagnostics")
    assert resp.status_code == 200
    # Ensure lazy subsystems are loaded before diagnostics snapshot
    import backend.data_sources.news_client  # noqa: F401
    import backend.data_sources.sec_edgar_parser  # noqa: F401
    import backend.engines.pre_market_engine  # noqa: F401

    resp = client.get("/api/health/diagnostics")
    assert resp.status_code == 200
    diagnostics_body = resp.json()["diagnostics"]
    registered_names = {
        c["name"] for c in diagnostics_body.get("caches", []) if isinstance(c, dict) and "name" in c
    } | set(diagnostics_body.keys())
    for required_name in [
        "market_gateway_charts",
        "data_provider_caches",
        "sec_edgar_caches",
        "news_client_cache",
        "too_busy_auxiliary_caches",
        "backtest_historical_cache",
        "premarket_calendar",
    ]:
        assert required_name in registered_names, f"Missing diagnostics registration: {required_name}"


def test_tc_755_08_n1_elimination_sql_filters_and_parallel_sync_targets(monkeypatch, clean_pl755_state):
    """TC-755-08: Batch cooldown queries, SQL WHERE filters in ledger, and parallel sync-targets."""
    with Session(engine) as session:
        for idx, sym in enumerate(["NVDA", "AAPL", "MSFT", "GOOGL"]):
            session.add(
                UserWatchlistDB(
                    symbol=sym,
                    company_name=sym,
                    bucket="WATCHLIST",
                    target_buy_price=120.0,
                )
            )
            session.add(
                PriceAlertLogDB(
                    symbol=sym,
                    company_name=sym,
                    current_price=100.0,
                    target_buy_price=120.0,
                    status="BUY_TRIGGERED",
                    message="cooldown active",
                    triggered_at=get_utc_now(),
                )
            )
        session.add(
            TradeExecutionLogDB(
                trade_date="2026-06-10",
                symbol="QLD",
                action="BUY",
                shares=10,
                fill_price=80.0,
                currency="USD",
                account_bucket="TFSA_SELF",
                strategy_profile="PRISM_SHIELD_2X",
            )
        )
        session.add(
            TradeExecutionLogDB(
                trade_date="2025-11-01",
                symbol="GLD",
                action="BUY",
                shares=5,
                fill_price=240.0,
                currency="USD",
                account_bucket="RRSP",
                strategy_profile="TQQQ_SWING",
            )
        )
        session.commit()

    async def _mock_quote_async(sym: str):
        return {
            "symbol": sym,
            "current_price": 100.0,
            "fifty_day_sma": 110.0,
            "two_hundred_day_sma": 105.0,
            "historical_prices": [95.0] * 19 + [100.0],
        }

    monkeypatch.setattr(data_provider_manager, "get_stock_quote_async", _mock_quote_async)

    orig_exec = Session.exec
    alert_log_queries = 0

    def _counting_exec(self, stmt, *args, **kwargs):
        nonlocal alert_log_queries
        sql_txt = str(stmt)
        if "price_alert_logs" in sql_txt.lower() and sql_txt.lstrip().upper().startswith("SELECT"):
            alert_log_queries += 1
        return orig_exec(self, stmt, *args, **kwargs)

    monkeypatch.setattr(Session, "exec", _counting_exec)
    with Session(engine) as session:
        asyncio.run(alert_engine.evaluate_watchlist_items_alerts(session))
    monkeypatch.setattr(Session, "exec", orig_exec)
    assert alert_log_queries == 1, f"Expected 1 batched PriceAlertLogDB query, saw {alert_log_queries}"

    # Verify SQL WHERE filter pushdown returns exact filtered ledger rows
    with Session(engine) as session:
        res = execution_ledger_service.list_executions(
            session,
            account_bucket="TFSA_SELF",
            symbol="QLD",
            year=2026,
            strategy_profile="PRISM_SHIELD_2X",
        )
        assert len(res) == 1 and res[0]["symbol"] == "QLD"
        assert execution_ledger_service.list_executions(session, year=2025, account_bucket="TFSA_SELF") == []

    # Verify /api/watchlist/sync-targets runs concurrently rather than N sequential sleeps
    def _slow_sync_quote(sym: str):
        time.sleep(0.15)
        return {
            "symbol": sym,
            "current_price": 100.0,
            "fifty_day_sma": 95.0,
            "two_hundred_day_sma": 90.0,
            "dcf_fair_value": 130.0,
            "ideal_buy_range_min": 95.0,
            "ideal_buy_range_max": 115.0,
            "ideal_sell_range_min": 140.0,
        }

    monkeypatch.setattr(data_provider_manager, "get_stock_quote", _slow_sync_quote)
    client = TestClient(app)
    t0 = time.perf_counter()
    sync_resp = client.post("/api/watchlist/sync-targets")
    elapsed = time.perf_counter() - t0
    assert sync_resp.status_code == 200
    assert len(sync_resp.json()) == 4
    assert elapsed < 0.45, f"Expected parallel sync-targets (<0.45s), took {elapsed:.3f}s"
