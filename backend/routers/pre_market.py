"""
FastAPI REST Router for Pre-Market Kanban (09:20 EST Global Overnight Intelligence).
"""

import time
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query, Response
from sqlmodel import Session
from backend.core.resilience import create_ttl_cache
from backend.database import get_session
from backend.engines.pre_market_engine import PreMarketEngine, _get_ny_tz, is_us_market_holiday
from backend.services.pre_market_scorecard import (
    capture_premarket_snapshots,
    get_scorecard_summary,
    score_pending_snapshots,
)

router = APIRouter(prefix="/api/pre-market", tags=["Pre-Market Kanban"])
_AUTO_SCORE_THROTTLE = create_ttl_cache("premarket_scorecard_autoscored", max_size=4, default_ttl=600.0)


@router.get("/briefing")
def get_pre_market_briefing(
    response: Response,
    market: str = Query(default="US"),
    lang: str = Query(default="en"),
    strategy_profile: Optional[str] = Query(default=None),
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
    res = PreMarketEngine.generate_pre_market_briefing(
        market=market,
        lang=lang,
        use_live=use_live,
        force_refresh=force_refresh,
        session=session,
        strategy_profile=strategy_profile,
    )
    if use_live:
        try:
            ny_now = datetime.now(_get_ny_tz())
            hhmm = ny_now.hour * 100 + ny_now.minute
            if ny_now.weekday() < 5 and not is_us_market_holiday(ny_now.date()) and 700 <= hhmm <= 935:
                capture_premarket_snapshots(session, res, capture_source="ON_DEMAND_PREMARKET", now_et=ny_now)
        except Exception:
            pass
    return res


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


@router.get("/scorecard")
def get_pre_market_scorecard(
    response: Response,
    market: str = Query(default="US"),
    days: int = Query(default=30, ge=1, le=365),
    symbol: Optional[str] = Query(default=None),
    auto_score: bool = Query(default=True),
    use_live: bool = Query(default=True),
    session: Session = Depends(get_session),
):
    """Returns historical Pre-Market range accuracy KPIs, calibration verdict, and settled ledger rows."""
    response.headers["Cache-Control"] = "no-store"
    mkt = "CA" if (market or "US").strip().upper() == "CA" else "US"
    if auto_score and use_live and _AUTO_SCORE_THROTTLE.get(mkt) is None:
        _AUTO_SCORE_THROTTLE.set(mkt, time.time(), ttl=600.0)
        try:
            score_pending_snapshots(session, use_live=True)
        except Exception:
            pass
    return get_scorecard_summary(session, market=mkt, days=days, symbol=symbol)


@router.post("/scorecard/capture")
def capture_pre_market_scorecard(
    response: Response,
    market: str = Query(default="US"),
    strategy_profile: Optional[str] = Query(default=None),
    use_live: bool = Query(default=True),
    session: Session = Depends(get_session),
):
    """Manually captures today's Pre-Market forecast snapshot for the active strategy ETF + HOLDING positions."""
    response.headers["Cache-Control"] = "no-store"
    mkt = "CA" if (market or "US").strip().upper() == "CA" else "US"
    briefing = PreMarketEngine.generate_pre_market_briefing(
        market=mkt, lang="en", use_live=use_live, force_refresh=False, session=session, strategy_profile=strategy_profile
    )
    cap = capture_premarket_snapshots(session, briefing, capture_source="MANUAL")
    return {**cap, "scorecard": get_scorecard_summary(session, market=mkt)}


@router.post("/scorecard/score")
def score_pre_market_scorecard(
    response: Response,
    market: str = Query(default="US"),
    use_live: bool = Query(default=True),
    session: Session = Depends(get_session),
):
    """Manually triggers EOD settlement scoring against realized Yahoo Finance daily OHLC bars."""
    response.headers["Cache-Control"] = "no-store"
    mkt = "CA" if (market or "US").strip().upper() == "CA" else "US"
    score_res = score_pending_snapshots(session, use_live=use_live)
    return {**score_res, "scorecard": get_scorecard_summary(session, market=mkt)}
