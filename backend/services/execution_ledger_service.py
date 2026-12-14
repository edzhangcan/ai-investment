"""
Execution Ledger, CRA TFSA Trade Counter, Behavioral Override Attribution,
and Unified Family Portfolio Barbell Risk Budget Service (`PL-751`).
"""

import csv
import io
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlmodel import Session, select

from backend.models.db_models import (
    PriceAlertLogDB,
    PushAlertConfigDB,
    TradeExecutionLogDB,
    UserWatchlistDB,
    get_utc_now,
)

VALID_ACCOUNT_BUCKETS = ("TFSA_SELF", "TFSA_SPOUSE", "RRSP")
TFSA_BUCKETS = ("TFSA_SELF", "TFSA_SPOUSE")
VALID_ACTIONS = ("BUY", "SELL")
VALID_CURRENCIES = ("CAD", "USD")

# Conservative stock-vs-^NDX beta proxies for unified portfolio risk computation
_STOCK_NDX_BETA_MAP: Dict[str, float] = {
    "NVDA": 1.65,
    "AMD": 1.60,
    "AVGO": 1.35,
    "MSFT": 1.05,
    "AAPL": 1.00,
    "GOOGL": 1.10,
    "AMZN": 1.15,
    "META": 1.25,
    "TSLA": 1.75,
    "SNDK": 1.45,
    "QLD": 2.00,
    "QQU.TO": 2.00,
    "TQQQ": 3.00,
    "TQQQ.TO": 3.00,
    "QQQ": 1.00,
    "QQC.TO": 1.00,
    "HXQ.TO": 1.00,
    "GLD": 0.15,
    "CGL.TO": 0.15,
    "SGOV": 0.00,
    "CASH.TO": 0.00,
    "CBIL.TO": 0.00,
    "XGRO": 0.60,
    "XIC": 0.55,
    "XDIV": 0.45,
    "XDU": 0.65,
    "VSC": 0.05,
}


def normalize_account_bucket(raw: Optional[str]) -> str:
    b = (raw or "TFSA_SELF").strip().upper()
    return b if b in VALID_ACCOUNT_BUCKETS else "TFSA_SELF"


def _normalize_action(raw: Optional[str]) -> str:
    a = (raw or "BUY").strip().upper()
    return a if a in VALID_ACTIONS else "BUY"


def _normalize_currency(raw: Optional[str], symbol: str = "") -> str:
    c = (raw or "").strip().upper()
    if c in VALID_CURRENCIES:
        return c
    return "CAD" if symbol.upper().endswith(".TO") else "USD"


