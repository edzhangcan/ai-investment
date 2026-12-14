"""
==============================================================================
Prism Loop Core Resilience Layer (Zero External Dependencies — Pure Stdlib)
==============================================================================
Provides unified, production-grade primitives shared across all market-data
and quantitative engines:
  1. BoundedTTLCache: Thread-safe (RLock) O(1) LRU cache with hard max_size,
     per-entry TTL expiration, hit/miss/eviction telemetry, and single-flight
     request coalescing (prevents thundering-herd duplicate upstream calls).
  2. CircuitBreaker: Per-host state machine (CLOSED -> OPEN -> HALF_OPEN) that
     fails fast during upstream outages instead of exhausting worker threads.
  3. fetch_json_resilient: Shared HTTP JSON client with bounded retry+jitter,
     strict timeouts, circuit-breaker enforcement, and optional cache backing.
  4. get_system_diagnostics(): Live snapshot for /api/health/diagnostics.
==============================================================================
"""

import json
import time
import random
import logging
import threading
import urllib.request
import urllib.error
from collections import OrderedDict
from typing import Any, Callable, Dict, Generic, Optional, Tuple, TypeVar

logger = logging.getLogger(__name__)

K = TypeVar("K")
V = TypeVar("V")

BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

_REGISTRY_LOCK = threading.RLock()
_CACHE_REGISTRY: Dict[str, Any] = {}
_BREAKER_REGISTRY: Dict[str, "CircuitBreaker"] = {}
_DIAGNOSTICS_PROVIDERS: Dict[str, Callable[[], Dict[str, Any]]] = {}
_START_TIME = time.time()


class BoundedTTLCache(Generic[K, V]):
    """Thread-safe bounded LRU + TTL cache with single-flight coalescing."""

    def __init__(
        self,
        name: str,
        max_size: int = 256,
        default_ttl: float = 180.0,
        register: bool = True,
    ):
        self.name = name
        self.max_size = max(1, int(max_size))
        self.default_ttl = max(1.0, float(default_ttl))
        self._lock = threading.RLock()
        self._store: "OrderedDict[K, Tuple[float, V]]" = OrderedDict()
        self._created_at: Dict[K, float] = {}
        self._inflight: Dict[K, threading.Event] = {}
        self.hits = 0
        self.misses = 0
        self.evictions = 0
        self.coalesced = 0
        if register:
            with _REGISTRY_LOCK:
                _CACHE_REGISTRY[name] = self

    def get(self, key: K, ttl_override: Optional[float] = None) -> Optional[V]:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self.misses += 1
                return None
            expires_at, val = entry
            if ttl_override is not None:
                stored_at = self._created_at.get(key)
                if stored_at is not None and (now - stored_at) >= max(0.0, float(ttl_override)):
                    self._store.pop(key, None)
                    self._created_at.pop(key, None)
                    self.misses += 1
                    return None
            elif now >= expires_at:
                self._store.pop(key, None)
                self._created_at.pop(key, None)
                self.misses += 1
                return None
            self._store.move_to_end(key)
            self.hits += 1
            return val

    def set(self, key: K, value: V, ttl: Optional[float] = None) -> None:
        life = self.default_ttl if ttl is None else max(1.0, float(ttl))
        expires_at = time.monotonic() + life
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = (expires_at, value)
            self._created_at[key] = time.monotonic()
            while len(self._store) > self.max_size:
                ev_k, _ = self._store.popitem(last=False)
                self._created_at.pop(ev_k, None)
                self.evictions += 1

    def invalidate(self, key: Optional[K] = None) -> None:
        with self._lock:
            if key is None:
                self._store.clear()
                self._created_at.clear()
            else:
                self._store.pop(key, None)
                self._created_at.pop(key, None)

    def get_or_load(
        self,
        key: K,
        loader: Callable[[], Optional[V]],
        ttl: Optional[float] = None,
        force_refresh: bool = False,
        cache_none: bool = False,
    ) -> Optional[V]:
        """Single-flight cache lookup: concurrent callers for the same cold key coalesce onto 1 loader call."""
        if not force_refresh:
            cached = self.get(key)
            if cached is not None:
                return cached

        leader = False
        with self._lock:
            if not force_refresh:
                entry = self._store.get(key)
                if entry is not None and time.monotonic() < entry[0]:
                    self._store.move_to_end(key)
                    self.hits += 1
                    return entry[1]
            ev = self._inflight.get(key)
            if ev is None:
                ev = threading.Event()
                self._inflight[key] = ev
                leader = True
            else:
                self.coalesced += 1

        if not leader:
            ev.wait(timeout=12.0)
            return self.get(key)

        try:
            value = loader()
            if value is not None or cache_none:
                self.set(key, value, ttl=ttl)  # type: ignore[arg-type]
            return value
        finally:
            with self._lock:
                self._inflight.pop(key, None)
                ev.set()

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            total = self.hits + self.misses
            hit_rate = round((self.hits / total) * 100.0, 1) if total > 0 else 0.0
            return {
                "name": self.name,
                "size": len(self._store),
                "max_size": self.max_size,
                "default_ttl_sec": self.default_ttl,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate_pct": hit_rate,
                "evictions": self.evictions,
                "coalesced": self.coalesced,
            }


