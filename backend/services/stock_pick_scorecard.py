"""
==============================================================================
Equity Lab Diversifier Correlation & Forward-Return Alpha Scorecard (PL-752)
==============================================================================
1. Computes 1-year rolling daily-return Pearson correlation vs. ^NDX for stock
   recommendation candidates (`< 0.55` TRUE_DIVERSIFIER, `0.55-0.74` MODERATE_CORR,
   `>= 0.75` HIGH_NDX_OVERLAP).
2. Captures daily `IN_BUY_ZONE` + `RIGHT_SIDE` sniper picks into
   `StockPickSnapshotDB` along with benchmark QQQ & SPY entry prices.
3. Scores realized 30D / 90D / 180D stock returns and excess alpha vs. QQQ & SPY.
==============================================================================
"""

from __future__ import annotations

import logging
import math
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlmodel import Session, select

from backend.core.resilience import BROWSER_USER_AGENT, create_ttl_cache, fetch_json_resilient
from backend.models.db_models import StockPickSnapshotDB, get_utc_now

logger = logging.getLogger(__name__)

_1Y_CLOSES_CACHE = create_ttl_cache("pl752_1y_closes", max_size=256, default_ttl=3600.0)

# Conservative heuristic 1Y ^NDX correlations for offline/deterministic fallback
_HEURISTIC_SYMBOL_NDX_CORR: Dict[str, float] = {
    # High-NDX Tech Overlap (>= 0.75)
    "NVDA": 0.84, "MSFT": 0.83, "AAPL": 0.79, "GOOGL": 0.80, "AMZN": 0.82,
    "META": 0.78, "AVGO": 0.81, "AMD": 0.80, "CRM": 0.76, "ADBE": 0.75,
    "ORCL": 0.75, "CSCO": 0.71, "QCOM": 0.77, "TXN": 0.76, "AMAT": 0.79,
    "NOW": 0.78, "NFLX": 0.74, "TSLA": 0.76, "SNPS": 0.81, "CDNS": 0.81,
    "PLTR": 0.77, "NET": 0.76, "DDOG": 0.78, "ZS": 0.75, "SMCI": 0.77,
    "ARM": 0.82, "CRWD": 0.76, "PANW": 0.75, "SHOP.TO": 0.77, "DSG.TO": 0.68,
    "KXS.TO": 0.67, "OTEX.TO": 0.65,
    # True Diversifiers (< 0.55) — Energy, Pipelines, Gold/Materials, Staples, Utilities, Banks
    "XOM": 0.34, "CVX": 0.36, "COP": 0.33, "EOG": 0.35, "SLB": 0.38,
    "MPC": 0.37, "PSX": 0.39, "VLO": 0.38, "WMB": 0.42, "KMI": 0.36,
    "OXY": 0.34, "DVN": 0.35, "ET": 0.39, "FCX": 0.48, "NEM": 0.22,
    "CF": 0.31, "JNJ": 0.28, "PG": 0.29, "KO": 0.27, "PEP": 0.32,
    "UNH": 0.36, "LLY": 0.43, "BRK-B": 0.51, "CB": 0.39, "PGR": 0.35,
    "COST": 0.53, "WMT": 0.38, "DIS": 0.49,
    "SU.TO": 0.32, "CNQ.TO": 0.31, "CVE.TO": 0.34, "IMO.TO": 0.30,
    "ENB.TO": 0.29, "TRP.TO": 0.28, "TOU.TO": 0.27, "PPL.TO": 0.31,
    "ARX.TO": 0.26, "KEY.TO": 0.30, "WCP.TO": 0.32, "MEG.TO": 0.33,
    "FTS.TO": 0.21, "EMA.TO": 0.22, "H.TO": 0.20, "RY.TO": 0.46,
    "TD.TO": 0.44, "BMO.TO": 0.47, "BNS.TO": 0.42, "NA.TO": 0.48,
    "ABX.TO": 0.19, "AEM.TO": 0.18, "K.TO": 0.21, "WPM.TO": 0.24,
    "FNV.TO": 0.22, "CNR.TO": 0.47, "CP.TO": 0.49, "ATD.TO": 0.35,
    "DOL.TO": 0.33, "L.TO": 0.25, "MRU.TO": 0.23, "IFC.TO": 0.38,
    "NTR.TO": 0.30, "CSU.TO": 0.52,
}


