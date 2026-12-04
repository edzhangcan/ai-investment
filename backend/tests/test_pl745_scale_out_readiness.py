"""
Verification Suite for EPIC 31 / PL-745 (Scale-Out Architecture Phase 2):
  - PL-745.1: MarketPreWarmer phase detection, thread-offloaded warming & CircuitBreaker skip guard
  - PL-745.2: create_ttl_cache (memory vs RedisTTLCache), NX PX single-flight coalescing, outage fallback & EventBus SSE
  - PL-745.3: build_db_engine (SQLite WAL vs PostgreSQL QueuePool), sqlalchemy.inspect migrations & sanitized diagnostics
"""

from __future__ import annotations

import asyncio
import datetime
import json
import sys
import threading
import time
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from backend.core.event_bus import InMemoryEventBus, RedisPubSubEventBus
from backend.core.redis_cache import RedisTTLCache
from backend.core.resilience import BoundedTTLCache, create_ttl_cache, get_circuit_breaker
from backend.database import _normalize_column_ddl, build_db_engine, ensure_schema_migrations
from backend.main import app
from backend.services.market_prewarmer import MarketPreWarmer

_ET = ZoneInfo("America/New_York")


class _FakeRedis:
    """In-memory Redis double supporting get, set(ex, nx, px), delete, eval, scan_iter, and publish/pubsub."""

    def __init__(self, fail_mode: bool = False) -> None:
        self._lock = threading.RLock()
        self._kv: Dict[str, Any] = {}
        self._ttls: Dict[str, Optional[int]] = {}
        self._channels: Dict[str, List[str]] = {}
        self.fail_mode = fail_mode

    def ping(self) -> bool:
        if self.fail_mode:
            raise ConnectionError("Simulated Redis outage")
        return True

    def get(self, key: str) -> Optional[str]:
        if self.fail_mode:
            raise ConnectionError("Simulated Redis outage")
        with self._lock:
            return self._kv.get(key)

    def set(self, key: str, value: str, ex: Optional[int] = None, nx: bool = False, px: Optional[int] = None) -> bool:
        if self.fail_mode:
            raise ConnectionError("Simulated Redis outage")
        with self._lock:
            if nx and key in self._kv:
                return False
            self._kv[key] = value
            self._ttls[key] = ex if ex is not None else px
            return True

    def delete(self, *keys: str) -> int:
        if self.fail_mode:
            raise ConnectionError("Simulated Redis outage")
        removed = 0
        with self._lock:
            for k in keys:
                if k in self._kv:
                    del self._kv[k]
                    removed += 1
        return removed

    def eval(self, script: str, numkeys: int, key: str, token: str) -> int:
        with self._lock:
            if self._kv.get(key) == token:
                del self._kv[key]
                return 1
            return 0

    def scan_iter(self, match: str = "*"):
        prefix = match.rstrip("*")
        with self._lock:
            return [k for k in self._kv if k.startswith(prefix)]

    def publish(self, channel: str, message: str) -> int:
        with self._lock:
            self._channels.setdefault(channel, []).append(message)
            return 1

    def pubsub(self):
        return _FakePubSub(self)


class _FakePubSub:
    def __init__(self, parent: _FakeRedis) -> None:
        self._parent = parent
        self._subs: List[str] = []

    def subscribe(self, *channels: str) -> None:
        self._subs.extend(channels)

    def get_message(self, ignore_subscribe_messages: bool = True, timeout: float = 0.25):
        with self._parent._lock:
            for ch in self._subs:
                q = self._parent._channels.get(ch)
                if q:
                    return {"type": "message", "channel": ch, "data": q.pop(0)}
        return None

    def close(self) -> None:
        pass


def test_market_prewarmer_phases_and_breaker_guard():
    called: List[str] = []
    warmer = MarketPreWarmer(
        markets=["US"],
        loaders={
            "premarket": lambda m: called.append(f"premarket:{m}"),
            "regime": lambda m: called.append(f"regime:{m}"),
            "futures_gap": lambda: called.append("futures_gap"),
            "macro": lambda m: called.append(f"macro:{m}"),
        },
    )

    pre_dt = datetime.datetime(2026, 12, 2, 8, 45, tzinfo=_ET)   # Wed 08:45 ET
    reg_dt = datetime.datetime(2026, 12, 2, 11, 15, tzinfo=_ET)  # Wed 11:15 ET
    sat_dt = datetime.datetime(2026, 12, 5, 11, 15, tzinfo=_ET)  # Sat
    hol_dt = datetime.datetime(2026, 12, 25, 11, 15, tzinfo=_ET) # Christmas Day

    assert warmer.determine_market_phase(pre_dt) == "PRE_MARKET"
    assert warmer.determine_market_phase(reg_dt) == "REGULAR_HOURS"
    assert warmer.determine_market_phase(sat_dt) == "OFF_HOURS"
    assert warmer.determine_market_phase(hol_dt) == "OFF_HOURS"

    breaker = get_circuit_breaker("yahoo_chart")
    breaker.record_success()

    res_pre = asyncio.run(warmer.run_once(now_et=pre_dt))
    assert res_pre["status"] == "ok"
    assert "premarket:US" in called and "futures_gap" in called

    called.clear()
    res_reg = asyncio.run(warmer.run_once(now_et=reg_dt))
    assert res_reg["status"] == "ok"
    assert "regime:US" in called and "macro:US" in called

    # Open circuit breaker -> prewarmer must skip cleanly
    for _ in range(breaker.failure_threshold):
        breaker.record_failure()
    assert breaker.state() == "OPEN"
    res_skip = asyncio.run(warmer.run_once(now_et=reg_dt))
    assert res_skip["status"] == "skipped_breaker_open"
    assert warmer.skipped_breaker_open >= 1
    breaker.record_success()


