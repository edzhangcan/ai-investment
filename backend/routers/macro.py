"""
Macro Economy & Dashboard Router with multi-language support (en, zh, hybrid)
and multi-jurisdiction US & CA separation (PL-708)
"""

from fastapi import APIRouter, Depends, Query, Response
from sqlmodel import Session
from backend.database import get_session
from backend.engines.macro_engine import MacroEngine
from backend.engines.recommendation_engine import RecommendationEngine

from pydantic import BaseModel, Field
from typing import Optional, List

router = APIRouter(prefix="/api/macro", tags=["Macro Engine & Dashboard"])

class RefreshRecommendationsRequest(BaseModel):
    category: Optional[str] = None
    offset: int = 0
    lang: str = "en"
    country: str = Field(default="US", description="'US' or 'CA'")

@router.get("")
def get_macro_analysis(force_refresh: bool = False, lang: str = "en", country: str = "US"):
    """Returns current US & Canada economic cycle status and sector rotation weights."""
    return MacroEngine.analyze_macro_environment(force_refresh=force_refresh, lang=lang, country=country)

@router.get("/fx-rate")
def get_live_fx_rate(
    response: Response,
    use_live: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
):
    """Returns authoritative USD/CAD live rate (CAD=X) and provenance."""
    from backend.services.fx_service import get_usdcad_rate

    response.headers["Cache-Control"] = "no-store"
    return get_usdcad_rate(use_live=use_live, force_refresh=force_refresh)


@router.get("/quant-regime")
def get_macro_quant_regime(
    response: Response,
    use_live: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
    lang: str = Query(default="en"),
):
    """Lightweight Cross-Asset Quant Regime, Vol Term Structure, and 1x/2x/3x Financing+Vol Drag endpoint (180s TTL)."""
    response.headers["Cache-Control"] = "no-store"
    return MacroEngine.get_quant_regime(use_live=use_live, force_refresh=force_refresh, lang=lang)


@router.get("/dashboard")
def get_macro_dashboard(force_refresh: bool = False, lang: str = "en", country: str = "US"):
    """
    Returns complete Macro Dashboard payload:
    Macro cycle assessment, empirical indicator proof array, policy news feed,
    and TOP macro-driven stock recommendations with 'Why Invest Now' rationale.
    Supports country='US' and country='CA'.
    """
    macro_data = MacroEngine.analyze_macro_environment(force_refresh=force_refresh, lang=lang, country=country)
    recommendations_data = RecommendationEngine.get_top_recommendations(
        force_refresh=force_refresh,
        lang=lang,
        country=country
    )

    return {
        "macro_assessment": macro_data,
        "policy_news": macro_data.get("policy_news", []),
        "empirical_supporting_facts": macro_data.get("empirical_supporting_facts", []),
        "credible_sources": macro_data.get("credible_sources", []),
        "recommendations": recommendations_data
    }

@router.get("/recommendations")
def get_recommendations(force_refresh: bool = False, lang: str = "en", country: str = "US"):
    """Returns top macro-driven recommendations for specific country jurisdiction ('US' or 'CA')."""
    return RecommendationEngine.get_top_recommendations(
        force_refresh=force_refresh,
        lang=lang,
        country=country
    )

@router.post("/recommendations/refresh")
def refresh_stock_recommendations(req: RefreshRecommendationsRequest):
    """
    Rotates and refreshes candidate stock recommendations for given category ('SECTOR', 'OVERALL', 'GOLD')
    and country ('US' or 'CA'). Returns fresh candidate batch matching macro criteria.
    """
    return RecommendationEngine.get_refreshed_recommendations(
        category=req.category,
        offset=req.offset,
        lang=req.lang,
        country=req.country
    )


@router.get("/recommendations/scorecard")
def get_stock_recommendations_scorecard(
    response: Response,
    country: str = Query(default="ALL"),
    days: int = Query(default=365, ge=7, le=1095),
    auto_score: bool = Query(default=True),
    use_live: bool = Query(default=True),
    session: Session = Depends(get_session),
):
    """Returns Equity Lab forward-return scorecard (30D/90D/180D alpha vs QQQ & SPY)."""
    from backend.services.stock_pick_scorecard import (
        get_stock_pick_scorecard_summary,
        score_due_stock_picks,
    )

    if auto_score:
        score_due_stock_picks(session, use_live=use_live)
    response.headers["Cache-Control"] = "no-store"
    return get_stock_pick_scorecard_summary(session, country=country, days=days)


@router.post("/recommendations/scorecard/capture")
def capture_stock_recommendations_scorecard(
    response: Response,
    country: str = Query(default="US"),
    use_live: bool = Query(default=True),
    session: Session = Depends(get_session),
):
    """Captures today's IN_BUY_ZONE + RIGHT_SIDE sniper picks alongside QQQ/SPY entries."""
    from backend.services.stock_pick_scorecard import (
        capture_daily_sniper_picks,
        get_stock_pick_scorecard_summary,
    )

    cap = capture_daily_sniper_picks(session, country=country, use_live=use_live)
    response.headers["Cache-Control"] = "no-store"
    return {**cap, "scorecard": get_stock_pick_scorecard_summary(session, country=country)}


@router.post("/recommendations/scorecard/score")
def score_stock_recommendations_scorecard(
    response: Response,
    country: str = Query(default="ALL"),
    use_live: bool = Query(default=True),
    session: Session = Depends(get_session),
):
    """Scores due 30D/90D/180D horizons on StockPickSnapshotDB rows against QQQ & SPY."""
    from backend.services.stock_pick_scorecard import (
        get_stock_pick_scorecard_summary,
        score_due_stock_picks,
    )

    res = score_due_stock_picks(session, use_live=use_live)
    response.headers["Cache-Control"] = "no-store"
    return {**res, "scorecard": get_stock_pick_scorecard_summary(session, country=country)}