def _get_ny_tz() -> ZoneInfo | timezone:
    try:
        return ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=-5))


def _fetch_1y_daily_closes(symbol: str, use_live: bool = True) -> List[Tuple[str, float]]:
    """
    Fetches up to 1 year of daily closes [(YYYY-MM-DD, close)] from Yahoo chart API.
    Returns [] cleanly if use_live=False or Yahoo is unreachable.
    """
    if not use_live:
        return []
    sym = symbol.upper().strip()
    cached = _1Y_CLOSES_CACHE.get(sym)
    if cached is not None:
        return cached

    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=1y&interval=1d"
    data = fetch_json_resilient(
        url,
        host_key="yahoo_chart",
        timeout=5.0,
        retries=1,
        extra_headers={"User-Agent": BROWSER_USER_AGENT},
    )
    if not isinstance(data, dict):
        return []
    results = data.get("chart", {}).get("result") or []
    if not results:
        return []

    chart = results[0]
    ts_list = chart.get("timestamp") or []
    closes = ((chart.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    ny_tz = _get_ny_tz()

    out: List[Tuple[str, float]] = []
    seen_dates = set()
    for ts, c in zip(ts_list, closes):
        if ts is None or c is None:
            continue
        try:
            c_val = float(c)
            if c_val <= 0:
                continue
            d_str = datetime.fromtimestamp(int(ts), tz=ny_tz).strftime("%Y-%m-%d")
            if d_str not in seen_dates:
                seen_dates.add(d_str)
                out.append((d_str, round(c_val, 4)))
        except (TypeError, ValueError):
            continue

    if out:
        _1Y_CLOSES_CACHE.set(sym, out)
    return out


def compute_daily_return_correlation(
    stock_closes: Sequence[Tuple[str, float]],
    ndx_closes: Sequence[Tuple[str, float]],
    min_obs: int = 20,
) -> Optional[float]:
    """
    Computes Pearson correlation between overlapping daily simple returns of `stock` and `^NDX`.
    Returns None when overlapping return pairs are fewer than `min_obs`.
    """
    if len(stock_closes) < min_obs + 1 or len(ndx_closes) < min_obs + 1:
        return None

    stock_map = dict(stock_closes)
    ndx_map = dict(ndx_closes)
    common_dates = sorted(set(stock_map.keys()) & set(ndx_map.keys()))
    if len(common_dates) < min_obs + 1:
        return None

    rs: List[float] = []
    rn: List[float] = []
    for i in range(1, len(common_dates)):
        d_prev, d_curr = common_dates[i - 1], common_dates[i]
        s0, s1 = stock_map[d_prev], stock_map[d_curr]
        n0, n1 = ndx_map[d_prev], ndx_map[d_curr]
        if s0 <= 0 or n0 <= 0:
            continue
        rs.append((s1 / s0) - 1.0)
        rn.append((n1 / n0) - 1.0)

    n = len(rs)
    if n < min_obs:
        return None

    mean_s = sum(rs) / n
    mean_n = sum(rn) / n
    cov = sum((rs[i] - mean_s) * (rn[i] - mean_n) for i in range(n))
    var_s = sum((rs[i] - mean_s) ** 2 for i in range(n))
    var_n = sum((rn[i] - mean_n) ** 2 for i in range(n))
    denom = math.sqrt(var_s * var_n)
    if denom <= 1e-12:
        return 0.0

    corr = max(-1.0, min(1.0, cov / denom))
    return round(corr, 3)


def classify_diversifier_tier(corr: Optional[float]) -> Dict[str, Any]:
    """
    Tags stocks against 1-year ^NDX correlation thresholds:
      - `< 0.55`  -> `TRUE_DIVERSIFIER`
      - `0.55..0.74` -> `MODERATE_CORR`
      - `>= 0.75` -> `HIGH_NDX_OVERLAP`
    """
    eff_corr = round(float(corr), 3) if corr is not None else 0.62
    if eff_corr < 0.55:
        return {
            "ndx_correlation_1y": eff_corr,
            "diversifier_tag": "TRUE_DIVERSIFIER",
            "diversifier_badge_en": "TRUE DIVERSIFIER",
            "diversifier_badge_zh": "真分散低相关",
        }
    if eff_corr >= 0.75:
        return {
            "ndx_correlation_1y": eff_corr,
            "diversifier_tag": "HIGH_NDX_OVERLAP",
            "diversifier_badge_en": "HIGH NDX OVERLAP",
            "diversifier_badge_zh": "高纳指重叠",
        }
    return {
        "ndx_correlation_1y": eff_corr,
        "diversifier_tag": "MODERATE_CORR",
        "diversifier_badge_en": "MODERATE ^NDX CORR",
        "diversifier_badge_zh": "中等纳指相关性",
    }


def _heuristic_corr_for_symbol(symbol: str, sector: str = "") -> float:
    sym = symbol.upper().strip()
    if sym in _HEURISTIC_SYMBOL_NDX_CORR:
        return _HEURISTIC_SYMBOL_NDX_CORR[sym]
    sec = (sector or "").lower()
    if any(k in sec for k in ("energy", "oil", "gas", "utility", "utilities", "gold", "mining", "consumer staple", "pipeline")):
        return 0.36
    if any(k in sec for k in ("bank", "financial", "insurance", "rail", "industrial")):
        return 0.52
    if any(k in sec for k in ("tech", "semiconductor", "software", "cloud", "ai")):
        return 0.79
    return 0.62


def enrich_recommendation_correlation(
    item: Dict[str, Any],
    sector: str = "",
    ndx_closes: Optional[Sequence[Tuple[str, float]]] = None,
    use_live: bool = False,
) -> Dict[str, Any]:
    """Attaches `ndx_correlation_1y` and diversifier tier labels onto a recommendation dict in-place."""
    sym = str(item.get("symbol") or "").upper().strip()
    corr: Optional[float] = None
    if use_live and sym:
        b_ndx = ndx_closes if ndx_closes is not None else _fetch_1y_daily_closes("^NDX", use_live=True)
        if b_ndx:
            stk_closes = _fetch_1y_daily_closes(sym, use_live=True)
            corr = compute_daily_return_correlation(stk_closes, b_ndx)

    if corr is None:
        existing = item.get("ndx_correlation_1y")
        if existing is not None:
            try:
                corr = float(existing)
            except (TypeError, ValueError):
                corr = _heuristic_corr_for_symbol(sym, sector or str(item.get("sector") or ""))
        else:
            corr = _heuristic_corr_for_symbol(sym, sector or str(item.get("sector") or ""))

    meta = classify_diversifier_tier(corr)
    item.update(meta)
    return item


def _resolve_entry_price(symbol: str, use_live: bool = True) -> Optional[float]:
    from backend.engines.too_busy_engine import TooBusyEngine

    px = TooBusyEngine.fetch_live_price(symbol, use_live=use_live)
    return round(float(px), 4) if px and float(px) > 0 else None


def capture_daily_sniper_picks(
    session: Session,
    recommendations_payload: Optional[Dict[str, Any]] = None,
    country: str = "US",
    pick_date: Optional[str] = None,
    use_live: bool = True,
) -> Dict[str, Any]:
    """
    Persists daily SNIPER candidates (`action_status == 'IN_BUY_ZONE'` AND
    `batting_zone == 'RIGHT_SIDE'`) into `StockPickSnapshotDB` alongside entry
    benchmarks `QQQ` and `SPY`. Idempotent per `(pick_date, symbol, country)`.
    """
    from backend.engines.recommendation_engine import RecommendationEngine

    ctry = (country or "US").upper().strip()
    if ctry not in ("US", "CA"):
        ctry = "US"

    target_date = pick_date or datetime.now(_get_ny_tz()).strftime("%Y-%m-%d")
    payload = recommendations_payload
    if payload is None:
        payload = RecommendationEngine.get_top_recommendations(force_refresh=False, lang="en", country=ctry)

    pools = [
        ("SECTOR", payload.get("sector_overweight_stocks") or []),
        ("OVERALL", payload.get("overall_recommended_stocks") or payload.get("recommended_stocks") or []),
        ("GOLD", payload.get("gold_nugget_stocks") or []),
    ]

    candidates_by_sym: Dict[str, Tuple[str, Dict[str, Any]]] = {}
    for cat_name, items in pools:
        for stk in items:
            if not isinstance(stk, dict):
                continue
            sym = str(stk.get("symbol") or "").upper().strip()
            if not sym or sym in candidates_by_sym:
                continue
            if stk.get("action_status") == "IN_BUY_ZONE" and stk.get("batting_zone") == "RIGHT_SIDE":
                candidates_by_sym[sym] = (cat_name, stk)

    if not candidates_by_sym:
        return {"pick_date": target_date, "country": ctry, "captured_count": 0, "skipped_existing": 0}

    qqq_entry = _resolve_entry_price("QQQ", use_live=use_live) or 520.0
    spy_entry = _resolve_entry_price("SPY", use_live=use_live) or 595.0

    captured = 0
    skipped = 0
    for sym, (cat_name, stk) in candidates_by_sym.items():
        existing = session.exec(
            select(StockPickSnapshotDB).where(
                StockPickSnapshotDB.pick_date == target_date,
                StockPickSnapshotDB.symbol == sym,
                StockPickSnapshotDB.country == ctry,
            )
        ).first()
        if existing is not None:
            skipped += 1
            continue

        entry_px = float(stk.get("current_price") or 0.0)
        if entry_px <= 0:
            continue

        enrich_recommendation_correlation(stk, use_live=False)
        snap = StockPickSnapshotDB(
            pick_date=target_date,
            symbol=sym,
            company_name=str(stk.get("company_name") or sym),
            country=ctry,
            category=cat_name,
            action_status=str(stk.get("action_status") or "IN_BUY_ZONE"),
            batting_zone=str(stk.get("batting_zone") or "RIGHT_SIDE"),
            entry_price=round(entry_px, 4),
            currency=str(stk.get("currency") or ("CAD" if ctry == "CA" else "USD")),
            ndx_correlation_1y=stk.get("ndx_correlation_1y"),
            diversifier_tag=str(stk.get("diversifier_tag") or "MODERATE_CORR"),
            macro_alignment_score=stk.get("macro_alignment_score"),
            fundamental_score=stk.get("fundamental_score"),
            pricing_score=stk.get("pricing_score"),
            qqq_entry_price=qqq_entry,
            spy_entry_price=spy_entry,
            created_at=get_utc_now(),
        )
        session.add(snap)
        captured += 1

    session.commit()
    return {
        "pick_date": target_date,
        "country": ctry,
        "captured_count": captured,
        "skipped_existing": skipped,
    }


def _find_close_on_or_after(closes: Sequence[Tuple[str, float]], target_date_str: str) -> Optional[float]:
    for d_str, px in closes:
        if d_str >= target_date_str and px > 0:
            return float(px)
    return None


def score_due_stock_picks(
    session: Session,
    as_of_date: Optional[str] = None,
    use_live: bool = True,
    custom_bars: Optional[Dict[str, Sequence[Tuple[str, float]]]] = None,
) -> Dict[str, Any]:
    """
    Scores due 30D / 90D / 180D forward returns and excess alpha vs. QQQ & SPY
    on captured `StockPickSnapshotDB` rows.
    """
    ref_date_str = as_of_date or datetime.now(_get_ny_tz()).strftime("%Y-%m-%d")
    ref_date = date.fromisoformat(ref_date_str)

    rows = session.exec(select(StockPickSnapshotDB)).all()
    if not rows:
        return {"as_of_date": ref_date_str, "scored_30d": 0, "scored_90d": 0, "scored_180d": 0}

    bars_cache: Dict[str, Sequence[Tuple[str, float]]] = {}
    if custom_bars:
        for k, v in custom_bars.items():
            bars_cache[k.upper().strip()] = sorted(v, key=lambda x: x[0])

    def _get_bars(sym: str) -> Sequence[Tuple[str, float]]:
        s = sym.upper().strip()
        if s not in bars_cache:
            bars_cache[s] = _fetch_1y_daily_closes(s, use_live=use_live)
        return bars_cache[s]

    scored_counts = {30: 0, 90: 0, 180: 0}
    horizon_cfg = (
        (30, "return_30d_pct", "qqq_return_30d_pct", "alpha_vs_qqq_30d_pct", "spy_return_30d_pct", "alpha_vs_spy_30d_pct", "scored_30d_at"),
        (90, "return_90d_pct", "qqq_return_90d_pct", "alpha_vs_qqq_90d_pct", "spy_return_90d_pct", "alpha_vs_spy_90d_pct", "scored_90d_at"),
        (180, "return_180d_pct", "qqq_return_180d_pct", "alpha_vs_qqq_180d_pct", "spy_return_180d_pct", "alpha_vs_spy_180d_pct", "scored_180d_at"),
    )

    dirty = False
    for row in rows:
        try:
            p_date = date.fromisoformat(row.pick_date)
        except ValueError:
            continue
        if row.entry_price <= 0:
            continue

        elapsed = (ref_date - p_date).days
        for horizon_days, ret_attr, qqq_ret_attr, alpha_qqq_attr, spy_ret_attr, alpha_spy_attr, scored_at_attr in horizon_cfg:
            if elapsed < horizon_days or getattr(row, ret_attr) is not None:
                continue

            target_str = (p_date + timedelta(days=horizon_days)).isoformat()
            stk_close = _find_close_on_or_after(_get_bars(row.symbol), target_str)
            if stk_close is None:
                continue

            stk_ret = round(((stk_close / row.entry_price) - 1.0) * 100.0, 2)
            setattr(row, ret_attr, stk_ret)

            if row.qqq_entry_price and row.qqq_entry_price > 0:
                q_close = _find_close_on_or_after(_get_bars("QQQ"), target_str)
                if q_close is not None:
                    q_ret = round(((q_close / row.qqq_entry_price) - 1.0) * 100.0, 2)
                    setattr(row, qqq_ret_attr, q_ret)
                    setattr(row, alpha_qqq_attr, round(stk_ret - q_ret, 2))

            if row.spy_entry_price and row.spy_entry_price > 0:
                s_close = _find_close_on_or_after(_get_bars("SPY"), target_str)
                if s_close is not None:
                    s_ret = round(((s_close / row.spy_entry_price) - 1.0) * 100.0, 2)
                    setattr(row, spy_ret_attr, s_ret)
                    setattr(row, alpha_spy_attr, round(stk_ret - s_ret, 2))

            setattr(row, scored_at_attr, get_utc_now())
            scored_counts[horizon_days] += 1
            dirty = True

    if dirty:
        session.commit()

    return {
        "as_of_date": ref_date_str,
        "scored_30d": scored_counts[30],
        "scored_90d": scored_counts[90],
        "scored_180d": scored_counts[180],
    }


def _summarize_horizon(rows: Sequence[StockPickSnapshotDB], days: int) -> Dict[str, Any]:
    ret_attr = f"return_{days}d_pct"
    alpha_qqq_attr = f"alpha_vs_qqq_{days}d_pct"
    alpha_spy_attr = f"alpha_vs_spy_{days}d_pct"

    rets = [getattr(r, ret_attr) for r in rows if getattr(r, ret_attr) is not None]
    alpha_qqqs = [getattr(r, alpha_qqq_attr) for r in rows if getattr(r, alpha_qqq_attr) is not None]
    alpha_spys = [getattr(r, alpha_spy_attr) for r in rows if getattr(r, alpha_spy_attr) is not None]

    return {
        "horizon_days": days,
        "scored_count": len(rets),
        "avg_return_pct": round(sum(rets) / len(rets), 2) if rets else None,
        "avg_alpha_vs_qqq_pct": round(sum(alpha_qqqs) / len(alpha_qqqs), 2) if alpha_qqqs else None,
        "avg_alpha_vs_spy_pct": round(sum(alpha_spys) / len(alpha_spys), 2) if alpha_spys else None,
        "win_rate_vs_qqq_pct": round((sum(1 for x in alpha_qqqs if x > 0) / len(alpha_qqqs)) * 100.0, 1) if alpha_qqqs else None,
        "win_rate_vs_spy_pct": round((sum(1 for x in alpha_spys if x > 0) / len(alpha_spys)) * 100.0, 1) if alpha_spys else None,
    }


def get_stock_pick_scorecard_summary(
    session: Session,
    country: str = "ALL",
    days: int = 365,
    limit: int = 40,
) -> Dict[str, Any]:
    """Returns Equity Lab forward-return scorecard KPIs, diversifier cohort stats, and snapshots."""
    ctry = (country or "ALL").upper().strip()
    cutoff = (datetime.now(_get_ny_tz()).date() - timedelta(days=max(1, days))).isoformat()

    stmt = select(StockPickSnapshotDB).where(StockPickSnapshotDB.pick_date >= cutoff)
    if ctry in ("US", "CA"):
        stmt = stmt.where(StockPickSnapshotDB.country == ctry)
    rows = session.exec(stmt.order_by(StockPickSnapshotDB.pick_date.desc(), StockPickSnapshotDB.id.desc())).all()

    true_div_rows = [r for r in rows if r.diversifier_tag == "TRUE_DIVERSIFIER"]
    overlap_rows = [r for r in rows if r.diversifier_tag == "HIGH_NDX_OVERLAP"]

    div_30_qqq = [r.alpha_vs_qqq_30d_pct for r in true_div_rows if r.alpha_vs_qqq_30d_pct is not None]
    ov_30_qqq = [r.alpha_vs_qqq_30d_pct for r in overlap_rows if r.alpha_vs_qqq_30d_pct is not None]

    from backend.data_sources.data_provider import DataProviderManager, FALLBACK_STOCK_DATA
    today_d = datetime.now(_get_ny_tz()).date()

    def _fast_cached_px(sym: str) -> Optional[float]:
        u = str(sym or "").upper().strip()
        with DataProviderManager._LOCK:
            cached = DataProviderManager._CACHE.get(u)
            if isinstance(cached, dict) and float(cached.get("current_price") or 0.0) > 0:
                return float(cached["current_price"])
        fb = FALLBACK_STOCK_DATA.get(u)
        if isinstance(fb, dict) and float(fb.get("current_price") or 0.0) > 0:
            return float(fb["current_price"])
        return None

    qqq_now_px = _fast_cached_px("QQQ")
    snapshots = []
    for r in rows[:limit]:
        try:
            d_elapsed = max(0, (today_d - date.fromisoformat(r.pick_date)).days)
        except ValueError:
            d_elapsed = 0
        now_px = _fast_cached_px(r.symbol)
        mtm_ret = round(((now_px / r.entry_price) - 1.0) * 100.0, 2) if (now_px and r.entry_price > 0) else None
        qqq_mtm = round(((qqq_now_px / r.qqq_entry_price) - 1.0) * 100.0, 2) if (qqq_now_px and r.qqq_entry_price and r.qqq_entry_price > 0) else None
        mtm_alpha_qqq = round(mtm_ret - qqq_mtm, 2) if (mtm_ret is not None and qqq_mtm is not None) else None
        snapshots.append({
            "id": r.id,
            "pick_date": r.pick_date,
            "days_elapsed": d_elapsed,
            "current_price_mtm": round(now_px, 2) if now_px is not None else None,
            "mtm_return_pct": mtm_ret,
            "mtm_alpha_vs_qqq_pct": mtm_alpha_qqq,
            "symbol": r.symbol,
            "company_name": r.company_name,
            "country": r.country,
            "category": r.category,
            "action_status": r.action_status,
            "batting_zone": r.batting_zone,
            "entry_price": r.entry_price,
            "currency": r.currency,
            "ndx_correlation_1y": r.ndx_correlation_1y,
            "diversifier_tag": r.diversifier_tag,
            "return_30d_pct": r.return_30d_pct,
            "alpha_vs_qqq_30d_pct": r.alpha_vs_qqq_30d_pct,
            "alpha_vs_spy_30d_pct": r.alpha_vs_spy_30d_pct,
            "return_90d_pct": r.return_90d_pct,
            "alpha_vs_qqq_90d_pct": r.alpha_vs_qqq_90d_pct,
            "alpha_vs_spy_90d_pct": r.alpha_vs_spy_90d_pct,
            "return_180d_pct": r.return_180d_pct,
            "alpha_vs_qqq_180d_pct": r.alpha_vs_qqq_180d_pct,
            "alpha_vs_spy_180d_pct": r.alpha_vs_spy_180d_pct,
        })

    return {
        "country": ctry,
        "lookback_days": days,
        "summary": {
            "total_picks": len(rows),
            "true_diversifier_count": len(true_div_rows),
            "high_ndx_overlap_count": len(overlap_rows),
            "true_diversifier_avg_alpha_30d_vs_qqq_pct": round(sum(div_30_qqq) / len(div_30_qqq), 2) if div_30_qqq else None,
            "high_overlap_avg_alpha_30d_vs_qqq_pct": round(sum(ov_30_qqq) / len(ov_30_qqq), 2) if ov_30_qqq else None,
            "horizons": {
                "30d": _summarize_horizon(rows, 30),
                "90d": _summarize_horizon(rows, 90),
                "180d": _summarize_horizon(rows, 180),
            },
        },
        "snapshots": snapshots,
    }
