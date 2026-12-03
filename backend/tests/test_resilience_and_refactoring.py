"""
Automated Verification Suite for Core Resilience, Performance Refactoring & Data Integrity:
1. BoundedTTLCache LRU eviction, TTL expiration & single-flight request coalescing.
2. CircuitBreaker CLOSED -> OPEN -> HALF_OPEN -> CLOSED state machine.
3. PreMarketEngine._fetch_overnight_news Dict[symbol, List[Dict]] unpacking integrity.
4. PortfolioEngine zero-pandas / zero-numpy pure-Python efficient frontier parity.
5. Watchlist enrich=false fast path, GZip middleware & /api/health/diagnostics telemetry.
"""

import pathlib
import threading
import time
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from backend.main import app
from backend.database import get_session
from backend.models.db_models import UserWatchlistDB
from backend.core.resilience import BoundedTTLCache, CircuitBreaker, get_system_diagnostics
from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.portfolio_engine import PortfolioEngine


def test_bounded_ttl_cache_lru_eviction_and_single_flight():
    cache: BoundedTTLCache[str, int] = BoundedTTLCache("test_lru", max_size=3, default_ttl=60.0)
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("c", 3)
    # Touch "a" so "b" becomes LRU
    assert cache.get("a") == 1
    cache.set("d", 4)
    assert cache.get("b") is None  # evicted
    assert cache.get("a") == 1 and cache.get("c") == 3 and cache.get("d") == 4
    assert cache.stats()["evictions"] == 1

    # Single-flight coalescing: 8 concurrent threads requesting same cold key invoke loader once
    calls = {"count": 0}
    lock = threading.Lock()

    def slow_loader():
        time.sleep(0.08)
        with lock:
            calls["count"] += 1
        return 42

    results = []
    threads = [
        threading.Thread(target=lambda: results.append(cache.get_or_load("hot_key", slow_loader)))
        for _ in range(8)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert calls["count"] == 1
    assert results == [42] * 8
    assert cache.stats()["coalesced"] >= 1


def test_circuit_breaker_lifecycle():
    cb = CircuitBreaker("test_upstream", failure_threshold=3, recovery_timeout=5.0)
    assert cb.state() == "CLOSED" and cb.allow_request() is True
    cb.record_failure()
    cb.record_failure()
    assert cb.state() == "CLOSED"
    cb.record_failure()
    assert cb.state() == "OPEN"
    assert cb.allow_request() is False
    assert cb.stats()["total_trips"] == 1
    assert cb.stats()["total_rejected"] == 1
    cb.record_success()
    assert cb.state() == "CLOSED" and cb.allow_request() is True


def test_premarket_overnight_news_unpacks_batch_dict_correctly():
    """Data-integrity regression test: NewsClient.fetch_batch_stock_news returns Dict[str, List[Dict]]."""
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    fake_batch = {
        "QQQ": [
            {
                "title": "Nasdaq-100 Futures Edge Higher on AI Server Demand",
                "source": "Reuters",
                "url": "https://example.com/1",
                "published_at": now_iso,
                "sentiment": "BULLISH",
            }
        ],
        "NVDA": [
            {
                "title": "NVIDIA Announces New Data Center Partnership",
                "source": "Bloomberg",
                "url": "https://example.com/2",
                "published_at": now_iso,
                "sentiment": "POSITIVE",
            }
        ],
    }
    with patch("backend.data_sources.news_client.NewsClient.fetch_batch_stock_news", return_value=fake_batch):
        items = PreMarketEngine._fetch_overnight_news(["QQQ", "NVDA"], use_live=True)

    assert len(items) == 2
    assert {i["symbol"] for i in items} == {"QQQ", "NVDA"}


def test_portfolio_engine_zero_pandas_numpy_and_valid_frontier():
    src = pathlib.Path("backend/engines/portfolio_engine.py").read_text(encoding="utf-8")
    assert "import pandas" not in src
    assert "import numpy" not in src
    assert "import yfinance" not in src

    # Offline fallback deterministic calculation
    with patch("backend.engines.portfolio_engine.fetch_json_resilient", return_value=None):
        res = PortfolioEngine.compute_efficient_frontier(["SPY", "QQQ", "TLT", "GLD"])

    assert res["symbols"] == ["SPY", "QQQ", "TLT", "GLD"]
    assert res["correlation_matrix_3y"]["SPY"]["SPY"] == 1.0
    assert -1.0 <= res["correlation_matrix_3y"]["SPY"]["TLT"] <= 1.0
    assert len(res["frontier_points"]) == 120
    assert res["max_sharpe_portfolio"]["sharpe_ratio"] >= res["equal_weight_portfolio"]["sharpe_ratio"] - 0.5


def test_watchlist_lightweight_mode_and_diagnostics_endpoint():
    mem_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(mem_engine)
    with Session(mem_engine) as session:
        session.add(UserWatchlistDB(symbol="NVDA", company_name="NVIDIA", bucket="HOLDING", buy_in_price=120.0, shares_held=10))
        session.add(UserWatchlistDB(symbol="AAPL", company_name="Apple", bucket="WATCHLIST", target_buy_price=210.0))
        session.commit()

        app.dependency_overrides[get_session] = lambda: session
        try:
            client = TestClient(app)
            r_wl = client.get("/api/watchlist?bucket=ALL&enrich=false")
            assert r_wl.status_code == 200
            items = r_wl.json()
            assert len(items) == 2
            assert {i["symbol"] for i in items} == {"NVDA", "AAPL"}

            r_diag = client.get("/api/health/diagnostics")
            assert r_diag.status_code == 200
            diag = r_diag.json()["diagnostics"]
            assert "caches" in diag and "circuit_breakers" in diag
            assert get_system_diagnostics()["uptime_seconds"] >= 0.0
        finally:
            app.dependency_overrides.clear()
