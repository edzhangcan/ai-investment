"""
FastAPI Router for the Standalone "Too Busy" 10-Minute EOD Systematic Index Tool (Tab 5)
and App-Launch Daily Advice & Action Signal Banner.
Completely isolated from existing Prism Loop single-stock and macro engines.
"""

from datetime import date, datetime
from typing import Optional, Dict, Any
from zoneinfo import ZoneInfo
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, Query, Response
from sqlmodel import Session, select
from backend.database import get_session
from backend.engines.too_busy_engine import TooBusyEngine
from backend.models.db_models import TradeExecutionLogDB, UserWatchlistDB

router = APIRouter(prefix="/api/too-busy", tags=["Too Busy 10-Min EOD Strategy"])


class TooBusyRebalanceRequest(BaseModel):
    strategy_profile: Optional[str] = Field(default=None)
    strategy_mode: str = Field(default="TOO_BUSY_LONG_ONLY")
    vol_throttle_mode: str = Field(default="OFF")
    profit_lock_mode: str = Field(default="OFF")
    event_guardrail_enabled: bool = Field(default=True)
    avg_long_entry_price: Optional[float] = Field(default=None, gt=0.0)
    peak_long_price: Optional[float] = Field(default=None, gt=0.0)
    days_since_last_entry: Optional[int] = Field(default=None, ge=0)
    min_hold_days: Optional[int] = Field(default=None, ge=0, le=60)
    market: str = Field(default="US")
    account_type: str = Field(default="ROTH_IRA")
    has_usd_subaccount: bool = Field(default=True)
    cash_balance: float = Field(default=2000.0, ge=0.0)
    current_long_shares: int = Field(default=50, ge=0)
    current_secondary_shares: int = Field(default=0, ge=0)
    current_short_shares: int = Field(default=0, ge=0)
    current_gold_shares: int = Field(default=0, ge=0)
    current_bond_shares: int = Field(default=0, ge=0)
    current_cash_etf_shares: int = Field(default=20, ge=0)
    hysteresis_pct: float = Field(default=10.0, ge=0.0, le=50.0)
    cold_start_pilot_enabled: bool = Field(default=True)
    opened_intraday_today: bool = Field(default=False)
    custom_long_price: Optional[float] = Field(default=None)
    custom_secondary_price: Optional[float] = Field(default=None)
    custom_short_price: Optional[float] = Field(default=None)
    custom_gold_price: Optional[float] = Field(default=None)
    custom_bond_price: Optional[float] = Field(default=None)
    custom_cash_etf_price: Optional[float] = Field(default=None)
    override_target_long_pct: Optional[float] = Field(default=None)
    override_target_short_pct: Optional[float] = Field(default=None)
    lang: str = Field(default="en")
    use_live: bool = Field(default=True)
    force_refresh: bool = Field(default=False)


def _resolve_days_since_last_entry(session: Session, payload: TooBusyRebalanceRequest) -> Optional[int]:
    """Hydrates days_since_last_entry from TradeExecutionLogDB latest BUY when not explicitly provided."""
    if payload.days_since_last_entry is not None:
        return int(payload.days_since_last_entry)
    try:
        prof = TooBusyEngine.resolve_strategy_profile(payload.strategy_profile)
        prof_id = str(prof["id"]) if prof is not None else None
        mkt = (payload.market or "US").strip().upper()
        stmt = (
            select(TradeExecutionLogDB)
            .where(TradeExecutionLogDB.action == "BUY")
            .order_by(TradeExecutionLogDB.trade_date.desc(), TradeExecutionLogDB.id.desc())
        )
        rows = session.exec(stmt).all()
        if not rows:
            return None
        target_symbols = set()
        if prof is not None:
            m_map = (prof.get("vehicles") or {}).get("CA" if mkt == "CA" else "US") or {}
            if m_map.get("long"):
                target_symbols.add(str(m_map["long"]).upper())
            if m_map.get("secondary"):
                target_symbols.add(str(m_map["secondary"]).upper())
        else:
            target_symbols.update({"TQQQ", "TQQQ.TO", "QLD", "QQQ", "QQQ.TO"})
        latest_match = next(
            (
                r for r in rows
                if str(r.symbol or "").upper() in target_symbols
                or (prof_id is not None and str(r.strategy_profile or "") == prof_id)
            ),
            None,
        )
        if latest_match is None or not latest_match.trade_date:
            return None
        buy_dt = date.fromisoformat(str(latest_match.trade_date)[:10])
        today_et = datetime.now(ZoneInfo("America/New_York")).date()
        return max(0, (today_et - buy_dt).days)
    except Exception:
        return None


