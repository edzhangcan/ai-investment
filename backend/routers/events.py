"""
Multi-Worker Server-Sent Events (SSE) Stream Router (PL-745.2)
"""

from __future__ import annotations

import asyncio
import json
from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse

from backend.core.event_bus import get_event_bus

router = APIRouter(prefix="/api/events", tags=["Real-Time Event Stream"])


@router.get("/stream")
async def stream_events(
    request: Request,
    channels: str = Query("alerts,market", description="Comma-separated channels"),
    max_events: int = Query(0, ge=0, description="Optional finite cap for testing (0 = unlimited)"),
):
    """Stream live alerts & market pre-warmer events via SSE (`InMemoryEventBus` or `RedisPubSubEventBus`)."""
    ch_list = [c.strip() for c in channels.split(",") if c.strip()] or ["alerts"]
    bus = get_event_bus()

    async def _gen():
        yield f"data: {json.dumps({'type': 'connected', 'channels': ch_list})}\n\n"
        sent = 0
        async for evt in bus.subscribe(ch_list):
            if await request.is_disconnected():
                break
            yield f"data: {json.dumps(evt, ensure_ascii=False)}\n\n"
            sent += 1
            if max_events > 0 and sent >= max_events:
                break
            await asyncio.sleep(0)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
