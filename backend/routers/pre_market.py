"""
FastAPI REST Router for Pre-Market Kanban (09:20 EST Global Overnight Intelligence).
"""

from fastapi import APIRouter, Depends, Query, Response
from sqlmodel import Session
from backend.database import get_session
from backend.engines.pre_market_engine import PreMarketEngine

router = APIRouter(prefix="/api/pre-market", tags=["Pre-Market Kanban"])


@router.get("/briefing")
def get_pre_market_briefing(
    response: Response,
    market: str = Query(default="US"),
    lang: str = Query(default="en"),
    use_live: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
    session: Session = Depends(get_session),
):
    """
    Returns the complete deterministic Pre-Market Kanban briefing:
    - Global Asia (6) + Europe (4) + US Futures/Cross-Asset (11)
    - NQ=F 15m Asia/Europe/US Pre-Market session slicing & Volume Profile (VAH/POC/VAL/VWAP)
    - 5-Factor 0-100 Pre-Market Temperature
    - Intraday Range predictions strictly for TQQQ/TQQQ.TO and user HOLDING stocks
    - Stand-Down gate, Scheduled Calendar, Overnight News (<=18h), Risks, Opportunities & Daily Thesis
    """
    response.headers["Cache-Control"] = "no-store"
    return PreMarketEngine.generate_pre_market_briefing(
        market=market,
        lang=lang,
        use_live=use_live,
        force_refresh=force_refresh,
        session=session,
    )


@router.get("/calendar")
def get_pre_market_calendar(
    response: Response,
    use_live: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
):
    """Returns USD/CAD High & Medium impact economic calendar events for the next 48 hours."""
    response.headers["Cache-Control"] = "no-store"
    events, cal_source = PreMarketEngine.fetch_economic_calendar(
        use_live=use_live, force_refresh=force_refresh
    )
    return {
        "calendar_source": cal_source,
        "count": len(events),
        "events": events,
    }