def _extract_shared_ticket_kwargs(payload: TooBusyRebalanceRequest) -> Dict[str, Any]:
    """Maps shared portfolio state fields once to prevent drift between /daily-advice and /rebalance-ticket."""
    return {
        "strategy_profile": payload.strategy_profile,
        "strategy_mode": payload.strategy_mode,
        "vol_throttle_mode": payload.vol_throttle_mode,
        "profit_lock_mode": payload.profit_lock_mode,
        "event_guardrail_enabled": payload.event_guardrail_enabled,
        "avg_long_entry_price": payload.avg_long_entry_price,
        "peak_long_price": payload.peak_long_price,
        "days_since_last_entry": payload.days_since_last_entry,
        "min_hold_days": payload.min_hold_days,
        "market": payload.market,
        "account_type": payload.account_type,
        "has_usd_subaccount": payload.has_usd_subaccount,
        "cash_balance": payload.cash_balance,
        "current_long_shares": payload.current_long_shares,
        "current_secondary_shares": payload.current_secondary_shares,
        "current_short_shares": payload.current_short_shares,
        "current_gold_shares": payload.current_gold_shares,
        "current_bond_shares": payload.current_bond_shares,
        "current_cash_etf_shares": payload.current_cash_etf_shares,
        "hysteresis_pct": payload.hysteresis_pct,
        "cold_start_pilot_enabled": payload.cold_start_pilot_enabled,
        "opened_intraday_today": payload.opened_intraday_today,
        "override_target_long_pct": payload.override_target_long_pct,
        "lang": payload.lang,
        "use_live": payload.use_live,
        "force_refresh": payload.force_refresh,
    }


@router.get("/regime")
def get_too_busy_regime(
    response: Response,
    strategy_profile: Optional[str] = Query(default=None),
    strategy_mode: str = Query(default="TOO_BUSY_LONG_ONLY"),
    vol_throttle_mode: str = Query(default="OFF"),
    profit_lock_mode: str = Query(default="OFF"),
    event_guardrail_enabled: bool = Query(default=True),
    market: str = Query(default="US"),
    lang: str = Query(default="en"),
    use_live: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
):
    """Evaluates live ^NDX features, S1-S7 sub-strategies, beginner guide, and ETF matrices."""
    response.headers["Cache-Control"] = "no-store"
    return TooBusyEngine.evaluate_live_regime(
        strategy_profile=strategy_profile,
        strategy_mode=strategy_mode,
        vol_throttle_mode=vol_throttle_mode,
        profit_lock_mode=profit_lock_mode,
        event_guardrail_enabled=event_guardrail_enabled,
        market=market,
        lang=lang,
        use_live=use_live,
        force_refresh=force_refresh,
    )


@router.get("/cross-border-duet")
def get_too_busy_cross_border_duet(
    response: Response,
    usd_capital: float = Query(default=4000.0, ge=0.0),
    cad_capital: float = Query(default=4000.0, ge=0.0),
    lang: str = Query(default="en"),
    use_live: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
):
    """Calculates blended cross-border allocation across US (USD 3x Dual) + Canada (CAD 2x Long-Only) accounts."""
    response.headers["Cache-Control"] = "no-store"
    return TooBusyEngine.compute_cross_border_duet(
        usd_equity=usd_capital,
        cad_equity=cad_capital,
        lang=lang,
        use_live=use_live,
        force_refresh=force_refresh,
    )


