"""
Price Alerts REST Router
Exposes trigger history logs and trigger evaluation endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select, delete
from typing import Annotated, List, Optional
from pydantic import BaseModel
from datetime import datetime

from backend.database import get_session
from backend.models.db_models import PriceAlertLogDB
from backend.services.alert_engine import alert_engine

router = APIRouter(prefix="/api/alerts", tags=["Price Alerts"])

_SYSTEM_NON_TICKER_SYMBOLS = {"BARBELL_RISK", "PRE_MARKET", "EOD_KANBAN", "SYSTEM"}


class PriceAlertLogResponseSchema(BaseModel):
    id: int
    symbol: str
    company_name: str
    current_price: float
    target_buy_price: float
    live_price: Optional[float] = None
    live_target_price: Optional[float] = None
    notification_channel: str
    status: str
    message: str
    triggered_at: datetime


@router.get("/history", response_model=List[PriceAlertLogResponseSchema])
def get_alert_history(
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    session: Session = Depends(get_session),
):
    """Returns immutable historical alert audit records plus optional additive live_price telemetry."""
    logs = session.exec(
        select(PriceAlertLogDB).order_by(PriceAlertLogDB.triggered_at.desc()).limit(limit)
    ).all()
    if not logs:
        return []

    from backend.data_sources.data_provider import DataProviderManager
    from backend.models.db_models import UserWatchlistDB

    watchlist_map = {w.symbol.upper(): w for w in session.exec(select(UserWatchlistDB)).all()}
    unique_syms = list(
        dict.fromkeys(
            [
                log.symbol.upper()
                for log in logs
                if log.symbol and log.symbol.upper() not in _SYSTEM_NON_TICKER_SYMBOLS
            ]
        )
    )
    quotes_map = {}
    if unique_syms:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(8, len(unique_syms))) as executor:
            fetched = list(executor.map(DataProviderManager.get_stock_data, unique_syms))
        quotes_map = dict(zip(unique_syms, fetched))

    enriched = []
    for log in logs:
        sym = (log.symbol or "").upper()
        stock_data = quotes_map.get(sym) if sym in quotes_map else None
        live_p = round(float(stock_data["current_price"]), 2) if (stock_data and stock_data.get("current_price")) else None
        w_item = watchlist_map.get(sym)
        live_target = round(float(w_item.target_buy_price), 2) if (w_item and w_item.target_buy_price) else None

        enriched.append(
            PriceAlertLogResponseSchema(
                id=log.id,
                symbol=log.symbol,
                company_name=log.company_name,
                current_price=round(float(log.current_price), 2),
                target_buy_price=round(float(log.target_buy_price), 2),
                live_price=live_p,
                live_target_price=live_target,
                notification_channel=log.notification_channel,
                status=log.status,
                message=log.message,
                triggered_at=log.triggered_at,
            )
        )
    return enriched

@router.post("/trigger-check")
def trigger_price_alert_check(session: Session = Depends(get_session)):
    """Manually evaluates watchlist target buy prices against live market quotes (offloaded off event loop)."""
    import asyncio

    results = asyncio.run(alert_engine.evaluate_watchlist_alerts(session))
    return {
        "status": "ok",
        "alerts_triggered_count": len(results),
        "triggered_alerts": results
    }

class FalsificationNotifyRequest(BaseModel):
    symbol: str
    company_name: Optional[str] = None
    current_price: float
    bottom_threshold: float
    reason: Optional[str] = None
    lang: Optional[str] = "en"

@router.post("/notify-falsification")
def notify_falsification(payload: FalsificationNotifyRequest, session: Session = Depends(get_session)):
    """Dispatches an immediate Falsification Trigger alert to in-app log and Discord webhook."""
    import asyncio
    from backend.services.notification_dispatcher import dispatcher
    from backend.models.db_models import get_utc_now

    # Save log entry
    log_entry = PriceAlertLogDB(
        symbol=payload.symbol.upper(),
        company_name=payload.company_name or payload.symbol.upper(),
        current_price=payload.current_price,
        target_buy_price=payload.bottom_threshold,
        notification_channel="IN_APP",
        status="FALSIFICATION_TRIGGERED",
        message=f"🚨 Falsification Triggered: ${payload.symbol.upper()} breached bottom threshold (${payload.current_price} < ${payload.bottom_threshold})",
        triggered_at=get_utc_now()
    )
    session.add(log_entry)
    session.commit()
    session.refresh(log_entry)

    dispatch_res = asyncio.run(dispatcher.dispatch_price_alert(
        symbol=payload.symbol.upper(),
        company_name=payload.company_name or payload.symbol.upper(),
        current_price=payload.current_price,
        target_buy_price=payload.bottom_threshold,
        session=session,
        alert_type="FALSIFICATION"
    ))

    return {
        "status": "ok",
        "log_id": log_entry.id,
        "symbol": payload.symbol.upper(),
        "current_price": payload.current_price,
        "bottom_threshold": payload.bottom_threshold,
        "dispatch": dispatch_res
    }

@router.delete("/history")
def clear_all_alert_history(session: Session = Depends(get_session)):
    """Clears all triggered price alert history records in a single bulk SQL statement."""
    result = session.exec(delete(PriceAlertLogDB))
    session.commit()
    return {"status": "ok", "deleted_count": int(getattr(result, "rowcount", 0) or 0)}

@router.delete("/history/{alert_id}")
def delete_alert_history_item(alert_id: int, session: Session = Depends(get_session)):
    """Deletes a specific alert history record."""
    log = session.get(PriceAlertLogDB, alert_id)
    if not log:
        raise HTTPException(status_code=404, detail="Alert record not found")
    session.delete(log)
    session.commit()
    return {"status": "ok", "deleted_id": alert_id}

