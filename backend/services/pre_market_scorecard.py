"""
==============================================================================
Pre-Market Forecast Accuracy Scorecard Service (PL-746.2)
==============================================================================
Persists 09:20 ET pre-market range predictions (strictly TQQQ/TQQQ.TO + user
HOLDING rows — zero WATCHLIST contamination), scores settled trading sessions
after 16:05 ET (13:05 ET early close) against real Yahoo Finance daily OHLC
bars, and computes 1-sigma / 1.5-sigma calibration metrics.
==============================================================================
"""

from __future__ import annotations

import logging
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlmodel import Session, select

from backend.core.resilience import BROWSER_USER_AGENT, fetch_json_resilient
from backend.engines.pre_market_engine import is_us_market_holiday
from backend.engines.too_busy_engine import TooBusyEngine
from backend.models.db_models import PreMarketSnapshotDB, get_utc_now

logger = logging.getLogger(__name__)


def _get_ny_tz() -> ZoneInfo | timezone:
    try:
        return ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=-5))


def _coerce_ny_datetime(now_et: Optional[datetime], generated_at_et: Optional[str] = None) -> datetime:
    ny_tz = _get_ny_tz()
    if now_et is not None:
        if now_et.tzinfo is None:
            return now_et.replace(tzinfo=ny_tz)
        return now_et.astimezone(ny_tz)
    if generated_at_et:
        cleaned = generated_at_et.replace(" ET", "").strip()
        try:
            parsed = datetime.strptime(cleaned, "%Y-%m-%d %H:%M:%S")
            return parsed.replace(tzinfo=ny_tz)
        except ValueError:
            pass
    return datetime.now(ny_tz)


def _is_row_settle_eligible(snapshot_date_str: str, ref_et: datetime) -> bool:
    """Returns True if snapshot_date is strictly past OR today after settle close + 5m."""
    try:
        snap_date = date.fromisoformat(snapshot_date_str)
    except ValueError:
        return False

    today_date = ref_et.date()
    if snap_date < today_date:
        return True
    if snap_date > today_date:
        return False

    if ref_et.weekday() >= 5 or is_us_market_holiday(today_date):
        return False
    settle_hhmm = 1305 if TooBusyEngine._is_us_early_close_day(ref_et) else 1605
    now_hhmm = ref_et.hour * 100 + ref_et.minute
    return now_hhmm >= settle_hhmm


def _fetch_realized_daily_ohlc_for_symbol(symbol: str) -> Dict[str, Dict[str, float]]:
    """Fetches last 1mo of realized daily OHLC bars keyed by NY trading date YYYY-MM-DD."""
    sym = symbol.upper().strip()
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=1mo&interval=1d"
    data = fetch_json_resilient(
        url,
        host_key="yahoo_chart",
        timeout=5.0,
        retries=1,
        extra_headers={"User-Agent": BROWSER_USER_AGENT},
    )
    if not isinstance(data, dict):
        return {}
    results = data.get("chart", {}).get("result", [])
    if not results:
        return {}

    chart = results[0]
    ts_list = chart.get("timestamp") or []
    quote = (chart.get("indicators", {}).get("quote") or [{}])[0]
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    ny_tz = _get_ny_tz()

    bars: Dict[str, Dict[str, float]] = {}
    for idx, ts in enumerate(ts_list):
        c = closes[idx] if idx < len(closes) else None
        h = highs[idx] if idx < len(highs) else None
        l = lows[idx] if idx < len(lows) else None
        o = opens[idx] if idx < len(opens) else None
        if c is None or h is None or l is None or float(c) <= 0:
            continue
        d_str = datetime.fromtimestamp(int(ts), timezone.utc).astimezone(ny_tz).strftime("%Y-%m-%d")
        bars[d_str] = {
            "open": round(float(o if o is not None else c), 2),
            "high": round(float(h), 2),
            "low": round(float(l), 2),
            "close": round(float(c), 2),
        }
    return bars


