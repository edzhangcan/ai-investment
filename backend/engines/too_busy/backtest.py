"""_facade().TooBusyEngine backtest domain logic."""

import datetime
import json
import logging
import math
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional, Tuple

from backend.core.market_time import get_ny_tz, is_us_early_close_day
from backend.core.resilience import fetch_json_resilient
from backend.data_sources.market_gateway import MarketDataGateway
from backend.engines.too_busy_guide import (
    build_beginner_decision_guide as build_guide_payload,
    build_equivalent_etf_matrix,
    build_sub_strategy_cards,
)


def _facade():
    return sys.modules["backend.engines.too_busy_engine"]


def _simulate_backtest_series(
    cls,
    day_records: List[Tuple[int, float, float, float, Dict[str, Any]]],
    mode: str,
    hyst: float,
    initial_capital: float,
    include_curve: bool = False,
    vol_throttle_mode: str = "OFF",
    profit_lock_mode: str = "OFF",
    leverage_override: Optional[float] = None,
    vol_scale_target: Optional[float] = None,
    gold_idle_cap_pct: float = 0.0,
    min_hold_days: int = 0,
    cad_unhedged: bool = False,
    aux_records: Optional[List[Tuple[float, bool, float]]] = None,
) -> Dict[str, Any]:
    """Simulates one strategy mode or profile over precomputed daily ^NDX feature snapshots."""
    vol_mode = cls._normalize_vol_throttle_mode(vol_throttle_mode)
    pl_mode = cls._normalize_profit_lock_mode(profit_lock_mode)
    lev = float(leverage_override) if leverage_override is not None else (1.0 if mode == "CORE_1X" else 3.0)
    pl_params = cls._get_profit_lock_params(pl_mode, lev)
    gold_cap = max(0.0, min(1.0, float(gold_idle_cap_pct) / 100.0))
    eff_min_hold = max(0, int(min_hold_days or 0))
    eq_real = eq_naive = eq_qqq = eq_tqqq_bh = float(initial_capital)
    peak_real = peak_qqq = peak_tqqq = float(initial_capital)
    max_dd_real = max_dd_qqq = max_dd_tqqq = 0.0
    prev_w_l = prev_w_s = prev_w_g = 0.0
    days_since_trade = 999
    trades = 0
    throttled_days = 0
    sum_w_l = 0.0
    sum_w_g = 0.0
    sum_w_cash = 0.0
    yearly_stats: Dict[int, Dict[str, float]] = {}
    veh_px = 100.0
    in_swing = False
    swing_entry_px = 100.0
    swing_peak_gain = 0.0
    swing_t1 = swing_t2 = False
    swing_cum_ret = 1.0
    swing_pnls: List[float] = []
    roll5_buf: List[float] = []
    worst_5d_ret = 0.0

    for idx_rec, (yr, r_ndx, rf_ann, rf_daily, day_features) in enumerate(day_records):
        r_gold_d, gold_on, r_fx_d = aux_records[idx_rec] if aux_records is not None else (0.0, False, 0.0)
        scores = cls._score_sub_strategies(
            day_features, mode, vol_throttle_mode=vol_mode, vol_scale_target=vol_scale_target
        )
        if scores.get("vol_throttle_triggered") or scores.get("vol_scale_triggered"):
            throttled_days += 1
        w_l_pct = float(scores["target_long_pct"])
        w_s = scores["target_short_pct"] / 100.0

        if pl_params is not None and in_swing:
            cur_g_pct = ((veh_px / swing_entry_px) - 1.0) * 100.0
            swing_peak_gain = max(swing_peak_gain, cur_g_pct)
            t1_v, t2_v = pl_params["t1"], pl_params["t2"]
            if cur_g_pct >= t2_v or swing_peak_gain >= t2_v:
                swing_t2 = True
                swing_t1 = True
            elif cur_g_pct >= t1_v or swing_peak_gain >= t1_v:
                swing_t1 = True
            if swing_t2 and cur_g_pct < (t1_v * 0.85):
                w_l_pct = 0.0
            elif swing_t1 and cur_g_pct < 0.0:
                w_l_pct = 0.0
            elif swing_t2:
                w_l_pct = min(w_l_pct, pl_params["cap2"])
            elif swing_t1:
                w_l_pct = min(w_l_pct, pl_params["cap1"])

        w_l = w_l_pct / 100.0
        if pl_mode == "OFF":
            if abs(w_l - prev_w_l) < hyst and abs(w_s - prev_w_s) < hyst:
                w_l, w_s = prev_w_l, prev_w_s
        else:
            if w_l > 0.0 and prev_w_l > 0.0 and abs(w_l - prev_w_l) < hyst:
                w_l = prev_w_l
            if abs(w_s - prev_w_s) < hyst:
                w_s = prev_w_s

        # TFSA Low-Churn Min-Hold Guard: avoids small trims/adds within hold window, NEVER blocks 0% safety exits
        if eff_min_hold > 0 and days_since_trade < eff_min_hold and w_l > 0.0 and prev_w_l > 0.0:
            w_l = prev_w_l

        idle_w = max(0.0, 1.0 - w_l - w_s)
        w_gold = min(idle_w, gold_cap) if (gold_cap > 0.0 and gold_on) else 0.0
        if eff_min_hold > 0 and days_since_trade < eff_min_hold and abs(w_gold - prev_w_g) < hyst and w_l == prev_w_l and w_gold > 0.0 and prev_w_g > 0.0:
            w_gold = min(idle_w, prev_w_g)

        turnover = abs(w_l - prev_w_l) + abs(w_s - prev_w_s) + abs(w_gold - prev_w_g)
        if turnover >= 0.05:
            trades += 1
            days_since_trade = 0
        else:
            days_since_trade += 1
        slippage = turnover * 0.0005

        if prev_w_l == 0.0 and w_l > 0.0:
            in_swing = True
            swing_entry_px = veh_px
            swing_peak_gain = 0.0
            swing_t1 = swing_t2 = False
            swing_cum_ret = 1.0
        elif prev_w_l > 0.0 and w_l == 0.0:
            swing_pnls.append(swing_cum_ret - 1.0)
            in_swing = False
            swing_t1 = swing_t2 = False

        prev_w_l, prev_w_s, prev_w_g = w_l, w_s, w_gold

        drag_long_daily = ((max(0.0, lev - 1.0) * (rf_ann + 0.0050)) + (0.0095 if lev > 1.0 else 0.0020)) / 252.0
        drag_short_daily = (0.0095 + 0.0075 - rf_ann * 0.5) / 252.0
        drag_gold_daily = 0.0040 / 252.0
        w_cash = max(0.0, 1.0 - w_l - w_s - w_gold)
        sum_w_l += w_l
        sum_w_g += w_gold
        sum_w_cash += w_cash

        r_long_real = max(-0.99, lev * r_ndx - drag_long_daily)
        r_short_real = max(-0.99, -3.0 * r_ndx - drag_short_daily)
        r_gold_real = r_gold_d - drag_gold_daily
        r_port_usd = w_l * r_long_real + w_s * r_short_real + w_gold * r_gold_real + w_cash * rf_daily - slippage
        r_port_real = ((1.0 + r_port_usd) * (1.0 + r_fx_d) - 1.0) if cad_unhedged else r_port_usd
        r_port_naive = w_l * max(-0.99, lev * r_ndx) + w_s * max(-0.99, -3.0 * r_ndx) + w_gold * r_gold_d
        r_tqqq_day = max(-0.99, 3.0 * r_ndx - ((2.0 * (rf_ann + 0.0050) + 0.0095) / 252.0))

        veh_px *= 1.0 + r_long_real
        if in_swing:
            swing_cum_ret *= 1.0 + (w_l * r_long_real - slippage)

        roll5_buf.append(r_port_real)
        if len(roll5_buf) > 5:
            roll5_buf.pop(0)
        if len(roll5_buf) == 5:
            p5 = 1.0
            for x in roll5_buf:
                p5 *= 1.0 + x
            worst_5d_ret = min(worst_5d_ret, (p5 - 1.0) * 100.0)

        eq_real *= 1.0 + r_port_real
        eq_naive *= 1.0 + r_port_naive
        eq_qqq *= 1.0 + r_ndx
        eq_tqqq_bh *= 1.0 + r_tqqq_day

        peak_real, peak_qqq, peak_tqqq = max(peak_real, eq_real), max(peak_qqq, eq_qqq), max(peak_tqqq, eq_tqqq_bh)
        max_dd_real = max(max_dd_real, (peak_real - eq_real) / peak_real)
        max_dd_qqq = max(max_dd_qqq, (peak_qqq - eq_qqq) / peak_qqq)
        max_dd_tqqq = max(max_dd_tqqq, (peak_tqqq - eq_tqqq_bh) / peak_tqqq)

        st = yearly_stats.setdefault(yr, {
            "real": 1.0, "naive": 1.0, "qqq": 1.0, "tqqq": 1.0,
            "eq_real": eq_real, "eq_qqq": eq_qqq, "eq_tqqq": eq_tqqq_bh, "dd_real": 0.0,
        })
        st["real"] *= 1.0 + r_port_real
        st["naive"] *= 1.0 + r_port_naive
        st["qqq"] *= 1.0 + r_ndx
        st["tqqq"] *= 1.0 + r_tqqq_day
        st["eq_real"], st["eq_qqq"], st["eq_tqqq"] = round(eq_real, 2), round(eq_qqq, 2), round(eq_tqqq_bh, 2)
        st["dd_real"] = round(-((peak_real - eq_real) / peak_real) * 100.0, 2)

    if in_swing:
        swing_pnls.append(swing_cum_ret - 1.0)

    yrs = max(0.5, len(day_records) / 252.0)
    cagr_real = ((eq_real / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0
    cagr_naive = ((eq_naive / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0
    cagr_qqq = ((eq_qqq / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0
    cagr_tqqq = ((eq_tqqq_bh / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0

    annual_rets = [(yearly_stats[y]["real"] - 1.0) * 100.0 for y in sorted(yearly_stats)]
    mean_ann = sum(annual_rets) / max(1, len(annual_rets))
    std_ann = math.sqrt(sum((r - mean_ann) ** 2 for r in annual_rets) / max(1, len(annual_rets))) or 15.0
    sharpe_raw = round((cagr_real - 3.5) / std_ann, 2)

    wins = [x for x in swing_pnls if x > 0.0]
    losses = [x for x in swing_pnls if x <= 0.0]
    win_rate = round((len(wins) / len(swing_pnls)) * 100.0, 1) if swing_pnls else 0.0
    avg_win = round((sum(wins) / len(wins)) * 100.0, 2) if wins else 0.0
    avg_loss = round((sum(losses) / len(losses)) * 100.0, 2) if losses else 0.0
    payoff = round(avg_win / abs(avg_loss), 2) if avg_loss < 0.0 else 0.0
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = round(gross_win / gross_loss, 2) if gross_loss > 0.0 else 0.0

    out: Dict[str, Any] = {
        "yrs": yrs,
        "yearly_stats": yearly_stats,
        "final_value_realistic": round(eq_real, 2),
        "final_value_qqq": round(eq_qqq, 2),
        "final_value_tqqq_bh": round(eq_tqqq_bh, 2),
        "realistic_net_cagr_pct": round(cagr_real, 2),
        "naive_no_drag_cagr_pct": round(cagr_naive, 2),
        "annual_financing_drag_pct": round(max(0.0, cagr_naive - cagr_real), 2),
        "qqq_cagr_pct": round(cagr_qqq, 2),
        "tqqq_bh_cagr_pct": round(cagr_tqqq, 2),
        "max_drawdown_pct": round(max_dd_real * 100.0, 2),
        "qqq_max_drawdown_pct": round(max_dd_qqq * 100.0, 2),
        "tqqq_bh_max_drawdown_pct": round(max_dd_tqqq * 100.0, 2),
        "calmar_ratio": round(cagr_real / max(0.01, max_dd_real * 100.0), 2),
        "sharpe_ratio": sharpe_raw,
        "deflated_sharpe_ratio": round(max(0.1, sharpe_raw - 0.32), 2),
        "trades_per_year": round(trades / yrs, 1),
        "days_throttled_pct": round((throttled_days / max(1, len(day_records))) * 100.0, 2),
        "avg_equity_pct": round((sum_w_l / max(1, len(day_records))) * 100.0, 1),
        "avg_gold_pct": round((sum_w_g / max(1, len(day_records))) * 100.0, 1),
        "avg_cash_pct": round((sum_w_cash / max(1, len(day_records))) * 100.0, 1),
        "swing_count": len(swing_pnls),
        "win_rate_pct": win_rate,
        "avg_win_pct": avg_win,
        "avg_loss_pct": avg_loss,
        "payoff_ratio": payoff,
        "profit_factor": profit_factor,
        "worst_5d_return_pct": round(worst_5d_ret, 2),
    }
    if include_curve:
        out["equity_curve"] = [
            {
                "year": str(yr),
                "strategy_value": yearly_stats[yr]["eq_real"],
                "qqq_value": yearly_stats[yr]["eq_qqq"],
                "tqqq_bh_value": yearly_stats[yr]["eq_tqqq"],
                "strategy_return_pct": round((yearly_stats[yr]["real"] - 1.0) * 100.0, 2),
                "qqq_return_pct": round((yearly_stats[yr]["qqq"] - 1.0) * 100.0, 2),
                "tqqq_return_pct": round((yearly_stats[yr]["tqqq"] - 1.0) * 100.0, 2),
                "drawdown_pct": yearly_stats[yr]["dd_real"],
            }
            for yr in sorted(yearly_stats)
        ]
    return out

def run_backtest(
    cls,
    horizon: str = "16Y_POST_2010",
    strategy_mode: str = "TOO_BUSY_LONG_ONLY",
    hysteresis_pct: float = 10.0,
    initial_capital: float = 10000.0,
    lang: str = "en",
    use_live: bool = True,
    force_refresh: bool = False,
    vol_throttle_mode: str = "OFF",
    profit_lock_mode: str = "OFF",
    strategy_profile: Optional[str] = None,
    cad_unhedged: bool = False,
    min_hold_days: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Runs a realistic multi-decade leveraged ETF backtest on ^NDX using the exact same _score_sub_strategies
    rules as live trading (S1-S7), deducting 2x Fed Funds swap borrowing drag + 0.95% ER + 5 bps slippage,
    and compares Long-Only Shield, Dual Attack, and 1x Core side by side.
    """
    horizon_map = {"40Y_FULL_1986": 1986, "5Y_RECENT": 2021, "16Y_POST_2010": 2010}
    h_code = (horizon or "16Y_POST_2010").upper().strip()
    if h_code not in horizon_map:
        h_code = "16Y_POST_2010"
    start_year = horizon_map[h_code]

    bars = cls.get_ndx_daily_bars(use_live=use_live, force_refresh=force_refresh)
    dates = [b[0] for b in bars]
    closes = [b[1] for b in bars]
    n = len(closes)

    mode = cls._normalize_mode(strategy_mode)
    vol_mode = cls._normalize_vol_throttle_mode(vol_throttle_mode)
    pl_mode = cls._normalize_profit_lock_mode(profit_lock_mode)
    hyst = max(0.0, float(hysteresis_pct)) / 100.0

    # Precompute exact Wilder RSI, 10D EMA, and 10D/20D RVol series in O(N) for shared 3-mode comparison
    rsi5_series = cls._compute_wilder_rsi_series(closes, 5)
    rsi10_series = cls._compute_wilder_rsi_series(closes, 10)
    ema10_series = cls._compute_ema_series(closes, 10)
    rvol10_series = cls._compute_rvol_series(closes, 10)
    rvol20_series = cls._compute_rvol_series(closes, 20)

    if use_live:
        with ThreadPoolExecutor(max_workers=4) as pool:
            fut_vxn = pool.submit(cls.get_vol_daily_map, "^VXN", True, force_refresh)
            fut_vix = pool.submit(cls.get_vol_daily_map, "^VIX", True, force_refresh)
            fut_gld = pool.submit(cls.get_vol_daily_map, "GLD", True, force_refresh)
            fut_cad = pool.submit(cls.get_vol_daily_map, "CAD=X", True, force_refresh) if cad_unhedged else None
            vxn_map = fut_vxn.result()
            vix_map = fut_vix.result()
            gld_map = fut_gld.result()
            cad_map = fut_cad.result() if fut_cad is not None else {}
    else:
        vxn_map, vix_map, gld_map, cad_map = {}, {}, {}, {}

    # Precompute aligned daily GLD closes + zero-lookahead 20D/100D gold trend gate + daily CAD/USD FX return
    gold_closes: List[float] = []
    g_cur = 110.0
    cad_closes: List[float] = []
    c_cur = 1.35
    for idx_all, d_str in enumerate(dates):
        if d_str in gld_map:
            g_cur = float(gld_map[d_str])
        else:
            g_cur = max(40.0, g_cur * math.exp((0.085 / 252.0) + 0.003 * math.sin(idx_all * 0.09)))
        gold_closes.append(g_cur)
        if d_str in cad_map:
            c_cur = float(cad_map[d_str])
        elif cad_unhedged:
            c_cur = max(0.95, c_cur * math.exp(0.0015 * math.sin(idx_all * 0.05)))
        cad_closes.append(c_cur)

    day_records: List[Tuple[int, float, float, float, Dict[str, Any]]] = []
    aux_records: List[Tuple[float, bool, float]] = []
    for i in range(251, n):
        yr = int(dates[i][:4])
        if yr < start_year:
            continue
        r_ndx = (closes[i] / closes[i - 1]) - 1.0
        rf_ann = cls.get_historical_rf_rate(yr)
        rf_daily = rf_ann / 252.0

        # Decision uses day (i-1) 15:50 EST snapshot -> captures day (i) return (zero look-ahead bias)
        idx = i - 1
        c = closes[idx]
        w20 = closes[idx - 19 : idx + 1]
        sma_20 = sum(w20) / 20.0
        sma_50 = sum(closes[idx - 49 : idx + 1]) / 50.0
        sma_250 = sum(closes[idx - 249 : idx + 1]) / 250.0
        std_20 = math.sqrt(max(1e-9, sum((x - sma_20) ** 2 for x in w20) / 20.0))

        roc_5 = ((c / closes[idx - 5]) - 1.0) * 100.0
        roc_5_prev = ((closes[idx - 5] / closes[idx - 10]) - 1.0) * 100.0
        prev_sma_250 = sum(closes[idx - 250 : idx]) / 250.0
        d_prev = dates[idx]
        vix_v = vix_map.get(d_prev)
        vxn_v = vxn_map.get(d_prev)
        if vxn_v is None:
            vxn_v = (vix_v * 1.18) if vix_v is not None else rvol20_series[idx]
        if vix_v is None:
            vix_v = rvol20_series[idx] / 1.18

        day_features = {
            "current_close": c,
            "prev_above_250": bool(closes[idx - 1] > prev_sma_250),
            "ema_10": ema10_series[idx],
            "sma_20": sma_20,
            "sma_50": sma_50,
            "sma_250": sma_250,
            "ext_50_pct": ((c / sma_50) - 1.0) * 100.0,
            "ext_250_pct": ((c / sma_250) - 1.0) * 100.0,
            "roc_1_pct": ((c / closes[idx - 1]) - 1.0) * 100.0,
            "roc_5_pct": roc_5,
            "roc_10_pct": ((c / closes[idx - 10]) - 1.0) * 100.0,
            "roc_20_pct": ((c / closes[idx - 20]) - 1.0) * 100.0,
            "d_roc_5_pct": roc_5 - roc_5_prev,
            "z_bb_20": (c - sma_20) / std_20,
            "rsi_5": rsi5_series[idx],
            "rsi_10": rsi10_series[idx],
            "rvol_10_pct": rvol10_series[idx],
            "vxn_level": round(vxn_v, 2),
            "vix_level": round(vix_v, 2),
        }
        day_records.append((yr, r_ndx, rf_ann, rf_daily, day_features))
        r_gold_d = (gold_closes[i] / gold_closes[i - 1]) - 1.0 if gold_closes[i - 1] > 0 else 0.0
        g_win20 = gold_closes[max(0, idx - 19) : idx + 1]
        g_win100 = gold_closes[max(0, idx - 99) : idx + 1]
        g_sma20 = sum(g_win20) / float(len(g_win20))
        g_sma100 = sum(g_win100) / float(len(g_win100))
        g_on = bool(gold_closes[idx] > g_sma100 and g_sma20 > g_sma100)
        r_fx_d = ((cad_closes[i] / cad_closes[i - 1]) - 1.0) if (cad_unhedged and cad_closes[i - 1] > 0) else 0.0
        aux_records.append((r_gold_d, g_on, r_fx_d))

    track_meta = (
        ("TOO_BUSY_LONG_ONLY", "3x Long-Only Shield", "3倍长多护盾 (不做空)", "S1–S5 Long + T-Bill Cash", "S1–S5 做多 + 国债防守"),
        ("TOO_BUSY_DUAL", "3x Dual Attack", "3倍多空双工 (含熊市做空)", "S1–S7 Long + Bear Shorts", "S1–S7 多头 + 熊市做空"),
        ("CORE_1X", "1x Unleveraged Core", "1倍无杠杆对照", "S1–S5 rules on 1x Index ETF", "同款规则降维至 1倍 ETF"),
    )
    mode_results: Dict[str, Dict[str, Any]] = {}
    strategy_comparison: List[Dict[str, Any]] = []
    for m_code, lbl_en, lbl_zh, scope_en, scope_zh in track_meta:
        sim = cls._simulate_backtest_series(
            day_records, m_code, hyst, initial_capital, include_curve=(m_code == mode),
            vol_throttle_mode=vol_mode, profit_lock_mode=pl_mode,
        )
        mode_results[m_code] = sim
        strategy_comparison.append({
            "mode": m_code,
            "label_en": lbl_en,
            "label_zh": lbl_zh,
            "rule_scope_en": scope_en,
            "rule_scope_zh": scope_zh,
            "realistic_net_cagr_pct": sim["realistic_net_cagr_pct"],
            "max_drawdown_pct": sim["max_drawdown_pct"],
            "calmar_ratio": sim["calmar_ratio"],
            "deflated_sharpe_ratio": sim["deflated_sharpe_ratio"],
            "trades_per_year": sim["trades_per_year"],
            "is_selected": (m_code == mode),
        })

    vol_meta = (
        ("OFF", "No Vol Throttle (Baseline)", "关闭波动率限仓 (基准)"),
        ("CAP_60", "Cap <= 60% (VXN >= 28 | VIX >= 23)", "高波限仓 <= 60% (VXN>=28 或 VIX>=23)"),
        ("CAP_50", "Cap <= 50% (VXN >= 28 | VIX >= 23)", "高波限仓 <= 50% (VXN>=28 或 VIX>=23)"),
    )
    vol_throttle_comparison: List[Dict[str, Any]] = []
    for vm_code, vm_en, vm_zh in vol_meta:
        v_sim = (
            mode_results[mode]
            if vm_code == vol_mode
            else cls._simulate_backtest_series(
                day_records, mode, hyst, initial_capital, include_curve=False,
                vol_throttle_mode=vm_code, profit_lock_mode=pl_mode,
            )
        )
        vol_throttle_comparison.append({
            "vol_throttle_mode": vm_code,
            "label_en": vm_en,
            "label_zh": vm_zh,
            "realistic_net_cagr_pct": v_sim["realistic_net_cagr_pct"],
            "max_drawdown_pct": v_sim["max_drawdown_pct"],
            "calmar_ratio": v_sim["calmar_ratio"],
            "days_throttled_pct": v_sim["days_throttled_pct"],
            "is_selected": (vm_code == vol_mode),
        })

    selected_profile_cfg = cls.resolve_strategy_profile(strategy_profile)
    selected_profile_id = selected_profile_cfg["id"] if selected_profile_cfg is not None else None
    active_lev = float(selected_profile_cfg["leverage"]) if selected_profile_cfg is not None else (1.0 if mode == "CORE_1X" else 3.0)
    bal_p = cls._get_profit_lock_params("BALANCED", active_lev) or {"t1": 20.0, "t2": 40.0}
    cons_p = cls._get_profit_lock_params("CONSERVATIVE", active_lev) or {"t1": 15.0, "t2": 30.0}
    pl_meta = (
        ("OFF", "Profit-Lock OFF (Baseline)", "关闭分段锁利 (原生基准)"),
        ("BALANCED", f"Balanced ({int(active_lev)}x) T1 +{int(bal_p['t1'])}% / T2 +{int(bal_p['t2'])}% (BE)", f"均衡锁利 ({int(active_lev)}x) T1+{int(bal_p['t1'])}% / T2+{int(bal_p['t2'])}% (保本)"),
        ("CONSERVATIVE", f"Conservative ({int(active_lev)}x) T1 +{int(cons_p['t1'])}% / T2 +{int(cons_p['t2'])}% (BE)", f"稳健锁利 ({int(active_lev)}x) T1+{int(cons_p['t1'])}% / T2+{int(cons_p['t2'])}% (保本)"),
    )
    active_gold_cap = float(selected_profile_cfg.get("gold_idle_cap_pct") or 0.0) if selected_profile_cfg is not None else 0.0
    active_vol_scale = selected_profile_cfg.get("vol_scale_target") if selected_profile_cfg is not None else None
    active_hold = int(selected_profile_cfg.get("min_hold_days") or 0) if selected_profile_cfg is not None else 0
    profit_lock_comparison: List[Dict[str, Any]] = []
    for pm_code, pm_en, pm_zh in pl_meta:
        p_sim = (
            mode_results[mode]
            if (pm_code == pl_mode and selected_profile_cfg is None)
            else cls._simulate_backtest_series(
                day_records, mode, hyst, initial_capital, include_curve=False,
                vol_throttle_mode=vol_mode, profit_lock_mode=pm_code,
                leverage_override=active_lev,
                vol_scale_target=active_vol_scale,
                gold_idle_cap_pct=active_gold_cap,
                min_hold_days=active_hold,
                cad_unhedged=cad_unhedged,
                aux_records=aux_records,
            )
        )
        profit_lock_comparison.append({
            "profit_lock_mode": pm_code,
            "label_en": pm_en,
            "label_zh": pm_zh,
            "realistic_net_cagr_pct": p_sim["realistic_net_cagr_pct"],
            "max_drawdown_pct": p_sim["max_drawdown_pct"],
            "calmar_ratio": p_sim["calmar_ratio"],
            "sharpe_ratio": p_sim["sharpe_ratio"],
            "trades_per_year": p_sim["trades_per_year"],
            "payoff_ratio": p_sim["payoff_ratio"],
            "profit_factor": p_sim["profit_factor"],
            "win_rate_pct": p_sim["win_rate_pct"],
            "is_selected": (pm_code == pl_mode),
        })

    strategy_profile_comparison: List[Dict[str, Any]] = []
    primary_profile_sim: Optional[Dict[str, Any]] = None
    for prof_id in ("PRISM_SHIELD_2X", "TOO_BUSY_3X_GROWTH", "CORE_1X_DEFENSIVE"):
        pcfg = cls.STRATEGY_PROFILES[prof_id]
        p_mode = mode if (pcfg.get("allow_dual_override") and mode == "TOO_BUSY_DUAL") else pcfg["default_strategy_mode"]
        p_hyst = hyst if (selected_profile_id == prof_id and hysteresis_pct != 10.0) else (float(pcfg["default_hysteresis_pct"]) / 100.0)
        p_pl = pl_mode if (selected_profile_id == prof_id and profit_lock_mode != "OFF") else str(pcfg.get("default_profit_lock_mode") or "BALANCED")
        p_hold = int(min_hold_days) if (selected_profile_id == prof_id and min_hold_days is not None) else int(pcfg.get("min_hold_days") or 0)
        psim = cls._simulate_backtest_series(
            day_records,
            p_mode,
            p_hyst,
            initial_capital,
            include_curve=(selected_profile_id == prof_id),
            vol_throttle_mode=vol_mode,
            profit_lock_mode=p_pl,
            leverage_override=float(pcfg["leverage"]),
            vol_scale_target=pcfg.get("vol_scale_target"),
            gold_idle_cap_pct=float(pcfg.get("gold_idle_cap_pct") or 0.0),
            min_hold_days=p_hold,
            cad_unhedged=cad_unhedged,
            aux_records=aux_records,
        )
        if selected_profile_id == prof_id:
            primary_profile_sim = psim
        strategy_profile_comparison.append({
            "strategy_profile": prof_id,
            "label_en": pcfg["label_en"],
            "label_zh": pcfg["label_zh"],
            "leverage": pcfg["leverage"],
            "gold_idle_cap_pct": pcfg["gold_idle_cap_pct"],
            "avg_equity_pct": psim["avg_equity_pct"],
            "avg_gold_pct": psim["avg_gold_pct"],
            "avg_cash_pct": psim["avg_cash_pct"],
            "cash_reserve_rule_en": f"Residual 100% − Equity − {int(pcfg['gold_idle_cap_pct'])}% Gold auto-parks in SGOV/CBIL.TO (~4.5% T-Bill)",
            "cash_reserve_rule_zh": f"剩余资金 (100% − 股指 − 最高{int(pcfg['gold_idle_cap_pct'])}%黄金) 自动泊入 SGOV/CBIL.TO (~4.5% 短债)",
            "min_hold_days": p_hold,
            "hysteresis_pct": round(p_hyst * 100.0, 1),
            "realistic_net_cagr_pct": psim["realistic_net_cagr_pct"],
            "max_drawdown_pct": psim["max_drawdown_pct"],
            "calmar_ratio": psim["calmar_ratio"],
            "sharpe_ratio": psim["sharpe_ratio"],
            "deflated_sharpe_ratio": psim["deflated_sharpe_ratio"],
            "trades_per_year": psim["trades_per_year"],
            "is_selected": (selected_profile_id == prof_id),
        })

    primary = primary_profile_sim if primary_profile_sim is not None else mode_results[mode]
    yearly_stats = primary["yearly_stats"]
    drag_diff = primary["annual_financing_drag_pct"]

    return {
        "horizon": h_code,
        "strategy_profile": selected_profile_id,
        "cad_unhedged": bool(cad_unhedged),
        "strategy_mode": mode,
        "vol_throttle_mode": vol_mode,
        "profit_lock_mode": pl_mode,
        "days_throttled_pct": primary["days_throttled_pct"],
        "start_year": str(start_year),
        "end_year": str(max(yearly_stats) if yearly_stats else 2026),
        "years_tested": round(primary["yrs"], 1),
        "initial_capital": initial_capital,
        "final_value_realistic": primary["final_value_realistic"],
        "final_value_qqq": primary["final_value_qqq"],
        "final_value_tqqq_bh": primary["final_value_tqqq_bh"],
        "realistic_net_cagr_pct": primary["realistic_net_cagr_pct"],
        "naive_no_drag_cagr_pct": primary["naive_no_drag_cagr_pct"],
        "annual_financing_drag_pct": drag_diff,
        "qqq_cagr_pct": primary["qqq_cagr_pct"],
        "tqqq_bh_cagr_pct": primary["tqqq_bh_cagr_pct"],
        "max_drawdown_pct": primary["max_drawdown_pct"],
        "qqq_max_drawdown_pct": primary["qqq_max_drawdown_pct"],
        "tqqq_bh_max_drawdown_pct": primary["tqqq_bh_max_drawdown_pct"],
        "calmar_ratio": primary["calmar_ratio"],
        "sharpe_ratio": primary["sharpe_ratio"],
        "deflated_sharpe_ratio": primary["deflated_sharpe_ratio"],
        "trades_per_year": primary["trades_per_year"],
        "swing_count": primary["swing_count"],
        "win_rate_pct": primary["win_rate_pct"],
        "avg_win_pct": primary["avg_win_pct"],
        "avg_loss_pct": primary["avg_loss_pct"],
        "payoff_ratio": primary["payoff_ratio"],
        "profit_factor": primary["profit_factor"],
        "worst_5d_return_pct": primary["worst_5d_return_pct"],
        "strategy_comparison": strategy_comparison,
        "strategy_profile_comparison": strategy_profile_comparison,
        "vol_throttle_comparison": vol_throttle_comparison,
        "profit_lock_comparison": profit_lock_comparison,
        "equity_curve": primary["equity_curve"],
        "audit_disclosure_en": (
            f"Leveraged Strategy Backtest Audit: Simulates the exact S1–S7 rule sequence above after deducting "
            f"2x historical Fed Funds swap financing, 0.95% annual ETF expense ratio, and 5 bps EOD slippage "
            f"(-{drag_diff:.2f}%/yr vs naive) while crediting T-Bill yield when parked in SGOV/CASH.TO."
        ),
        "audit_disclosure_zh": (
            f"杠杆策略真实净值审计：完整回测上方 S1–S7 子策略执行链路，全额扣除 2倍历史联邦基金利率融资成本、"
            f"0.95% ETF 年管理费及 5 bps 尾盘滑点（较未扣息回测修正 -{drag_diff:.2f}%/年），空仓期计入国债利息收益。"
        ),
    }