def _serialize_log(row: TradeExecutionLogDB) -> Dict[str, Any]:
    notional_cad = round(
        float(row.shares) * float(row.fill_price) * (float(row.fx_rate_cad) if row.currency == "USD" else 1.0),
        2,
    )
    return {
        "id": row.id,
        "trade_date": row.trade_date,
        "account_bucket": row.account_bucket,
        "symbol": row.symbol,
        "action": row.action,
        "shares": float(row.shares),
        "fill_price": float(row.fill_price),
        "currency": row.currency,
        "fx_rate_cad": float(row.fx_rate_cad),
        "commission_cad": float(row.commission_cad),
        "notional_cad": notional_cad,
        "strategy_profile": row.strategy_profile,
        "followed_model": bool(row.followed_model),
        "override_reason": row.override_reason,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def list_executions(
    session: Session,
    account_bucket: Optional[str] = None,
    symbol: Optional[str] = None,
    year: Optional[int] = None,
    strategy_profile: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Lists logged executions sorted newest-first using SQL WHERE filters."""
    stmt = select(TradeExecutionLogDB)
    b_filter = account_bucket.strip().upper() if account_bucket and account_bucket.upper() != "ALL" else None
    s_filter = symbol.strip().upper() if symbol and symbol.strip() else None
    p_filter = strategy_profile.strip().upper() if strategy_profile and strategy_profile.upper() != "ALL" else None
    y_prefix = f"{int(year)}-" if year else None

    if b_filter:
        stmt = stmt.where(TradeExecutionLogDB.account_bucket == b_filter)
    if s_filter:
        stmt = stmt.where(TradeExecutionLogDB.symbol == s_filter)
    if p_filter:
        stmt = stmt.where(TradeExecutionLogDB.strategy_profile == p_filter)
    if y_prefix:
        stmt = stmt.where(TradeExecutionLogDB.trade_date.like(f"{y_prefix}%"))

    stmt = stmt.order_by(TradeExecutionLogDB.trade_date.desc(), TradeExecutionLogDB.id.desc())
    rows = session.exec(stmt).all()
    return [_serialize_log(r) for r in rows]


def create_execution(session: Session, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Validates and inserts one TradeExecutionLogDB row."""
    sym = str(payload.get("symbol") or "").strip().upper()
    if not sym:
        raise ValueError("symbol is required")
    shares = float(payload.get("shares") or 0.0)
    fill_price = float(payload.get("fill_price") or 0.0)
    if shares <= 0 or fill_price <= 0:
        raise ValueError("shares and fill_price must be > 0")

    currency = _normalize_currency(payload.get("currency"), sym)
    fx_raw = payload.get("fx_rate_cad")
    if fx_raw is not None and float(fx_raw) > 0:
        fx_rate = float(fx_raw)
    elif currency == "CAD":
        fx_rate = 1.0
    else:
        from backend.services.fx_service import get_usdcad_rate
        fx_rate = float(get_usdcad_rate()["rate"])
    trade_date = str(payload.get("trade_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")).strip()[:10]

    row = TradeExecutionLogDB(
        trade_date=trade_date,
        account_bucket=normalize_account_bucket(payload.get("account_bucket")),
        symbol=sym,
        action=_normalize_action(payload.get("action")),
        shares=round(shares, 6),
        fill_price=round(fill_price, 4),
        currency=currency,
        fx_rate_cad=round(fx_rate, 4),
        commission_cad=round(max(0.0, float(payload.get("commission_cad") or 0.0)), 2),
        strategy_profile=str(payload.get("strategy_profile") or "PRISM_SHIELD_2X").strip().upper(),
        followed_model=bool(payload.get("followed_model", True)),
        override_reason=(str(payload.get("override_reason")).strip() or None)
        if payload.get("override_reason") is not None
        else None,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return _serialize_log(row)


def delete_execution(session: Session, log_id: int) -> bool:
    row = session.get(TradeExecutionLogDB, log_id)
    if not row:
        return False
    session.delete(row)
    session.commit()
    return True


def import_csv_executions(
    session: Session,
    csv_text: str,
    default_account_bucket: str = "TFSA_SELF",
    default_fx_rate_cad: float = 1.368,
) -> Dict[str, Any]:
    """Parses broker CSV text (Wealthsimple/Questrade/IBKR or standard columns) and bulk-inserts rows."""
    cleaned = (csv_text or "").strip()
    if not cleaned:
        raise ValueError("csv_text is empty")

    reader = csv.DictReader(io.StringIO(cleaned))
    if not reader.fieldnames:
        raise ValueError("CSV missing header row")

    def _pick(r: Dict[str, Any], *keys: str, default: Any = None) -> Any:
        lower_map = {str(k).strip().lower(): v for k, v in r.items() if k is not None}
        for k in keys:
            if k in lower_map and str(lower_map[k]).strip() != "":
                return lower_map[k]
        return default

    inserted: List[Dict[str, Any]] = []
    errors: List[str] = []
    for idx, raw_row in enumerate(reader, start=2):
        try:
            sym = _pick(raw_row, "symbol", "ticker")
            shares = _pick(raw_row, "shares", "quantity", "qty")
            price = _pick(raw_row, "fill_price", "price", "execution_price")
            if not sym or not shares or not price:
                raise ValueError("missing symbol, shares, or fill_price")

            followed_raw = str(_pick(raw_row, "followed_model", "followed", default="true")).strip().lower()
            followed_bool = followed_raw not in ("false", "0", "no", "n", "override")
            curr = _normalize_currency(_pick(raw_row, "currency", default=""), str(sym))
            fx = _pick(raw_row, "fx_rate_cad", "fx_rate", default=(1.0 if curr == "CAD" else default_fx_rate_cad))

            item = create_execution(
                session,
                {
                    "trade_date": _pick(raw_row, "trade_date", "date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d")),
                    "account_bucket": _pick(raw_row, "account_bucket", "account", default=default_account_bucket),
                    "symbol": sym,
                    "action": _pick(raw_row, "action", "side", "type", default="BUY"),
                    "shares": float(shares),
                    "fill_price": float(price),
                    "currency": curr,
                    "fx_rate_cad": float(fx),
                    "commission_cad": float(_pick(raw_row, "commission_cad", "commission", "fee", default=0.0)),
                    "strategy_profile": _pick(raw_row, "strategy_profile", "strategy", default="PRISM_SHIELD_2X"),
                    "followed_model": followed_bool,
                    "override_reason": _pick(raw_row, "override_reason", "notes", default=None),
                },
            )
            inserted.append(item)
        except Exception as exc:
            errors.append(f"Row {idx}: {exc}")

    return {
        "inserted_count": len(inserted),
        "skipped_count": len(errors),
        "errors": errors,
        "items": inserted,
    }


def _resolve_mark_prices_cad(
    symbols: List[str],
    default_fx: float = 1.368,
    use_live: bool = False,
) -> Dict[str, float]:
    """Resolves current CAD prices for open ledger positions without breaking offline determinism."""
    from backend.engines.too_busy_engine import TooBusyEngine

    prices: Dict[str, float] = {}
    for sym in symbols:
        s = sym.upper().strip()
        base = float(TooBusyEngine.fetch_live_price(s, use_live=use_live) if use_live else TooBusyEngine.DEFAULT_ETF_PRICES.get(s, 100.0))
        if s.endswith(".TO"):
            prices[s] = round(base, 2)
        else:
            prices[s] = round(base * default_fx, 2)
    return prices


def compute_ledger_attribution(
    session: Session,
    account_bucket: Optional[str] = None,
    year: Optional[int] = None,
    initial_capital_cad: float = 25000.0,
    use_live: bool = False,
) -> Dict[str, Any]:
    """
    Computes live CAD equity attribution, CRA YTD TFSA trade counter & zone,
    behavioral override P&L delta (Followed Model vs Overrode Model),
    and monthly retrospective summary.
    """
    all_rows = session.exec(
        select(TradeExecutionLogDB).order_by(TradeExecutionLogDB.trade_date.asc(), TradeExecutionLogDB.id.asc())
    ).all()

    target_year = int(year or datetime.now(timezone.utc).year)
    y_prefix = f"{target_year}-"
    b_filter = account_bucket.strip().upper() if account_bucket and account_bucket.upper() != "ALL" else None

    filtered_rows = [
        r for r in all_rows
        if (not b_filter or r.account_bucket == b_filter)
    ]

    # CRA Annual TFSA Trade Counter strictly counts YTD trades inside TFSA buckets
    tfsa_self_ytd = sum(1 for r in all_rows if r.account_bucket == "TFSA_SELF" and str(r.trade_date).startswith(y_prefix))
    tfsa_spouse_ytd = sum(1 for r in all_rows if r.account_bucket == "TFSA_SPOUSE" and str(r.trade_date).startswith(y_prefix))
    rrsp_ytd = sum(1 for r in all_rows if r.account_bucket == "RRSP" and str(r.trade_date).startswith(y_prefix))
    tfsa_total_ytd = tfsa_self_ytd + tfsa_spouse_ytd

    if b_filter == "TFSA_SELF":
        cra_trade_count = tfsa_self_ytd
    elif b_filter == "TFSA_SPOUSE":
        cra_trade_count = tfsa_spouse_ytd
    elif b_filter == "RRSP":
        cra_trade_count = 0  # RRSP has no CRA business-income day-trading test
    else:
        cra_trade_count = tfsa_total_ytd

    if cra_trade_count <= 24:
        cra_zone = "GREEN"
        cra_label_en = "Low-Churn Tax-Free Safe Zone (<= 24 trades/yr)"
        cra_label_zh = "TFSA 安全低频区间 (年内 <= 24 笔，远离 CRA 营业收入审查)"
    elif cra_trade_count <= 39:
        cra_zone = "CAUTION"
        cra_label_en = "Moderate Churn Zone (25–39 trades/yr — batch via 25% hysteresis)"
        cra_label_zh = "中频提醒区间 (年内 25–39 笔 — 建议坚持 25% 迟滞阈值防高频)"
    else:
        cra_zone = "HIGH_CHURN_WARNING"
        cra_label_en = "High-Churn CRA Scrutiny Alert (>= 40 trades/yr)"
        cra_label_zh = "高频警告 (>= 40 笔 — 触发 CRA 频繁交易审查警戒线，请立即降低换手)"

    # Replay trades per (account_bucket, symbol) to track avg cost & realized P&L + behavioral split
    pos_state: Dict[Tuple[str, str], Dict[str, Any]] = {}
    cash_cad = float(initial_capital_cad)
    total_realized_cad = 0.0
    total_commissions_cad = 0.0
    followed_realized_cad = 0.0
    override_realized_cad = 0.0
    followed_trades = 0
    override_trades = 0
    monthly_map: Dict[str, Dict[str, Any]] = {}
    equity_curve: List[Dict[str, Any]] = []

    for idx, r in enumerate(filtered_rows):
        fx = float(r.fx_rate_cad) if r.currency == "USD" else 1.0
        unit_cad = float(r.fill_price) * fx
        notional_cad = float(r.shares) * unit_cad
        comm_cad = float(r.commission_cad)
        total_commissions_cad += comm_cad

        if r.followed_model:
            followed_trades += 1
        else:
            override_trades += 1

        month_key = str(r.trade_date)[:7]
        m_rec = monthly_map.setdefault(
            month_key,
            {
                "month": month_key,
                "trade_count": 0,
                "tfsa_trades": 0,
                "followed_count": 0,
                "override_count": 0,
                "gross_turnover_cad": 0.0,
                "commissions_cad": 0.0,
                "realized_pnl_cad": 0.0,
            },
        )
        m_rec["trade_count"] += 1
        if r.account_bucket in TFSA_BUCKETS:
            m_rec["tfsa_trades"] += 1
        if r.followed_model:
            m_rec["followed_count"] += 1
        else:
            m_rec["override_count"] += 1
        m_rec["gross_turnover_cad"] = round(m_rec["gross_turnover_cad"] + notional_cad, 2)
        m_rec["commissions_cad"] = round(m_rec["commissions_cad"] + comm_cad, 2)

        key = (r.account_bucket, r.symbol)
        st = pos_state.setdefault(
            key,
            {
                "shares": 0.0,
                "avg_cost_cad": 0.0,
                "last_unit_cad": unit_cad,
                "followed_shares": 0.0,
                "override_shares": 0.0,
                "last_followed": bool(r.followed_model),
            },
        )
        st["last_unit_cad"] = unit_cad
        st["last_followed"] = bool(r.followed_model)

        if r.action == "BUY":
            new_sh = st["shares"] + float(r.shares)
            old_cost = st["shares"] * st["avg_cost_cad"]
            st["avg_cost_cad"] = (old_cost + notional_cad + comm_cad) / max(1e-9, new_sh)
            st["shares"] = new_sh
            if r.followed_model:
                st["followed_shares"] += float(r.shares)
            else:
                st["override_shares"] += float(r.shares)
            cash_cad -= (notional_cad + comm_cad)
        else:
            sell_sh = min(float(r.shares), st["shares"]) if st["shares"] > 0 else float(r.shares)
            pnl_trade = (unit_cad - st["avg_cost_cad"]) * sell_sh - comm_cad
            st["shares"] = max(0.0, st["shares"] - sell_sh)
            if r.followed_model:
                followed_realized_cad += pnl_trade
            else:
                override_realized_cad += pnl_trade
            total_realized_cad += pnl_trade
            m_rec["realized_pnl_cad"] = round(m_rec["realized_pnl_cad"] + pnl_trade, 2)
            cash_cad += (notional_cad - comm_cad)

        mark_eq = cash_cad + sum(p["shares"] * p["last_unit_cad"] for p in pos_state.values() if p["shares"] > 0)
        # Normalized Prism Shield 2x model curve baseline for visual comparison
        model_eq = initial_capital_cad * ((1.0 + 0.21 / 252.0) ** ((idx + 1) * 8))
        equity_curve.append(
            {
                "date": r.trade_date,
                "real_cad_nav": round(mark_eq, 2),
                "model_cad_nav": round(model_eq, 2),
            }
        )

    from backend.services.fx_service import get_usdcad_rate

    fx_meta = get_usdcad_rate(use_live=use_live)
    live_fx_rate = float(fx_meta["rate"])
    open_syms = list({sym for (_, sym), p in pos_state.items() if p["shares"] > 0})
    mark_prices = _resolve_mark_prices_cad(open_syms, default_fx=live_fx_rate, use_live=use_live) if open_syms else {}

    open_positions: List[Dict[str, Any]] = []
    total_holdings_cad = 0.0
    total_unrealized_cad = 0.0
    followed_unrealized_cad = 0.0
    override_unrealized_cad = 0.0

    for (bkt, sym), p in pos_state.items():
        if p["shares"] <= 0:
            continue
        mark_cad = float(mark_prices.get(sym, p["last_unit_cad"]))
        mkt_val = p["shares"] * mark_cad
        unr_pnl = (mark_cad - p["avg_cost_cad"]) * p["shares"]
        total_holdings_cad += mkt_val
        total_unrealized_cad += unr_pnl
        if p["last_followed"] or p["followed_shares"] >= p["override_shares"]:
            followed_unrealized_cad += unr_pnl
        else:
            override_unrealized_cad += unr_pnl
        open_positions.append(
            {
                "account_bucket": bkt,
                "symbol": sym,
                "shares": round(p["shares"], 4),
                "avg_cost_cad": round(p["avg_cost_cad"], 2),
                "mark_price_cad": round(mark_cad, 2),
                "market_value_cad": round(mkt_val, 2),
                "unrealized_pnl_cad": round(unr_pnl, 2),
            }
        )

    current_cad_nav = round(cash_cad + total_holdings_cad, 2)
    followed_total_pnl = round(followed_realized_cad + followed_unrealized_cad, 2)
    override_total_pnl = round(override_realized_cad + override_unrealized_cad, 2)

    return {
        "year": target_year,
        "account_bucket": b_filter or "ALL",
        "initial_capital_cad": round(initial_capital_cad, 2),
        "current_cad_nav": current_cad_nav,
        "cash_cad": round(cash_cad, 2),
        "holdings_value_cad": round(total_holdings_cad, 2),
        "total_realized_pnl_cad": round(total_realized_cad, 2),
        "total_unrealized_pnl_cad": round(total_unrealized_cad, 2),
        "total_commissions_cad": round(total_commissions_cad, 2),
        "cra_tfsa_counter": {
            "year": target_year,
            "tfsa_trade_count_ytd": cra_trade_count,
            "tfsa_self_ytd": tfsa_self_ytd,
            "tfsa_spouse_ytd": tfsa_spouse_ytd,
            "rrsp_ytd": rrsp_ytd,
            "zone": cra_zone,
            "soft_green_max": 24,
            "caution_max": 39,
            "label_en": cra_label_en,
            "label_zh": cra_label_zh,
        },
        "behavioral_attribution": {
            "followed_trades": followed_trades,
            "override_trades": override_trades,
            "model_followed_pnl_cad": followed_total_pnl,
            "override_pnl_cad": override_total_pnl,
            "override_alpha_cad": round(override_total_pnl - followed_total_pnl, 2),
        },
        "open_positions": open_positions,
        "monthly_retro": [monthly_map[k] for k in sorted(monthly_map.keys(), reverse=True)],
        "fx_rate_used": live_fx_rate,
        "fx_provenance": fx_meta["provenance"],
        "equity_curve": equity_curve,
    }


def compute_unified_risk_budget(
    session: Session,
    strategy_profile: str = "PRISM_SHIELD_2X",
    index_equity_cad: Optional[float] = None,
    single_stock_cap_pct: float = 4.0,
    satellite_cap_pct: float = 20.0,
    beta_cap: float = 2.0,
    use_live: bool = False,
) -> Dict[str, Any]:
    """
    Combines Tab 3 active HOLDING stocks (`UserWatchlistDB`) + active Tab 2 Index Sleeve
    to audit 4% Single-Stock Cap, 20% Total Satellite Cap, Effective ^NDX Beta vs 2.0x Cap,
    and Unified 1.5-sigma Daily CAD Account Risk.
    """
    from backend.engines.too_busy_engine import TooBusyEngine

    regime = TooBusyEngine.evaluate_live_regime(
        strategy_profile=strategy_profile,
        strategy_mode="TOO_BUSY_LONG_ONLY",
        market="CA",
        use_live=use_live,
    )
    vehicles = regime.get("vehicles") or {}
    index_lev = float(vehicles.get("leverage") or 2.0)
    index_long_pct = float(regime.get("target_long_pct") or 0.0)
    rvol_ndx = float((regime.get("features") or {}).get("rvol_10_pct") or 18.0)

    from backend.services.fx_service import get_usdcad_rate

    fx_meta = get_usdcad_rate(use_live=use_live)
    live_fx_rate = float(fx_meta["rate"])

    # Pull active Tab 3 HOLDINGS (satellite equities)
    holdings_rows = session.exec(
        select(UserWatchlistDB).where(UserWatchlistDB.bucket == "HOLDING")
    ).all()

    satellites: List[Dict[str, Any]] = []
    sat_total_cad = 0.0
    for h in holdings_rows:
        sym = str(h.symbol).upper().strip()
        px = float(h.buy_in_price or 100.0)
        if use_live:
            live_px, _ = TooBusyEngine.fetch_live_price_with_provenance(sym, use_live=True)
            if live_px and live_px > 0:
                px = float(live_px)
        sh = float(h.shares_held or 0.0)
        fx = 1.0 if (sym.endswith(".TO") or sym.endswith(".V")) else live_fx_rate
        val_cad = round(px * sh * fx, 2) if sh > 0 else round(float(h.portfolio_allocation_pct or 0.0) / 100.0 * float(index_equity_cad or 25000.0), 2)
        sat_total_cad += val_cad
        beta_vs_ndx = float(_STOCK_NDX_BETA_MAP.get(sym, 1.15))
        satellites.append(
            {
                "symbol": sym,
                "company_name": h.company_name,
                "shares": sh,
                "value_cad": val_cad,
                "beta_vs_ndx": beta_vs_ndx,
            }
        )

    eff_index_cad = float(index_equity_cad) if index_equity_cad is not None else 25000.0
    total_portfolio_cad = max(1.0, round(eff_index_cad + sat_total_cad, 2))
    index_weight = eff_index_cad / total_portfolio_cad
    sat_weight_pct = round((sat_total_cad / total_portfolio_cad) * 100.0, 2)

    index_beta_contrib = round(index_weight * (index_long_pct / 100.0) * index_lev, 3)
    sat_beta_contrib = 0.0
    single_stock_breaches: List[Dict[str, Any]] = []

    for s in satellites:
        wt_pct = round((s["value_cad"] / total_portfolio_cad) * 100.0, 2)
        s["weight_pct"] = wt_pct
        s["breaches_4pct_cap"] = bool(wt_pct > single_stock_cap_pct)
        sat_beta_contrib += (wt_pct / 100.0) * s["beta_vs_ndx"]
        if wt_pct > single_stock_cap_pct:
            single_stock_breaches.append(
                {"symbol": s["symbol"], "weight_pct": wt_pct, "cap_pct": single_stock_cap_pct}
            )

    sat_beta_contrib = round(sat_beta_contrib, 3)
    effective_ndx_beta = round(index_beta_contrib + sat_beta_contrib, 3)
    satellite_cap_breached = bool(sat_weight_pct > satellite_cap_pct)
    beta_cap_breached = bool(effective_ndx_beta > beta_cap)

    daily_sigma_ndx = max(0.005, (rvol_ndx / 100.0) / math.sqrt(252.0))
    projected_1_5sigma_pct = round(effective_ndx_beta * 1.5 * daily_sigma_ndx * 100.0, 2)
    projected_1_5sigma_cad = round(total_portfolio_cad * (projected_1_5sigma_pct / 100.0), 2)

    breaches: List[Dict[str, str]] = []
    for br in single_stock_breaches:
        breaches.append(
            {
                "code": "SINGLE_STOCK_OVER_4PCT",
                "message_en": f"{br['symbol']} is {br['weight_pct']}% of family portfolio (> {single_stock_cap_pct:.0f}% barbell cap).",
                "message_zh": f"{br['symbol']} 占总资产 {br['weight_pct']}%（突破单只卫星股 {single_stock_cap_pct:.0f}% 硬上限）。",
            }
        )
    if satellite_cap_breached:
        breaches.append(
            {
                "code": "SATELLITES_OVER_20PCT",
                "message_en": f"Total satellite stocks = {sat_weight_pct}% (> {satellite_cap_pct:.0f}% barbell cap).",
                "message_zh": f"个股卫星总仓位达 {sat_weight_pct}%（突破 {satellite_cap_pct:.0f}% 杠铃上限）。",
            }
        )
    if beta_cap_breached:
        breaches.append(
            {
                "code": "EFFECTIVE_NDX_BETA_OVER_CAP",
                "message_en": f"Effective ^NDX Beta = {effective_ndx_beta}x (> {beta_cap:.1f}x portfolio guardrail).",
                "message_zh": f"家族总有效纳指 Beta 达 {effective_ndx_beta}x（超出 {beta_cap:.1f}x 组合风控天花板）。",
            }
        )

    return {
        "strategy_profile": strategy_profile,
        "total_portfolio_cad": total_portfolio_cad,
        "index_sleeve_cad": round(eff_index_cad, 2),
        "index_target_long_pct": index_long_pct,
        "index_leverage": index_lev,
        "satellite_total_cad": round(sat_total_cad, 2),
        "satellite_weight_pct": sat_weight_pct,
        "satellite_cap_pct": satellite_cap_pct,
        "single_stock_cap_pct": single_stock_cap_pct,
        "effective_ndx_beta": effective_ndx_beta,
        "index_beta_contribution": index_beta_contrib,
        "satellite_beta_contribution": sat_beta_contrib,
        "beta_cap": beta_cap,
        "fx_rate_used": live_fx_rate,
        "fx_provenance": fx_meta["provenance"],
        "projected_1_5sigma_pct": projected_1_5sigma_pct,
        "projected_1_5sigma_cad": projected_1_5sigma_cad,
        "rvol_ndx_10_pct": rvol_ndx,
        "is_barbell_compliant": len(breaches) == 0,
        "single_stock_breaches": single_stock_breaches,
        "satellite_cap_breached": satellite_cap_breached,
        "beta_cap_breached": beta_cap_breached,
        "breaches": breaches,
        "satellites": satellites,
    }


def evaluate_and_dispatch_barbell_alert(
    session: Session,
    strategy_profile: str = "PRISM_SHIELD_2X",
    index_equity_cad: Optional[float] = None,
    beta_cap: float = 2.0,
    lang: str = "en",
    use_live: bool = False,
) -> Dict[str, Any]:
    """Evaluates unified portfolio risk budget and dispatches Discord alert + DB log on guardrail breach."""
    from backend.engines.push_notifier import PushNotifier

    budget = compute_unified_risk_budget(
        session,
        strategy_profile=strategy_profile,
        index_equity_cad=index_equity_cad,
        beta_cap=beta_cap,
        use_live=use_live,
    )
    if not budget["breaches"]:
        return {"status": "ok", "dispatched": False, "budget": budget}

    summary = " | ".join(b["message_zh" if lang == "zh" else "message_en"] for b in budget["breaches"])
    cfg = session.exec(select(PushAlertConfigDB)).first()
    discord_sent = False
    if cfg and cfg.is_discord_enabled and cfg.discord_webhook_url:
        res = PushNotifier.send_portfolio_risk_alert(
            cfg.discord_webhook_url,
            budget=budget,
            lang=lang,
        )
        discord_sent = bool(res.get("success"))

    session.add(
        PriceAlertLogDB(
            symbol="BARBELL_RISK",
            company_name="Unified Family Risk Budget",
            current_price=float(budget["effective_ndx_beta"]),
            target_buy_price=float(beta_cap),
            notification_channel="DISCORD" if discord_sent else "IN_APP",
            status="RISK_GUARDRAIL_BREACH",
            message=summary,
            triggered_at=get_utc_now(),
        )
    )
    session.commit()
    return {"status": "breach_detected", "dispatched": discord_sent, "budget": budget}


def reconcile_holdings_to_ledger(
    session: Session,
    account_bucket: str = "TFSA_SELF",
    strategy_profile: str = "PRISM_SHIELD_2X",
) -> Dict[str, Any]:
    """
    Idempotently seeds TradeExecutionLogDB BUY rows for active `HOLDING` rows in
    UserWatchlistDB that have zero matching BUY executions in the ledger.
    """
    from backend.services.fx_service import get_usdcad_rate

    holdings = session.exec(select(UserWatchlistDB).where(UserWatchlistDB.bucket == "HOLDING")).all()
    existing_logs = session.exec(select(TradeExecutionLogDB)).all()
    existing_buy_syms = {str(r.symbol).upper().strip() for r in existing_logs if r.action == "BUY"}

    fx_rate = float(get_usdcad_rate()["rate"])
    inserted: List[Dict[str, Any]] = []
    skipped = 0
    for h in holdings:
        sym = str(h.symbol or "").upper().strip()
        if not sym or sym in existing_buy_syms:
            skipped += 1
            continue
        shares = float(h.shares_held or 0.0)
        px = float(h.buy_in_price or 0.0)
        if shares <= 0 or px <= 0:
            skipped += 1
            continue
        is_ca = sym.endswith(".TO") or sym.endswith(".V")
        curr = "CAD" if is_ca else "USD"
        row = TradeExecutionLogDB(
            trade_date=str(h.buy_in_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"))[:10],
            account_bucket=normalize_account_bucket(account_bucket),
            symbol=sym,
            action="BUY",
            shares=round(shares, 6),
            fill_price=round(px, 4),
            currency=curr,
            fx_rate_cad=1.0 if curr == "CAD" else fx_rate,
            commission_cad=0.0,
            strategy_profile=strategy_profile.strip().upper(),
            followed_model=True,
            override_reason="Synced from Tab 3 Holding position",
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        inserted.append(_serialize_log(row))
        existing_buy_syms.add(sym)

    return {"status": "ok", "inserted_count": len(inserted), "skipped_count": skipped, "items": inserted}