def test_create_ttl_cache_memory_and_redis_single_flight_and_fallback():
    mem = create_ttl_cache("pl745_mem_test", max_size=32, default_ttl=60.0, backend="memory")
    assert isinstance(mem, BoundedTTLCache)
    assert "redis" not in sys.modules

    fake_redis = _FakeRedis()
    rcache: RedisTTLCache[str, Dict[str, Any]] = create_ttl_cache(
        "pl745_redis_test",
        max_size=32,
        default_ttl=60.0,
        backend="redis",
        redis_client=fake_redis,
    )
    assert isinstance(rcache, RedisTTLCache)

    load_count = {"n": 0}

    def _slow_loader() -> Dict[str, Any]:
        load_count["n"] += 1
        time.sleep(0.12)
        return {"value": 42}

    results: List[Optional[Dict[str, Any]]] = []
    threads = [
        threading.Thread(target=lambda: results.append(rcache.get_or_load("k1", _slow_loader)))
        for _ in range(4)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert load_count["n"] == 1
    assert results == [{"value": 42}] * 4
    # Explicit TTL set on Redis key
    assert fake_redis._ttls[rcache._rkey("k1")] == 60

    # Simulate Redis runtime outage -> graceful degradation to BoundedTTLCache
    fake_redis.fail_mode = True
    rcache.set("k2", {"offline": True}, ttl=30.0)
    assert rcache.get("k2") == {"offline": True}
    assert rcache.fallback_ops >= 2


def test_event_bus_memory_and_redis_pubsub_and_sse_route():
    async def _run_mem():
        bus = InMemoryEventBus()
        received: List[Dict[str, Any]] = []

        async def _consumer():
            async for evt in bus.subscribe(["alerts"]):
                received.append(evt)
                break

        task = asyncio.create_task(_consumer())
        await asyncio.sleep(0.02)
        delivered = await bus.publish("alerts", {"symbol": "NVDA", "price": 150.0})
        assert delivered == 1
        await task
        assert received[0]["payload"]["symbol"] == "NVDA"

    asyncio.run(_run_mem())

    async def _run_redis_bus():
        fake_r = _FakeRedis()
        bus = RedisPubSubEventBus(redis_client=fake_r)
        await bus.publish("market", {"phase": "PRE_MARKET"})
        items: List[Dict[str, Any]] = []
        async for evt in bus.subscribe(["market"]):
            items.append(evt)
            break
        assert items[0]["payload"]["phase"] == "PRE_MARKET"

    asyncio.run(_run_redis_bus())

    # Verify /api/events/stream SSE endpoint emits connected frame + published event
    async def _run_sse():
        import httpx
        from backend.core.event_bus import get_event_bus

        bus = get_event_bus()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            async def _pub():
                await asyncio.sleep(0.05)
                await bus.publish("alerts", {"symbol": "AAPL", "status": "BUY"})

            pub_task = asyncio.create_task(_pub())
            lines: List[str] = []
            async with ac.stream("GET", "/api/events/stream?channels=alerts&max_events=1") as resp:
                assert resp.status_code == 200
                async for line in resp.aiter_lines():
                    if line.startswith("data: "):
                        lines.append(line)
            await pub_task
            assert len(lines) == 2
            assert '"connected"' in lines[0]
            assert '"AAPL"' in lines[1]

    asyncio.run(_run_sse())


def test_dual_dialect_db_engine_migrations_and_sanitized_diagnostics(tmp_path, monkeypatch):
    sqlite_path = tmp_path / "pl745_test.db"
    sq_eng = build_db_engine(f"sqlite:///{sqlite_path}")
    from backend.models import db_models  # noqa: F401
    from sqlmodel import SQLModel

    SQLModel.metadata.create_all(sq_eng)
    ensure_schema_migrations(sq_eng)
    ensure_schema_migrations(sq_eng)  # Idempotent second pass
    assert sq_eng.dialect.name == "sqlite"
    sq_eng.dispose()

    # Verify PostgreSQL engine kwargs (pool_pre_ping, pool_size, no check_same_thread)
    captured: Dict[str, Any] = {}

    def _fake_create_engine(url: str, **kwargs: Any):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return object()

    monkeypatch.setattr("backend.database.create_engine", _fake_create_engine)
    build_db_engine("postgresql+psycopg://user:supersecret@pg-host:5432/prismloop", sql_echo=False)
    assert captured["kwargs"]["pool_pre_ping"] is True
    assert captured["kwargs"]["pool_size"] >= 1
    assert "connect_args" not in captured["kwargs"]

    # Verify PostgreSQL DDL normalization
    assert _normalize_column_ddl("user_watchlists", "target_sell_price", "REAL", "postgresql") == "DOUBLE PRECISION"
    assert _normalize_column_ddl("user_watchlists", "updated_at", "TIMESTAMP", "postgresql") == "TIMESTAMP WITH TIME ZONE"
    assert _normalize_column_ddl("push_alert_configs", "enable_buy_alerts", "INTEGER DEFAULT 1", "postgresql") == "BOOLEAN DEFAULT TRUE"

    # Verify diagnostics endpoint includes prewarmer + database without credential leaks
    client = TestClient(app)
    resp = client.get("/api/health/diagnostics")
    assert resp.status_code == 200
    body = resp.json()
    diag = body["diagnostics"]
    assert "prewarmer" in diag
    assert "database" in diag
    assert diag["database"]["dialect"] in ("sqlite", "postgresql")
    serialized = json.dumps(body)
    assert "supersecret" not in serialized
    assert "postgresql+psycopg://" not in serialized
