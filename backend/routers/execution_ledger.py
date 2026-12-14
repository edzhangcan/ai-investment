"""
FastAPI REST Router for Closed-Loop TFSA Execution Ledger, CSV Import,
CRA Annual Trade Counter, Behavioral Override Attribution, & Family Risk Budget (PL-751).
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlmodel import Session

from backend.database import get_session
from backend.services.execution_ledger_service import (
    compute_ledger_attribution,
    compute_unified_risk_budget,
    create_execution,
    delete_execution,
    evaluate_and_dispatch_barbell_alert,
    reconcile_holdings_to_ledger,
    import_csv_executions,
    list_executions,
)

router = APIRouter(prefix="/api/ledger", tags=["Execution Ledger & Family Risk Budget"])


class CreateExecutionRequest(BaseModel):
    trade_date: Optional[str] = None
    account_bucket: str = Field(default="TFSA_SELF")
    symbol: str
    action: str = Field(default="BUY")
    shares: float = Field(gt=0.0)
    fill_price: float = Field(gt=0.0)
    currency: Optional[str] = None
    fx_rate_cad: Optional[float] = Field(default=None, gt=0.0)
    commission_cad: float = Field(default=0.0, ge=0.0)
    strategy_profile: str = Field(default="PRISM_SHIELD_2X")
    followed_model: bool = Field(default=True)
    override_reason: Optional[str] = None


class ImportCsvRequest(BaseModel):
    csv_text: str
    default_account_bucket: str = Field(default="TFSA_SELF")
    default_fx_rate_cad: float = Field(default=1.368, gt=0.0)


class RiskCheckAlertRequest(BaseModel):
    strategy_profile: str = Field(default="PRISM_SHIELD_2X")
    index_equity_cad: Optional[float] = Field(default=None, ge=0.0)
    beta_cap: float = Field(default=2.0, gt=0.0)
    lang: str = Field(default="en")
    use_live: bool = Field(default=False)


@router.get("/executions")
def get_execution_logs(
    response: Response,
    account_bucket: Optional[str] = Query(default=None),
    symbol: Optional[str] = Query(default=None),
    year: Optional[int] = Query(default=None),
    strategy_profile: Optional[str] = Query(default=None),
    session: Session = Depends(get_session),
):
    response.headers["Cache-Control"] = "no-store"
    items = list_executions(
        session,
        account_bucket=account_bucket,
        symbol=symbol,
        year=year,
        strategy_profile=strategy_profile,
    )
    return {"count": len(items), "items": items}


@router.post("/executions")
def add_execution_log(payload: CreateExecutionRequest, session: Session = Depends(get_session)):
    try:
        item = create_execution(session, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"status": "ok", "item": item}


@router.delete("/executions/{log_id}")
def remove_execution_log(log_id: int, session: Session = Depends(get_session)):
    deleted = delete_execution(session, log_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Execution log not found")
    return {"status": "ok", "deleted_id": log_id}


@router.post("/import-csv")
def import_executions_csv(payload: ImportCsvRequest, session: Session = Depends(get_session)):
    try:
        res = import_csv_executions(
            session,
            csv_text=payload.csv_text,
            default_account_bucket=payload.default_account_bucket,
            default_fx_rate_cad=payload.default_fx_rate_cad,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"status": "ok", **res}


@router.get("/attribution")
def get_ledger_attribution(
    response: Response,
    account_bucket: Optional[str] = Query(default="ALL"),
    year: Optional[int] = Query(default=None),
    initial_capital_cad: float = Query(default=25000.0, ge=0.0),
    use_live: bool = Query(default=False),
    session: Session = Depends(get_session),
):
    response.headers["Cache-Control"] = "no-store"
    return compute_ledger_attribution(
        session,
        account_bucket=account_bucket,
        year=year,
        initial_capital_cad=initial_capital_cad,
        use_live=use_live,
    )


@router.get("/risk-budget")
def get_unified_risk_budget(
    response: Response,
    strategy_profile: str = Query(default="PRISM_SHIELD_2X"),
    index_equity_cad: Optional[float] = Query(default=None, ge=0.0),
    single_stock_cap_pct: float = Query(default=4.0, gt=0.0),
    satellite_cap_pct: float = Query(default=20.0, gt=0.0),
    beta_cap: float = Query(default=2.0, gt=0.0),
    use_live: bool = Query(default=False),
    session: Session = Depends(get_session),
):
    response.headers["Cache-Control"] = "no-store"
    return compute_unified_risk_budget(
        session,
        strategy_profile=strategy_profile,
        index_equity_cad=index_equity_cad,
        single_stock_cap_pct=single_stock_cap_pct,
        satellite_cap_pct=satellite_cap_pct,
        beta_cap=beta_cap,
        use_live=use_live,
    )


@router.post("/risk-budget/check-alert")
def check_and_dispatch_risk_alert(payload: RiskCheckAlertRequest, session: Session = Depends(get_session)):
    return evaluate_and_dispatch_barbell_alert(
        session,
        strategy_profile=payload.strategy_profile,
        index_equity_cad=payload.index_equity_cad,
        beta_cap=payload.beta_cap,
        lang=payload.lang,
        use_live=payload.use_live,
    )


@router.post("/reconcile-holdings")
def reconcile_holdings(
    account_bucket: str = Query(default="TFSA_SELF"),
    strategy_profile: str = Query(default="PRISM_SHIELD_2X"),
    session: Session = Depends(get_session),
):
    """Idempotently imports active HOLDING positions into TradeExecutionLogDB."""
    return reconcile_holdings_to_ledger(session, account_bucket=account_bucket, strategy_profile=strategy_profile)