class CircuitBreaker:
    """Host-level circuit breaker preventing cascading thread starvation on upstream outages."""

    def __init__(self, name: str, failure_threshold: int = 5, recovery_timeout: float = 45.0):
        self.name = name
        self.failure_threshold = max(2, int(failure_threshold))
        self.recovery_timeout = max(5.0, float(recovery_timeout))
        self._lock = threading.RLock()
        self._failures = 0
        self._opened_at: Optional[float] = None
        self.total_trips = 0
        self.total_rejected = 0
        with _REGISTRY_LOCK:
            _BREAKER_REGISTRY[name] = self

    def allow_request(self) -> bool:
        with self._lock:
            if self._opened_at is None:
                return True
            if (time.monotonic() - self._opened_at) >= self.recovery_timeout:
                # Half-open probe permitted
                return True
            self.total_rejected += 1
            return False

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._opened_at = None

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.failure_threshold:
                if self._opened_at is None:
                    self.total_trips += 1
                    logger.warning(
                        "CircuitBreaker[%s] OPEN after %d consecutive failures (cooldown %.0fs)",
                        self.name, self._failures, self.recovery_timeout,
                    )
                self._opened_at = time.monotonic()

    def state(self) -> str:
        with self._lock:
            if self._opened_at is None:
                return "CLOSED"
            if (time.monotonic() - self._opened_at) >= self.recovery_timeout:
                return "HALF_OPEN"
            return "OPEN"

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "name": self.name,
                "state": self.state(),
                "consecutive_failures": self._failures,
                "total_trips": self.total_trips,
                "total_rejected": self.total_rejected,
            }


def get_circuit_breaker(name: str, failure_threshold: int = 6, recovery_timeout: float = 35.0) -> CircuitBreaker:
    with _REGISTRY_LOCK:
        cb = _BREAKER_REGISTRY.get(name)
        if cb is None:
            cb = CircuitBreaker(name=name, failure_threshold=failure_threshold, recovery_timeout=recovery_timeout)
        return cb


def fetch_json_resilient(
    url: str,
    host_key: str = "yahoo_chart",
    timeout: float = 4.5,
    retries: int = 1,
    extra_headers: Optional[Dict[str, str]] = None,
    cache: Optional[BoundedTTLCache[str, Any]] = None,
    cache_key: Optional[str] = None,
    ttl: Optional[float] = None,
    force_refresh: bool = False,
    data: Optional[bytes] = None,
    method: Optional[str] = None,
) -> Optional[Any]:
    """
    Unified resilient JSON fetcher with:
      - Optional BoundedTTLCache + single-flight coalescing
      - Per-host CircuitBreaker fast-fail
      - Bounded retry with tiny jitter on transient 429 / 5xx / timeout errors
    """
    breaker = get_circuit_breaker(host_key)

    def _do_fetch() -> Optional[Any]:
        if not breaker.allow_request():
            logger.debug("CircuitBreaker[%s] rejected request to %s", host_key, url[:80])
            return None

        headers = {"User-Agent": BROWSER_USER_AGENT}
        if force_refresh:
            headers["Cache-Control"] = "no-cache"
            headers["Pragma"] = "no-cache"
        if extra_headers:
            headers.update(extra_headers)

        attempts = max(1, retries + 1)
        for attempt in range(attempts):
            try:
                req = urllib.request.Request(url, data=data, headers=headers, method=method)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                breaker.record_success()
                return payload
            except urllib.error.HTTPError as exc:
                # 404/400 are deterministic symbol misses (do NOT trip host circuit breaker)
                if exc.code in (400, 404):
                    return None
                if exc.code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                    time.sleep(0.15 + random.uniform(0.0, 0.15))
                    continue
                breaker.record_failure()
                return None
            except Exception as exc:
                if attempt < attempts - 1:
                    time.sleep(0.12 + random.uniform(0.0, 0.12))
                    continue
                logger.debug("Resilient HTTP error [%s] %s: %s", host_key, url[:80], exc)
                breaker.record_failure()
                return None
        return None

    if cache is not None and cache_key is not None:
        return cache.get_or_load(cache_key, _do_fetch, ttl=ttl, force_refresh=force_refresh)
    return _do_fetch()


