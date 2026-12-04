"""
==============================================================================
Pluggable Redis TTL Cache with Distributed Single-Flight Coalescing (PL-745.2)
==============================================================================
Implements the exact public interface of `BoundedTTLCache`:
  - get(key)
  - set(key, value, ttl=None)
  - invalidate(key=None)
  - get_or_load(key, loader, ttl=None, force_refresh=False, cache_none=False)
  - stats()

Guardrails:
  1. Lazy-imports `redis` only when CACHE_BACKEND=redis is active (zero local bloat).
  2. Strict JSON serialization only (zero `pickle`).
  3. Explicit TTL (`ex=...`) on every Redis write (zero unbounded keys).
  4. Fail-safe degradation to an internal `BoundedTTLCache` if Redis is unreachable.
==============================================================================
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any, Callable, Dict, Generic, Optional, TypeVar

from backend.core.resilience import BoundedTTLCache

logger = logging.getLogger(__name__)

K = TypeVar("K")
V = TypeVar("V")

_UNLOCK_LUA = (
    "if redis.call('get', KEYS[1]) == ARGV[1] then "
    "return redis.call('del', KEYS[1]) else return 0 end"
)


class RedisTTLCache(Generic[K, V]):
    """Distributed Redis TTL cache with NX PX single-flight lock and local fail-safe fallback."""

    def __init__(
        self,
        name: str,
        max_size: int = 256,
        default_ttl: float = 180.0,
        redis_client: Optional[Any] = None,
        redis_url: str = "redis://localhost:6379/0",
        key_prefix: str = "prismloop:",
    ) -> None:
        self.name = name
        self.max_size = max(1, int(max_size))
        self.default_ttl = max(1.0, float(default_ttl))
        self._prefix = key_prefix
        self._fallback: BoundedTTLCache[K, V] = BoundedTTLCache(
            name=f"{name}__mem_fallback",
            max_size=self.max_size,
            default_ttl=self.default_ttl,
            register=False,
        )
        self._client = redis_client if redis_client is not None else self._connect(redis_url)
        self.hits = 0
        self.misses = 0
        self.coalesced = 0
        self.fallback_ops = 0

    def _connect(self, redis_url: str) -> Optional[Any]:
        try:
            import redis  # type: ignore[import-not-found]
            client = redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=2.0)
            client.ping()
            return client
        except Exception as exc:
            logger.warning(
                "Redis unavailable for cache '%s' (%s); degrading to in-memory BoundedTTLCache.",
                self.name,
                exc,
            )
            return None

    def _rkey(self, key: K) -> str:
        return f"{self._prefix}{self.name}:val:{key}"

    def _lkey(self, key: K) -> str:
        return f"{self._prefix}{self.name}:lock:{key}"

    def _decode(self, raw: Optional[str]) -> Optional[V]:
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except Exception:
            return None

    def get(self, key: K, ttl_override: Optional[float] = None) -> Optional[V]:
        if self._client is None:
            self.fallback_ops += 1
            return self._fallback.get(key, ttl_override=ttl_override)
        try:
            raw = self._client.get(self._rkey(key))
            if raw is None:
                self.misses += 1
                return None
            val = self._decode(raw)
            if val is None:
                self.misses += 1
                return None
            self.hits += 1
            return val
        except Exception as exc:
            logger.debug("Redis GET fallback on %s[%s]: %s", self.name, key, exc)
            self.fallback_ops += 1
            return self._fallback.get(key, ttl_override=ttl_override)

    def set(self, key: K, value: V, ttl: Optional[float] = None) -> None:
        life_sec = max(1, int(round(self.default_ttl if ttl is None else float(ttl))))
        if self._client is None:
            self.fallback_ops += 1
            self._fallback.set(key, value, ttl=float(life_sec))
            return
        try:
            encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        except (TypeError, ValueError):
            self.fallback_ops += 1
            self._fallback.set(key, value, ttl=float(life_sec))
            return
        try:
            self._client.set(self._rkey(key), encoded, ex=life_sec)
        except Exception as exc:
            logger.debug("Redis SET fallback on %s[%s]: %s", self.name, key, exc)
            self.fallback_ops += 1
            self._fallback.set(key, value, ttl=float(life_sec))

    def invalidate(self, key: Optional[K] = None) -> None:
        self._fallback.invalidate(key)
        if self._client is None:
            return
        try:
            if key is not None:
                self._client.delete(self._rkey(key))
            else:
                pattern = f"{self._prefix}{self.name}:val:*"
                keys = list(self._client.scan_iter(match=pattern))
                if keys:
                    self._client.delete(*keys)
        except Exception as exc:
            logger.debug("Redis invalidate skipped on %s: %s", self.name, exc)

    def _release_lock(self, lock_key: str, token: str) -> None:
        if self._client is None:
            return
        try:
            if hasattr(self._client, "eval"):
                self._client.eval(_UNLOCK_LUA, 1, lock_key, token)
            elif self._client.get(lock_key) == token:
                self._client.delete(lock_key)
        except Exception:
            pass

    def get_or_load(
        self,
        key: K,
        loader: Callable[[], Optional[V]],
        ttl: Optional[float] = None,
        force_refresh: bool = False,
        cache_none: bool = False,
    ) -> Optional[V]:
        if not force_refresh:
            cached = self.get(key)
            if cached is not None:
                return cached

        if self._client is None:
            self.fallback_ops += 1
            return self._fallback.get_or_load(
                key, loader, ttl=ttl, force_refresh=force_refresh, cache_none=cache_none
            )

        lock_key = self._lkey(key)
        token = uuid.uuid4().hex
        acquired = False
        try:
            acquired = bool(self._client.set(lock_key, token, nx=True, px=12000))
        except Exception:
            self.fallback_ops += 1
            return self._fallback.get_or_load(
                key, loader, ttl=ttl, force_refresh=force_refresh, cache_none=cache_none
            )

        if not acquired:
            self.coalesced += 1
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                time.sleep(0.05)
                val = self.get(key)
                if val is not None:
                    return val
                try:
                    if self._client.get(lock_key) is None:
                        break
                except Exception:
                    break
            return self.get(key) or loader()

        try:
            value = loader()
            if value is not None or cache_none:
                self.set(key, value, ttl=ttl)  # type: ignore[arg-type]
            return value
        finally:
            self._release_lock(lock_key, token)

    def stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        hit_rate = round((self.hits / total) * 100.0, 1) if total > 0 else 0.0
        return {
            "name": self.name,
            "backend": "redis" if self._client is not None else "memory_fallback",
            "max_size": self.max_size,
            "default_ttl_sec": self.default_ttl,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate_pct": hit_rate,
            "coalesced": self.coalesced,
            "fallback_ops": self.fallback_ops,
        }
