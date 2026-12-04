"""
==============================================================================
Pluggable Event Bus for Multi-Worker SSE Fan-Out (PL-745.2)
==============================================================================
Supports:
  - `InMemoryEventBus` (default, zero Redis dependency)
  - `RedisPubSubEventBus` (multi-worker fan-out via Redis Pub/Sub when enabled)
==============================================================================
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
from typing import Any, AsyncIterator, Dict, Iterable, List, Optional, Set

logger = logging.getLogger(__name__)


class InMemoryEventBus:
    """Async multi-subscriber in-process pub/sub event bus."""

    def __init__(self, max_queue_size: int = 128) -> None:
        self._max_queue_size = max(16, int(max_queue_size))
        self._lock = threading.RLock()
        self._subscribers: Dict[str, Set[asyncio.Queue]] = {}

    async def publish(self, channel: str, payload: Dict[str, Any]) -> int:
        envelope = {"channel": channel, "payload": payload}
        delivered = 0
        with self._lock:
            queues = list(self._subscribers.get(channel, ()))
        for q in queues:
            try:
                if q.full():
                    try:
                        q.get_nowait()
                    except asyncio.QueueEmpty:
                        pass
                q.put_nowait(envelope)
                delivered += 1
            except Exception:
                pass
        return delivered

    async def subscribe(self, channels: Iterable[str]) -> AsyncIterator[Dict[str, Any]]:
        ch_list = [c.strip() for c in channels if c and c.strip()] or ["alerts"]
        q: asyncio.Queue = asyncio.Queue(maxsize=self._max_queue_size)
        with self._lock:
            for ch in ch_list:
                self._subscribers.setdefault(ch, set()).add(q)
        try:
            while True:
                item = await q.get()
                yield item
        finally:
            with self._lock:
                for ch in ch_list:
                    subs = self._subscribers.get(ch)
                    if subs:
                        subs.discard(q)


class RedisPubSubEventBus:
    """Multi-worker event bus backed by Redis Pub/Sub (with in-memory fallback)."""

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/0",
        key_prefix: str = "prismloop:events:",
        redis_client: Optional[Any] = None,
    ) -> None:
        self._prefix = key_prefix
        self._fallback = InMemoryEventBus()
        self._client = redis_client if redis_client is not None else self._connect(redis_url)

    def _connect(self, redis_url: str) -> Optional[Any]:
        try:
            import redis  # type: ignore[import-not-found]
            client = redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=2.0)
            client.ping()
            return client
        except Exception as exc:
            logger.warning("Redis Pub/Sub unavailable (%s); using InMemoryEventBus.", exc)
            return None

    async def publish(self, channel: str, payload: Dict[str, Any]) -> int:
        if self._client is None:
            return await self._fallback.publish(channel, payload)
        full_ch = f"{self._prefix}{channel}"
        data = json.dumps({"channel": channel, "payload": payload}, ensure_ascii=False)
        try:
            return int(await asyncio.to_thread(self._client.publish, full_ch, data))
        except Exception as exc:
            logger.debug("Redis publish fallback on %s: %s", channel, exc)
            return await self._fallback.publish(channel, payload)

    async def subscribe(self, channels: Iterable[str]) -> AsyncIterator[Dict[str, Any]]:
        ch_list = [c.strip() for c in channels if c and c.strip()] or ["alerts"]
        if self._client is None:
            async for msg in self._fallback.subscribe(ch_list):
                yield msg
            return

        pubsub = self._client.pubsub()
        full_channels: List[str] = [f"{self._prefix}{c}" for c in ch_list]
        await asyncio.to_thread(pubsub.subscribe, *full_channels)
        try:
            while True:
                msg = await asyncio.to_thread(pubsub.get_message, True, 0.25)
                if msg and msg.get("type") == "message":
                    raw = msg.get("data")
                    if isinstance(raw, str):
                        try:
                            yield json.loads(raw)
                        except Exception:
                            pass
                    elif isinstance(raw, dict):
                        yield raw
                else:
                    await asyncio.sleep(0.05)
        finally:
            try:
                await asyncio.to_thread(pubsub.close)
            except Exception:
                pass


_BUS_LOCK = threading.RLock()
_EVENT_BUS: Optional[Any] = None


def get_event_bus(backend: Optional[str] = None) -> Any:
    """Return singleton EventBus matching configured CACHE_BACKEND."""
    global _EVENT_BUS
    with _BUS_LOCK:
        if backend is None and _EVENT_BUS is not None:
            return _EVENT_BUS
        selected = (backend or "").strip().lower()
        if not selected:
            try:
                from backend.config import settings
                selected = (settings.CACHE_BACKEND or "memory").strip().lower()
            except Exception:
                selected = "memory"

        if selected == "redis":
            from backend.config import settings
            bus: Any = RedisPubSubEventBus(redis_url=settings.REDIS_URL)
        else:
            bus = InMemoryEventBus()

        if backend is None:
            _EVENT_BUS = bus
        return bus