def capture_premarket_snapshots(
    session: Session,
    briefing: Dict[str, Any],
    capture_source: str = "SCHEDULED_0920",
    now_et: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Idempotently persists TQQQ/TQQQ.TO + HOLDING pre-market range predictions for snapshot_date.
    Upgrades an unscored ON_DEMAND_PREMARKET row when official SCHEDULED_0920 arrives, and NEVER
    mutates an already-scored row.
    """
    ref_et = _coerce_ny_datetime(now_et, generated_at_et=briefing.get("generated_at_et"))
    snapshot_date = ref_et.strftime("%Y-%m-%d")
    captured_at_et = ref_et.strftime("%Y-%m-%d %H:%M:%S ET")
    mkt = "CA" if str(briefing.get("market") or "US").strip().upper() == "CA" else "US"
    src = (capture_source or "SCHEDULED_0920").upper().strip()

    if src != "MANUAL" and (ref_et.weekday() >= 5 or is_us_market_holiday(ref_et.date())):
        return {
            "snapshot_date": snapshot_date,
            "market": mkt,
            "capture_source": src,
            "captured": 0,
            "updated": 0,
            "skipped": 0,
            "reason": "non_trading_day",
        }

    temp = briefing.get("temperature") or {}
    sd = briefing.get("stand_down") or {}
    temp_score = round(float(temp.get("score") if temp.get("score") is not None else 50.0), 1)
    temp_state = str(temp.get("state") or "NEUTRAL")
    sd_level = str(sd.get("level") or "NORMAL")

    captured = 0
    updated = 0
    skipped = 0
    seen_syms = set()

    for asset in briefing.get("asset_ranges") or []:
        sym = str(asset.get("symbol") or "").upper().strip()
        ref_price = float(asset.get("ref_price") or 0.0)
        if not sym or sym in seen_syms or ref_price <= 0:
            continue
        seen_syms.add(sym)

        existing = session.exec(
            select(PreMarketSnapshotDB)
            .where(PreMarketSnapshotDB.snapshot_date == snapshot_date)
            .where(PreMarketSnapshotDB.market == mkt)
            .where(PreMarketSnapshotDB.symbol == sym)
        ).first()

        fields = {
            "is_leveraged_index": bool(asset.get("is_leveraged_index", False)),
            "captured_at_et": captured_at_et,
            "capture_source": src,
            "temperature_score": temp_score,
            "temperature_state": temp_state,
            "stand_down_level": sd_level,
            "ref_price": round(ref_price, 2),
            "expected_low": round(float(asset.get("expected_low") or ref_price), 2),
            "expected_high": round(float(asset.get("expected_high") or ref_price), 2),
            "stress_low": round(float(asset.get("stress_low") or ref_price), 2),
            "stretch_high": round(float(asset.get("stretch_high") or ref_price), 2),
            "em_1sigma_pct": round(float(asset.get("em_1sigma_pct") or 1.5), 2),
            "gap_sigma": round(float(asset.get("gap_sigma") or 0.0), 2),
            "status_flag": str(asset.get("status_flag") or "NORMAL_RANGE"),
        }

        if existing is not None:
            if existing.scored_at is not None:
                skipped += 1
                continue
            should_upgrade = (
                src == "SCHEDULED_0920" and existing.capture_source != "SCHEDULED_0920"
            )
            if should_upgrade:
                for k, v in fields.items():
                    setattr(existing, k, v)
                session.add(existing)
                updated += 1
            else:
                skipped += 1
        else:
            session.add(
                PreMarketSnapshotDB(
                    snapshot_date=snapshot_date,
                    market=mkt,
                    symbol=sym,
                    **fields,
                )
            )
            captured += 1

    if captured > 0 or updated > 0:
        session.commit()

    return {
        "snapshot_date": snapshot_date,
        "market": mkt,
        "capture_source": src,
        "captured": captured,
        "updated": updated,
        "skipped": skipped,
    }


def score_pending_snapshots(
    session: Session,
    use_live: bool = True,
    now_et: Optional[datetime] = None,
    realized_ohlc_override: Optional[Dict[Tuple[str, str], Dict[str, float]]] = None,
) -> Dict[str, Any]:
    """
    Scores eligible unscored PreMarketSnapshotDB rows against settled daily OHLC bars.
    Never modifies rows where scored_at is already populated.
    """
    ref_et = _coerce_ny_datetime(now_et)
    unscored_rows = session.exec(
        select(PreMarketSnapshotDB).where(PreMarketSnapshotDB.scored_at == None)  # noqa: E711
    ).all()

    eligible_rows = [
        r for r in unscored_rows if _is_row_settle_eligible(r.snapshot_date, ref_et)
    ]
    if not eligible_rows:
        return {
            "scored": 0,
            "eligible": 0,
            "pending_future": len(unscored_rows),
            "missing_bars": 0,
        }

    ohlc_map: Dict[Tuple[str, str], Dict[str, float]] = {}
    if realized_ohlc_override:
        for (sym_k, date_k), bar_v in realized_ohlc_override.items():
            ohlc_map[(str(sym_k).upper().strip(), str(date_k).strip())] = bar_v

    missing_syms = sorted({
        r.symbol.upper().strip()
        for r in eligible_rows
        if (r.symbol.upper().strip(), r.snapshot_date) not in ohlc_map
    })

    if use_live and missing_syms:
        workers = min(8, len(missing_syms))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {sym: pool.submit(_fetch_realized_daily_ohlc_for_symbol, sym) for sym in missing_syms}
            for sym, fut in futs.items():
                try:
                    sym_bars = fut.result()
                    for d_str, bar_v in sym_bars.items():
                        ohlc_map.setdefault((sym, d_str), bar_v)
                except Exception as exc:
                    logger.warning(f"Scorecard OHLC fetch failed for {sym}: {exc}")

    scored = 0
    missing_bars = 0
    now_utc = get_utc_now()

    for row in eligible_rows:
        if row.scored_at is not None:
            continue
        bar = ohlc_map.get((row.symbol.upper().strip(), row.snapshot_date))
        if not bar or float(bar.get("close") or 0.0) <= 0:
            missing_bars += 1
            continue

        r_close = round(float(bar["close"]), 2)
        r_high = round(float(bar.get("high") or r_close), 2)
        r_low = round(float(bar.get("low") or r_close), 2)
        r_open = round(float(bar.get("open") or r_close), 2)

        in_exp = bool(row.expected_low <= r_close <= row.expected_high)
        in_stress = bool(row.stress_low <= r_close <= row.stretch_high)
        contained = bool(r_low >= row.expected_low and r_high <= row.expected_high)

        if in_exp:
            range_err = 0.0
        elif r_close < row.expected_low and row.expected_low > 0:
            range_err = round(((row.expected_low - r_close) / row.expected_low) * 100.0, 2)
        elif row.expected_high > 0:
            range_err = round(((r_close - row.expected_high) / row.expected_high) * 100.0, 2)
        else:
            range_err = 0.0

        move_pct = round(((r_close - row.ref_price) / row.ref_price) * 100.0, 2) if row.ref_price > 0 else 0.0

        row.realized_open = r_open
        row.realized_high = r_high
        row.realized_low = r_low
        row.realized_close = r_close
        row.close_in_expected_range = in_exp
        row.close_in_stress_range = in_stress
        row.intraday_contained_1sigma = contained
        row.range_error_pct = range_err
        row.realized_move_pct = move_pct
        row.scored_at = now_utc
        session.add(row)
        scored += 1

    if scored > 0:
        session.commit()

    return {
        "scored": scored,
        "eligible": len(eligible_rows),
        "pending_future": len(unscored_rows) - len(eligible_rows),
        "missing_bars": missing_bars,
    }


def _classify_calibration_verdict(
    scored_count: int,
    hit_1s: Optional[float],
) -> Tuple[str, str, str, str, str]:
    """Returns (code, label_en, label_zh, note_en, note_zh)."""
    if scored_count < 3 or hit_1s is None:
        return (
            "INSUFFICIENT_DATA",
            "Collecting Sample (<3 Days)",
            "样本累积中 (不足3天)",
            f"Only {scored_count} settled forecast(s) so far. Calibration verdict activates cleanly at 3+ settled snapshots.",
            f"当前仅结算 {scored_count} 条预测记录，累计满 3 条结算样本后自动评估 1σ 区间校准度。",
        )
    if 60.0 <= hit_1s <= 78.0:
        return (
            "WELL_CALIBRATED",
            "Well Calibrated (Target ~68.3%)",
            "区间校准精准 (理论目标 ~68.3%)",
            f"1-sigma close hit rate ({hit_1s:.1f}%) tracks cleanly inside the theoretical 60%–78% normal calibration band.",
            f"1σ 收盘命中率 ({hit_1s:.1f}%) 稳定落在 60%–78% 理论校准区间内，波动率预测宽度合理。",
        )
    if hit_1s < 60.0:
        return (
            "TOO_NARROW",
            "Ranges Too Narrow (<60%)",
            "预测区间偏窄 (<60% 命中)",
            f"1-sigma hit rate ({hit_1s:.1f}%) is below 60%, indicating realized tail expansion exceeded implied bounds.",
            f"1σ 收盘命中率 ({hit_1s:.1f}%) 低于 60%，显示盘中实际振幅经常突破模型 1σ 预估区间。",
        )
    return (
        "TOO_WIDE",
        "Ranges Too Wide (>78%)",
        "预测区间偏宽 (>78% 命中)",
        f"1-sigma hit rate ({hit_1s:.1f}%) is above 78%, indicating implied volatility buffers are overly conservative.",
        f"1σ 收盘命中率 ({hit_1s:.1f}%) 高于 78%，说明预估 1σ 安全带偏保守、隐含波动率缓冲较厚。",
    )


def get_scorecard_summary(
    session: Session,
    market: str = "US",
    days: int = 30,
    symbol: Optional[str] = None,
) -> Dict[str, Any]:
    """Returns aggregate hit-rate KPIs, calibration verdict, and chronological ledger rows."""
    mkt = "CA" if (market or "US").strip().upper() == "CA" else "US"
    lookback = max(1, min(365, int(days)))
    sym_filter = symbol.upper().strip() if symbol and symbol.strip() else None
    cutoff_date = (datetime.now(_get_ny_tz()).date() - timedelta(days=lookback)).strftime("%Y-%m-%d")

    stmt = (
        select(PreMarketSnapshotDB)
        .where(PreMarketSnapshotDB.market == mkt)
        .where(PreMarketSnapshotDB.snapshot_date >= cutoff_date)
    )
    if sym_filter:
        stmt = stmt.where(PreMarketSnapshotDB.symbol == sym_filter)
    stmt = stmt.order_by(
        PreMarketSnapshotDB.snapshot_date.desc(),
        PreMarketSnapshotDB.is_leveraged_index.desc(),
        PreMarketSnapshotDB.symbol.asc(),
    )
    rows = list(session.exec(stmt).all())
    scored_rows = [r for r in rows if r.scored_at is not None]
    total_snapshots = len(rows)
    scored_count = len(scored_rows)
    pending_count = total_snapshots - scored_count

    if scored_count > 0:
        hit_half = round(
            sum(
                1
                for r in scored_rows
                if r.realized_close is not None
                and r.ref_price > 0
                and abs(((float(r.realized_close) / float(r.ref_price)) - 1.0) * 100.0) <= (0.5 * max(0.3, float(r.em_1sigma_pct or 1.5)))
            ) / scored_count * 100.0,
            1,
        )
        hit_1s = round(sum(1 for r in scored_rows if r.close_in_expected_range) / scored_count * 100.0, 1)
        hit_stress = round(sum(1 for r in scored_rows if r.close_in_stress_range) / scored_count * 100.0, 1)
        contained_pct = round(sum(1 for r in scored_rows if r.intraday_contained_1sigma) / scored_count * 100.0, 1)
        miss_errs = [float(r.range_error_pct or 0.0) for r in scored_rows if not r.close_in_expected_range]
        avg_err = round(sum(miss_errs) / len(miss_errs), 2) if miss_errs else 0.0
    else:
        hit_half = None
        hit_1s = None
        hit_stress = None
        contained_pct = None
        avg_err = None

    tqqq_scored = [r for r in scored_rows if r.is_leveraged_index]
    hold_scored = [r for r in scored_rows if not r.is_leveraged_index]
    tqqq_hit_1s = (
        round(sum(1 for r in tqqq_scored if r.close_in_expected_range) / len(tqqq_scored) * 100.0, 1)
        if tqqq_scored
        else None
    )
    hold_hit_1s = (
        round(sum(1 for r in hold_scored if r.close_in_expected_range) / len(hold_scored) * 100.0, 1)
        if hold_scored
        else None
    )

    cal_code, cal_en, cal_zh, note_en, note_zh = _classify_calibration_verdict(scored_count, hit_1s)

    insights: List[Dict[str, str]] = []
    if scored_count > 0:
        moves = [float(r.realized_move_pct) for r in scored_rows if r.realized_move_pct is not None]
        avg_move = round(sum(moves) / len(moves), 2) if moves else 0.0
        upside_misses = sum(1 for r in scored_rows if (not r.close_in_expected_range) and float(r.realized_close or 0) > float(r.expected_high or 0))
        downside_misses = sum(1 for r in scored_rows if (not r.close_in_expected_range) and float(r.realized_close or 0) < float(r.expected_low or 0))
        if hit_half is not None:
            insights.append({
                "code": "HALF_SIGMA_CALIBRATION",
                "tone": "positive" if 32.0 <= hit_half <= 48.0 else "warning",
                "title_en": f"Narrow ±0.5σ Tactical Hit Rate: {hit_half:.1f}% (Normal Target ~38.3%)",
                "title_zh": f"精细 ±0.5σ 窄带命中率: {hit_half:.1f}%（理论均值目标 ~38.3%）",
                "detail_en": (
                    "While ±1.0σ acts as an institutional risk envelope (~68%–80% containment), ±0.5σ sets a tighter intraday limit-order baseline (~38.3% under normality)."
                    + (" Currently clustering tighter than random walk — limit entries near ±0.5σ offer strong mean-reversion edge." if hit_half > 48.0 else "")
                ),
                "detail_zh": (
                    "±1.0σ 属于风控宽包络（理论约68%），±0.5σ 才是更贴近盘中限价高抛低吸的精细基准（正态理论 ~38.3%）。"
                    + (" 当前窄带命中率高于随机基准，围绕 ±0.5σ 布网具备较强日内均值回归优势。" if hit_half > 48.0 else "")
                ),
            })
        insights.append({
            "code": "DIRECTIONAL_DRIFT_SKEW",
            "tone": "neutral",
            "title_en": f"Realized Session Drift: {avg_move:+.2f}% avg move ({upside_misses} upside / {downside_misses} downside tail breaks)",
            "title_zh": f"盘中均值偏移审计: 平均日内波动 {avg_move:+.2f}%（上破 {upside_misses} 次 / 下破 {downside_misses} 次）",
            "detail_en": (
                "Persistent upside tail breaks signal trend squeezes (avoid shorting strength); downside breaks indicate macro/liquidity shock regimes requiring Vol Throttle."
                if (upside_misses + downside_misses) > 0
                else "Symmetric containment across settled closes — zero systematic tail skew detected."
            ),
            "detail_zh": (
                "若上破次数显著偏多，多为多头趋势逼空（切忌逆势做空）；若下破集中，需收紧 Vol18 与高波限仓。"
                if (upside_misses + downside_misses) > 0
                else "已结算样本区间分布均衡，暂未发现单边系统性肥尾偏倚。"
            ),
        })

    serialized_rows: List[Dict[str, Any]] = []
    for r in rows:
        if r.scored_at is None:
            outcome = "PENDING"
        elif r.close_in_expected_range:
            outcome = "IN_1SIGMA"
        elif r.close_in_stress_range:
            outcome = "IN_STRESS"
        else:
            outcome = "MISS"
        serialized_rows.append({
            "id": r.id,
            "snapshot_date": r.snapshot_date,
            "market": r.market,
            "symbol": r.symbol,
            "is_leveraged_index": r.is_leveraged_index,
            "captured_at_et": r.captured_at_et,
            "capture_source": r.capture_source,
            "temperature_score": r.temperature_score,
            "temperature_state": r.temperature_state,
            "stand_down_level": r.stand_down_level,
            "ref_price": r.ref_price,
            "expected_low": r.expected_low,
            "expected_high": r.expected_high,
            "stress_low": r.stress_low,
            "stretch_high": r.stretch_high,
            "em_1sigma_pct": r.em_1sigma_pct,
            "gap_sigma": r.gap_sigma,
            "status_flag": r.status_flag,
            "realized_open": r.realized_open,
            "realized_high": r.realized_high,
            "realized_low": r.realized_low,
            "realized_close": r.realized_close,
            "close_in_expected_range": r.close_in_expected_range,
            "close_in_stress_range": r.close_in_stress_range,
            "intraday_contained_1sigma": r.intraday_contained_1sigma,
            "range_error_pct": r.range_error_pct,
            "realized_move_pct": r.realized_move_pct,
            "half_sigma_low": round(r.ref_price * (1.0 - (0.5 * float(r.em_1sigma_pct or 1.5)) / 100.0), 2),
            "half_sigma_high": round(r.ref_price * (1.0 + (0.5 * float(r.em_1sigma_pct or 1.5)) / 100.0), 2),
            "close_in_half_sigma": bool(
                r.scored_at is not None
                and r.realized_close is not None
                and r.ref_price > 0
                and abs(((float(r.realized_close) / float(r.ref_price)) - 1.0) * 100.0) <= (0.5 * max(0.3, float(r.em_1sigma_pct or 1.5)))
            ) if r.scored_at is not None else None,
            "scored_at": r.scored_at.isoformat() if r.scored_at else None,
            "outcome": outcome,
        })

    return {
        "market": mkt,
        "days": lookback,
        "symbol_filter": sym_filter,
        "summary": {
            "total_snapshots": total_snapshots,
            "scored_count": scored_count,
            "pending_count": pending_count,
            "close_hit_rate_half_sigma_pct": hit_half,
            "target_half_sigma_pct": 38.3,
            "close_hit_rate_1sigma_pct": hit_1s,
            "close_hit_rate_stress_pct": hit_stress,
            "intraday_containment_pct": contained_pct,
            "avg_outside_error_pct": avg_err,
            "tqqq_hit_rate_1sigma_pct": tqqq_hit_1s,
            "holdings_hit_rate_1sigma_pct": hold_hit_1s,
            "target_1sigma_pct": 68.3,
            "target_stress_pct": 86.6,
            "calibration_verdict": cal_code,
            "calibration_label_en": cal_en,
            "calibration_label_zh": cal_zh,
            "calibration_note_en": note_en,
            "calibration_note_zh": note_zh,
            "insights": insights,
        },
        "snapshots": serialized_rows,
    }