@router.get("/daily-advice")
def get_too_busy_daily_advice(
    response: Response,
    strategy_profile: Optional[str] = Query(default=None),
    strategy_mode: str = Query(default="TOO_BUSY_LONG_ONLY"),
    vol_throttle_mode: str = Query(default="OFF"),
    profit_lock_mode: str = Query(default="OFF"),
    event_guardrail_enabled: bool = Query(default=True),
    market: str = Query(default="US"),
    lang: str = Query(default="en"),
    use_live: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
):
    """Returns default Daily Advice & Action Signal for App Launch."""
    response.headers["Cache-Control"] = "no-store"
    return TooBusyEngine.get_daily_launch_advice(
        strategy_profile=strategy_profile,
        strategy_mode=strategy_mode,
        vol_throttle_mode=vol_throttle_mode,
        profit_lock_mode=profit_lock_mode,
        event_guardrail_enabled=event_guardrail_enabled,
        market=market,
        lang=lang,
        use_live=use_live,
        force_refresh=force_refresh,
    )


@router.post("/daily-advice")
def post_too_busy_daily_advice(
    payload: TooBusyRebalanceRequest,
    response: Response,
    session: Session = Depends(get_session),
):
    """Returns personalized App-Launch Daily Advice & Action Signal based on saved <$10K holdings."""
    response.headers["Cache-Control"] = "no-store"
    kwargs = _extract_shared_ticket_kwargs(payload)
    kwargs["days_since_last_entry"] = _resolve_days_since_last_entry(session, payload)
    return TooBusyEngine.get_daily_launch_advice(**kwargs)


def _load_display_only_holdings(session: Session) -> list[Dict[str, Any]]:
    """Loads bucket=='HOLDING' rows strictly for display-only Nasdaq beta overlap telemetry (never mutates QQU sizing)."""
    try:
        rows = session.exec(
            select(UserWatchlistDB).where(UserWatchlistDB.bucket == "HOLDING")
        ).all()
        return [
            {
                "symbol": str(r.symbol or "").upper().strip(),
                "shares_held": float(r.shares_held or 0.0),
                "buy_in_price": float(r.buy_in_price or 0.0),
            }
            for r in rows
            if r.symbol
        ]
    except Exception:
        return []


@router.post("/rebalance-ticket")
def calculate_too_busy_rebalance_ticket(
    payload: TooBusyRebalanceRequest,
    response: Response,
    session: Session = Depends(get_session),
):
    """Generates an exact whole-share <$10K EOD Rebalance Ticket with 10% hysteresis and PDT/Tax/FX audits."""
    response.headers["Cache-Control"] = "no-store"
    kwargs = _extract_shared_ticket_kwargs(payload)
    kwargs["days_since_last_entry"] = _resolve_days_since_last_entry(session, payload)
    res = TooBusyEngine.compute_rebalance_ticket(
        **kwargs,
        custom_long_price=payload.custom_long_price,
        custom_secondary_price=payload.custom_secondary_price,
        custom_short_price=payload.custom_short_price,
        custom_gold_price=payload.custom_gold_price,
        custom_bond_price=payload.custom_bond_price,
        custom_cash_etf_price=payload.custom_cash_etf_price,
        override_target_short_pct=payload.override_target_short_pct,
        stock_holdings=_load_display_only_holdings(session),
    )
    res.pop("_regime", None)
    return res


@router.get("/backtest")
def get_too_busy_backtest(
    response: Response,
    horizon: str = Query(default="16Y_POST_2010"),
    strategy_profile: Optional[str] = Query(default=None),
    strategy_mode: str = Query(default="TOO_BUSY_LONG_ONLY"),
    vol_throttle_mode: str = Query(default="OFF"),
    profit_lock_mode: Optional[str] = Query(default=None),
    hysteresis_pct: Optional[float] = Query(default=None),
    initial_capital: float = Query(default=10000.0),
    cad_unhedged: bool = Query(default=False),
    min_hold_days: Optional[int] = Query(default=None),
    lang: str = Query(default="en"),
    use_live: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
):
    """Runs the multi-decade realistic leveraged ETF backtest (deducting 2x Fed Funds financing drag & 0.95% ER)."""
    response.headers["Cache-Control"] = "no-store"
    return TooBusyEngine.run_backtest(
        horizon=horizon,
        strategy_profile=strategy_profile,
        strategy_mode=strategy_mode,
        vol_throttle_mode=vol_throttle_mode,
        profit_lock_mode=profit_lock_mode,
        hysteresis_pct=hysteresis_pct,
        initial_capital=initial_capital,
        cad_unhedged=cad_unhedged,
        min_hold_days=min_hold_days,
        lang=lang,
        use_live=use_live,
        force_refresh=force_refresh,
    )
