"""
Multi-Agent Debate Router: WebSocket & Server-Sent Events (SSE) Streaming,
and REST endpoints with DB persistence.
"""

from fastapi import APIRouter, HTTPException, Depends
import logging
from typing import Optional
from sqlmodel import Session

from backend.database import engine, get_session
from backend.models.db_models import DebateTranscriptDB
from backend.models.schemas import DebateSchema, DebateTranscriptSchema
from backend.data_sources.data_provider import DataProviderManager
from backend.engines.macro_engine import MacroEngine
from backend.engines.pricing_engine import PricingEngine
from backend.engines.fundamental_engine import FundamentalEngine
from backend.agents.agent_arena import MultiAgentArena
from backend.services.alert_engine import PriceAlertEngine

router = APIRouter(tags=["Multi-Agent Debate"])

def _run_debate_for_ticker(ticker: str, lang: str = "en", force_refresh: bool = False) -> dict:
    stock_data = DataProviderManager.get_stock_data(ticker, force_refresh=force_refresh)
    symbol = ticker.strip().upper()
    PriceAlertEngine.hydrate_holding_context(stock_data, symbol)
    is_ca = (
        stock_data.get("market") == "CA"
        or stock_data.get("currency") == "CAD"
        or symbol.endswith(".TO")
        or symbol.endswith(".V")
    )
    country = "CA" if is_ca else "US"
    macro_data = MacroEngine.analyze_macro_environment(country=country, lang=lang)
    fundamental_data = FundamentalEngine.evaluate_fundamentals(stock_data, lang=lang)
    pricing_data = PricingEngine.evaluate_pricing_and_entry_zone(stock_data, lang=lang)
    return MultiAgentArena.run_debate(
        stock_data,
        macro_data,
        pricing_data,
        fundamental_data,
        lang=lang,
        country=country,
        verify_filings=force_refresh
    )

@router.post("/api/debate/{symbol}")
@router.get("/api/debate/{symbol}")
def run_and_save_debate(symbol: str, lang: str = "en", force_refresh: bool = False, session: Optional[Session] = Depends(get_session)):
    """
    Executes multi-agent debate (Opening, Round 2 Rebuttals, CIO Verdict),
    persists transcript and falsification trigger to SQLite, and returns DebateTranscriptSchema.
    Bypasses local quote cache and verifies SEC/SEDAR filings when force_refresh=True.
    """
    if not symbol or len(symbol.strip()) == 0:
        raise HTTPException(status_code=400, detail="Symbol cannot be empty")

    clean_sym = symbol.strip().upper()
    debate_result = _run_debate_for_ticker(clean_sym, lang=lang, force_refresh=force_refresh)

    # Persist transcript to SQLite cleanly using DI session or scoped context manager
    def _save_transcript(sess: Session) -> None:
        transcript = DebateTranscriptDB(
            symbol=clean_sym,
            bull_summary="; ".join(debate_result.get("bull_argument", {}).get("key_points", []))[:500],
            bear_summary="; ".join(debate_result.get("bear_argument", {}).get("key_points", []))[:500],
            cio_verdict=str(debate_result.get("cio_verdict", {}).get("verdict", "N/A")),
            risk_reward_ratio=float(debate_result.get("cio_verdict", {}).get("risk_reward_ratio", 1.0)),
            judge_summary=str(debate_result.get("cio_verdict", {}).get("judge_summary", ""))[:1000],
            bull_rebuttal=debate_result.get("bull_rebuttal"),
            bear_rebuttal=debate_result.get("bear_rebuttal"),
            falsification_price_level=debate_result.get("falsification_price_level"),
            falsification_trigger_condition=debate_result.get("falsification_trigger_condition"),
            source_mode=debate_result.get("provenance", {}).get("source_mode", "LIVE") if debate_result.get("provenance") else "LIVE",
        )
        sess.add(transcript)
        sess.commit()

    try:
        if session is not None:
            _save_transcript(session)
        else:
            with Session(engine) as owned_sess:
                _save_transcript(owned_sess)
    except Exception as e:
        logging.warning(f"Failed to persist debate transcript to database: {e}")

    return debate_result