def fetch_bytes_resilient(
    url: str,
    host_key: str = "external_http",
    timeout: float = 5.0,
    retries: int = 1,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Optional[bytes]:
    """Shared resilient raw-bytes HTTP fetcher with CircuitBreaker & retry/jitter."""
    breaker = get_circuit_breaker(host_key)
    if not breaker.allow_request():
        logger.debug("CircuitBreaker[%s] rejected bytes request to %s", host_key, url[:80])
        return None

    headers = {"User-Agent": BROWSER_USER_AGENT}
    if extra_headers:
        headers.update(extra_headers)

    attempts = max(1, retries + 1)
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if getattr(resp, "status", 200) != 200:
                    return None
                payload = resp.read()
            breaker.record_success()
            return payload
        except urllib.error.HTTPError as exc:
            if exc.code in (400, 404):
                return None
            if exc.code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                time.sleep(0.15 + random.uniform(0.0, 0.15))
                continue
            breaker.record_failure()
            return None
        except Exception as exc:
            if attempt < attempts - 1:
                time.sleep(0.12 + random.uniform(0.0, 0.12))
                continue
            logger.debug("Resilient bytes error [%s] %s: %s", host_key, url[:80], exc)
            breaker.record_failure()
            return None
    return None


def register_diagnostics_provider(name: str, provider: Callable[[], Dict[str, Any]]) -> None:
    """Register an auxiliary subsystem diagnostics callback (e.g. prewarmer, database)."""
    with _REGISTRY_LOCK:
        _DIAGNOSTICS_PROVIDERS[name] = provider


def create_ttl_cache(
    name: str,
    max_size: int = 256,
    default_ttl: float = 180.0,
    backend: Optional[str] = None,
    redis_client: Optional[Any] = None,
) -> Any:
    """
    Factory returning either BoundedTTLCache (default `memory`) or RedisTTLCache (`redis`).
    Zero redis imports or network calls occur when CACHE_BACKEND=memory.
    """
    selected = (backend or "").strip().lower()
    if not selected:
        try:
            from backend.config import settings
            selected = (settings.CACHE_BACKEND or "memory").strip().lower()
        except Exception:
            selected = "memory"

    if selected == "redis":
        from backend.core.redis_cache import RedisTTLCache
        try:
            from backend.config import settings
            redis_url = settings.REDIS_URL
            key_prefix = settings.REDIS_KEY_PREFIX
        except Exception:
            redis_url = "redis://localhost:6379/0"
            key_prefix = "prismloop:"
        cache = RedisTTLCache(
            name=name,
            max_size=max_size,
            default_ttl=default_ttl,
            redis_client=redis_client,
            redis_url=redis_url,
            key_prefix=key_prefix,
        )
        with _REGISTRY_LOCK:
            _CACHE_REGISTRY[name] = cache
        return cache

    return BoundedTTLCache(name=name, max_size=max_size, default_ttl=default_ttl)


def get_system_diagnostics() -> Dict[str, Any]:
    """Returns live cache hit-rates, bounds, circuit-breaker health, and subsystem telemetry."""
    with _REGISTRY_LOCK:
        caches = [c.stats() for c in _CACHE_REGISTRY.values()]
        breakers = [b.stats() for b in _BREAKER_REGISTRY.values()]
        extra = {}
        for k, fn in _DIAGNOSTICS_PROVIDERS.items():
            try:
                extra[k] = fn()
            except Exception as exc:
                extra[k] = {"error": str(exc)}
    res: Dict[str, Any] = {
        "uptime_seconds": round(time.time() - _START_TIME, 1),
        "caches": caches,
        "circuit_breakers": breakers,
    }
    res.update(extra)
    return res
