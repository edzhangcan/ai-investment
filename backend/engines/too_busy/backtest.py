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


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_ppf(p: float) -> float:
    """Acklam inverse standard normal CDF (accurate to ~1e-9, zero external deps)."""
    if p <= 0.0:
        return -8.0
    if p >= 1.0:
        return 8.0
    a = (-3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02,
         1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00)
    b = (-5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02,
         6.680131188771972e01, -1.328068155288572e01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
         -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00, 3.754408661907416e00)
    p_low = 0.02425
    if p < p_low:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)
    if p <= 1.0 - p_low:
        q = p - 0.5
        r = q * q
        return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)
    q = math.sqrt(-2.0 * math.log(1.0 - p))
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)


def _compute_sharpe_and_dsr(
    port_rets: List[float],
    excess_rets: List[float],
    m_trials: int = 24,
) -> Tuple[float, float]:
    """Computes daily-return annualized Sharpe and genuine Bailey-Lopez de Prado Deflated Sharpe Ratio probability."""
    n_obs = len(port_rets)
    if n_obs < 10:
        return 0.0, 0.0
    mu_r = sum(port_rets) / n_obs
    mu_ex = sum(excess_rets) / n_obs
    var_r = sum((r - mu_r) ** 2 for r in port_rets) / max(1, n_obs - 1)
    std_d = math.sqrt(var_r)
    if std_d <= 1e-9:
        return 0.0, 0.0
    sr_daily = mu_ex / std_d
    sharpe_ann = round(sr_daily * math.sqrt(252.0), 2)

    m3 = sum(((r - mu_r) / std_d) ** 3 for r in port_rets) / n_obs
    m4 = sum(((r - mu_r) / std_d) ** 4 for r in port_rets) / n_obs
    gamma_em = 0.5772156649
    sigma_sr_d = 0.02
    z1 = _norm_ppf(1.0 - (1.0 / max(2, m_trials)))
    z2 = _norm_ppf(1.0 - (1.0 / (max(2, m_trials) * math.e)))
    sr0_d = sigma_sr_d * ((1.0 - gamma_em) * z1 + gamma_em * z2)
    denom = math.sqrt(max(1e-9, 1.0 - m3 * sr_daily + ((m4 - 1.0) / 4.0) * (sr_daily ** 2)))
    z_dsr = ((sr_daily - sr0_d) * math.sqrt(max(1, n_obs - 1))) / denom
    dsr_prob = round(_norm_cdf(z_dsr), 2)
    return sharpe_ann, dsr_prob


def _build_aligned_series(
    dates: List[str],
    live_map: Dict[str, float],
    default_base: float,
    drift_ann: float,
    amp: float,
    freq: float,
    max_step_ret: float = 0.35,
    min_floor: float = 1.0,
) -> List[float]:
    """
    Aligns a historical ticker map to `dates` with zero splice jumps:
    - Backward-ratio-anchors pre-IPO dates seamlessly into the first live bar.
    - Forward-fills market holidays and clamps corrupt >`max_step_ret` daily outlier ticks.
    """
    n_dates = len(dates)
    if n_dates == 0:
        return []
    first_i = next(
        (k for k, d in enumerate(dates) if d in live_map and live_map[d] is not None and float(live_map[d]) > 0.0),
        None,
    )
    if first_i is None:
        out = []
        px = float(default_base)
        for k in range(n_dates):
            px = max(min_floor, px * math.exp((drift_ann / 252.0) + amp * math.sin(k * freq)))
            out.append(px)
        return out

    out = [0.0] * n_dates
    out[first_i] = float(live_map[dates[first_i]])
    for k in range(first_i + 1, n_dates):
        raw_v = live_map.get(dates[k])
        prev_v = out[k - 1]
        if raw_v is not None and float(raw_v) > 0.0 and prev_v > 0.0:
            cand = float(raw_v)
            if abs((cand / prev_v) - 1.0) < max_step_ret:
                out[k] = cand
            else:
                out[k] = prev_v
        else:
            out[k] = prev_v

    for k in range(first_i - 1, -1, -1):
        step = math.exp((drift_ann / 252.0) + amp * math.sin(k * freq))
        out[k] = max(min_floor, out[k + 1] / step)
    return out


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
    block_s3_breakdown: bool = False,
    s4_panic_cap_pct: Optional[float] = None,
    defensive_exit_step: float = 0.20,
    gold_monthly_only: bool = False,
) -> Dict[str, Any]:
    """Simulates one strategy mode or profile over precomputed daily ^NDX feature snapshots."""
    vol_mode = cls._normalize_vol_throttle_mode(vol_throttle_mode)
    pl_mode = cls._normalize_profit_lock_mode(profit_lock_mode)
    lev = float(leverage_override) if leverage_override is not None else (1.0 if mode == "CORE_1X" else 3.0)
    pl_params = cls._get_profit_lock_params(pl_mode, lev)
    gold_cap = max(0.0, min(1.0, float(gold_idle_cap_pct) / 100.0))
    eff_min_hold = max(0, int(min_hold_days or 0))
    def_step = max(0.05, float(defensive_exit_step or 0.20))

    eq_real = eq_naive = eq_qqq = eq_tqqq_bh = float(initial_capital)
    peak_real = peak_qqq = peak_tqqq = float(initial_capital)
    max_dd_real = max_dd_qqq = max_dd_tqqq = 0.0
    prev_w_l = prev_w_s = prev_w_g = 0.0
    days_since_entry = 999
    trades = 0
    throttled_days = 0
    sum_w_l = sum_w_g = sum_w_cash = 0.0

    yearly_stats: Dict[int, Dict[str, float]] = {}
    monthly_stats: Dict[str, Dict[str, float]] = {}
    veh_px = 100.0
    in_swing = False
    swing_entry_px = 100.0
    swing_peak_gain = 0.0
    swing_t1 = swing_t2 = False
    swing_cum_ret = 1.0
    swing_pnls: List[float] = []
    t2_cooldown_rem = 0
    roll5_buf: List[float] = []
    worst_5d_ret = 0.0
    port_rets: List[float] = []
    excess_rets: List[float] = []
    daily_dir_hits = 0
    monthly_hits: Dict[str, List[int]] = {}
    prev_ym: Optional[str] = None
    monthly_gold_on = False

    for idx_rec, (yr, r_ndx, rf_ann, rf_daily, day_features) in enumerate(day_records):
        r_gold_d, gold_on, r_fx_d = aux_records[idx_rec] if aux_records is not None else (0.0, False, 0.0)
        d_str = str(day_features.get("date_str") or f"{yr:04d}-01")
        ym_key = d_str[:7]
        is_month_edge = (prev_ym is None or ym_key != prev_ym)
        prev_ym = ym_key
        if not gold_monthly_only or is_month_edge:
            monthly_gold_on = bool(gold_on)
        eff_gold_on = monthly_gold_on if gold_monthly_only else bool(gold_on)

        scores = cls._score_sub_strategies(
            day_features,
            mode,
            vol_throttle_mode=vol_mode,
            vol_scale_target=vol_scale_target,
            block_s3_breakdown=block_s3_breakdown,
            s4_panic_cap_pct=s4_panic_cap_pct,
        )
        if scores.get("vol_throttle_triggered") or scores.get("vol_scale_triggered"):
            throttled_days += 1
        w_l_pct = float(scores["target_long_pct"])
        w_s = scores["target_short_pct"] / 100.0

        if t2_cooldown_rem > 0:
            w_l_pct = 0.0
            t2_cooldown_rem -= 1
        elif pl_params is not None and in_swing:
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
                t2_cooldown_rem = 5
            elif swing_t1 and cur_g_pct < 0.0:
                w_l_pct = 0.0
            elif swing_t2:
                w_l_pct = min(w_l_pct, pl_params["cap2"])
            elif swing_t1:
                w_l_pct = min(w_l_pct, pl_params["cap1"])

        w_l = w_l_pct / 100.0
        is_safety_zero = (w_l == 0.0 and prev_w_l > 0.0)
        is_defensive_cut = ((prev_w_l - w_l) >= def_step - 1e-9) and (prev_w_l > 0.0)
        is_defensive_exit = bool(is_safety_zero or is_defensive_cut)

        if not is_defensive_exit:
            if pl_mode == "OFF":
                if abs(w_l - prev_w_l) < hyst and abs(w_s - prev_w_s) < hyst:
                    w_l, w_s = prev_w_l, prev_w_s
            else:
                if w_l > 0.0 and prev_w_l > 0.0 and abs(w_l - prev_w_l) < hyst:
                    w_l = prev_w_l
                if abs(w_s - prev_w_s) < hyst:
                    w_s = prev_w_s

        # Add-only hold throttle: entries/adds on existing holdings pause inside window;
        # never lock out fresh 0% -> long entries after a stop-out, and defensive exits execute immediately
        if eff_min_hold > 0 and prev_w_l > 0.0 and days_since_entry < eff_min_hold and not is_defensive_exit:
            w_l = prev_w_l

        idle_w = max(0.0, 1.0 - w_l - w_s)
        eq_shifted_material = abs(w_l - prev_w_l) >= 0.15 - 1e-9
        if gold_monthly_only and not is_month_edge and eq_shifted_material:
            eff_gold_on = bool(gold_on)
            monthly_gold_on = eff_gold_on
        w_gold = min(idle_w, gold_cap) if (gold_cap > 0.0 and eff_gold_on) else 0.0
        if gold_monthly_only:
            if not is_defensive_exit and not eq_shifted_material:
                if not is_month_edge or (abs(w_gold - prev_w_g) < 0.20 and w_gold > 0.0 and prev_w_g > 0.0):
                    w_gold = min(idle_w, prev_w_g)
        elif not is_defensive_exit and abs(w_gold - prev_w_g) < min(0.15, hyst) and w_l == prev_w_l and w_gold > 0.0 and prev_w_g > 0.0:
            w_gold = min(idle_w, prev_w_g)

        turnover = abs(w_l - prev_w_l) + abs(w_s - prev_w_s) + abs(w_gold - prev_w_g)
        if turnover >= 0.05:
            trades += 1
        if w_l > prev_w_l + 1e-6:
            days_since_entry = 0
        else:
            days_since_entry += 1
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
        if cad_unhedged:
            r_long_cad = (1.0 + r_long_real) * (1.0 + r_fx_d) - 1.0
            r_short_cad = (1.0 + r_short_real) * (1.0 + r_fx_d) - 1.0
            r_port_real = w_l * r_long_cad + w_s * r_short_cad + w_gold * r_gold_real + w_cash * rf_daily - slippage
        else:
            r_port_real = w_l * r_long_real + w_s * r_short_real + w_gold * r_gold_real + w_cash * rf_daily - slippage
        r_port_naive = w_l * max(-0.99, lev * r_ndx) + w_s * max(-0.99, -3.0 * r_ndx) + w_gold * r_gold_d + w_cash * rf_daily
        r_tqqq_day = max(-0.99, 3.0 * r_ndx - ((2.0 * (rf_ann + 0.0050) + 0.0095) / 252.0))

        port_rets.append(r_port_real)
        excess_rets.append(r_port_real - rf_daily)
        is_dir_hit = int((w_l > 0.0 and r_ndx > 0.0) or (w_l == 0.0 and w_s == 0.0 and r_ndx <= 0.0) or (w_s > 0.0 and r_ndx < 0.0))
        daily_dir_hits += is_dir_hit
        mh = monthly_hits.setdefault(ym_key, [0, 0])
        mh[0] += is_dir_hit
        mh[1] += 1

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

        mst = monthly_stats.setdefault(ym_key, {
            "real": 1.0, "qqq": 1.0, "tqqq": 1.0,
            "eq_real": eq_real, "eq_qqq": eq_qqq, "eq_tqqq": eq_tqqq_bh, "dd_real": 0.0,
        })
        mst["real"] *= 1.0 + r_port_real
        mst["qqq"] *= 1.0 + r_ndx
        mst["tqqq"] *= 1.0 + r_tqqq_day
        mst["eq_real"], mst["eq_qqq"], mst["eq_tqqq"] = round(eq_real, 2), round(eq_qqq, 2), round(eq_tqqq_bh, 2)
        mst["dd_real"] = round(-((peak_real - eq_real) / peak_real) * 100.0, 2)

    if in_swing:
        swing_pnls.append(swing_cum_ret - 1.0)

    yrs = max(0.5, len(day_records) / 252.0)
    cagr_real = ((eq_real / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0
    cagr_naive = ((eq_naive / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0
    cagr_qqq = ((eq_qqq / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0
    cagr_tqqq = ((eq_tqqq_bh / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0

    sharpe_raw, dsr_prob = _compute_sharpe_and_dsr(port_rets, excess_rets, m_trials=24)

    wins = [x for x in swing_pnls if x > 0.0]
    losses = [x for x in swing_pnls if x <= 0.0]
    win_rate = round((len(wins) / len(swing_pnls)) * 100.0, 1) if swing_pnls else 0.0
    avg_win = round((sum(wins) / len(wins)) * 100.0, 2) if wins else 0.0
    avg_loss = round((sum(losses) / len(losses)) * 100.0, 2) if losses else 0.0
    payoff = round(avg_win / abs(avg_loss), 2) if avg_loss < 0.0 else 0.0
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = round(gross_win / gross_loss, 2) if gross_loss > 0.0 else 0.0
    daily_hit_rate_pct = round((daily_dir_hits / max(1, len(day_records))) * 100.0, 1)
    qualifying_months = [v for v in monthly_hits.values() if v[1] >= 10]
    sub_50_months = sum(1 for h_cnt, tot_cnt in qualifying_months if (h_cnt / float(tot_cnt)) < 0.5)
    sub_50_month_pct = round((sub_50_months / max(1, len(qualifying_months))) * 100.0, 1)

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
        "deflated_sharpe_ratio": dsr_prob,
        "trades_per_year": round(trades / yrs, 1),
        "days_throttled_pct": round((throttled_days / max(1, len(day_records))) * 100.0, 2),
        "avg_equity_pct": round((sum_w_l / max(1, len(day_records))) * 100.0, 1),
        "avg_gold_pct": round((sum_w_g / max(1, len(day_records))) * 100.0, 1),
        "avg_bond_pct": 0.0,
        "avg_cash_pct": round((sum_w_cash / max(1, len(day_records))) * 100.0, 1),
        "swing_count": len(swing_pnls),
        "win_rate_pct": win_rate,
        "avg_win_pct": avg_win,
        "avg_loss_pct": avg_loss,
        "payoff_ratio": payoff,
        "profit_factor": profit_factor,
        "daily_hit_rate_pct": daily_hit_rate_pct,
        "sub_50_month_pct": sub_50_month_pct,
        "worst_5d_return_pct": round(worst_5d_ret, 2),
    }
    if include_curve:
        out["equity_curve"] = [
            {
                "year": ym,
                "strategy_value": monthly_stats[ym]["eq_real"],
                "qqq_value": monthly_stats[ym]["eq_qqq"],
                "tqqq_bh_value": monthly_stats[ym]["eq_tqqq"],
                "strategy_return_pct": round((monthly_stats[ym]["real"] - 1.0) * 100.0, 2),
                "qqq_return_pct": round((monthly_stats[ym]["qqq"] - 1.0) * 100.0, 2),
                "tqqq_return_pct": round((monthly_stats[ym]["tqqq"] - 1.0) * 100.0, 2),
                "drawdown_pct": monthly_stats[ym]["dd_real"],
            }
            for ym in sorted(monthly_stats)
        ]
    return out


def _simulate_multi_asset_backtest_series(
    cls,
    dates: List[str],
    closes_ndx: List[float],
    spy_closes: List[float],
    gold_closes: List[float],
    tlt_closes: List[float],
    cad_closes: List[float],
    vix_series: List[float],
    vix3m_series: List[float],
    start_year: int,
    initial_capital: float,
    hyst: float = 0.12,
    min_hold_days: int = 5,
    cad_unhedged: bool = False,
    target_vol_pct: float = 16.0,
    include_curve: bool = False,
    rf_ann_series: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """
    Simulates MULTI_ASSET_1X_CONSERVATIVE (Cross-Asset Dual Momentum + Vol16)
    over QQQ (~^NDX proxy), SPY, GLD, TLT, and SGOV with zero look-ahead bias.
    """
    eq_real = eq_naive = eq_qqq = eq_tqqq_bh = float(initial_capital)
    peak_real = peak_qqq = peak_tqqq = float(initial_capital)
    max_dd_real = max_dd_qqq = max_dd_tqqq = 0.0

    w_prev = {"QQQ": 0.0, "SPY": 0.0, "GLD": 0.0, "TLT": 0.0}
    days_since_trade = 999
    trades = 0
    sum_w_eq = sum_w_g = sum_w_b = sum_w_cash = 0.0
    yearly_stats: Dict[int, Dict[str, float]] = {}
    monthly_stats: Dict[str, Dict[str, float]] = {}
    roll5_buf: List[float] = []
    worst_5d_ret = 0.0
    port_rets: List[float] = []
    excess_rets: List[float] = []
    daily_dir_hits = 0
    monthly_hits: Dict[str, List[int]] = {}
    period_pnls: List[float] = []
    month_ret_accum = 1.0
    prev_ym: Optional[str] = None
    day_count = 0

    asset_cfg = (
        ("QQQ", closes_ndx, 200, 0.75, 0.0020 / 252.0),
        ("SPY", spy_closes, 200, 0.75, 0.0009 / 252.0),
        ("GLD", gold_closes, 100, 0.45, 0.0040 / 252.0),
        ("TLT", tlt_closes, 100, 0.40, 0.0015 / 252.0),
    )

    n = len(dates)
    for i in range(251, n):
        yr = int(dates[i][:4])
        if yr < start_year:
            continue
        day_count += 1
        idx = i - 1
        rf_ann = float(rf_ann_series[idx]) if (rf_ann_series is not None and 0 <= idx < len(rf_ann_series)) else cls.get_historical_rf_rate(yr)
        rf_daily = rf_ann / 252.0
        ym_key = dates[i][:7]
        if prev_ym is not None and ym_key != prev_ym:
            period_pnls.append(month_ret_accum - 1.0)
            month_ret_accum = 1.0
        prev_ym = ym_key

        # VIX/VIX3M backwardation brake
        vr = (vix_series[idx] / vix3m_series[idx]) if vix3m_series[idx] > 0 else 0.92
        eq_brake = bool(vr >= 1.02)

        eligible: List[Tuple[str, float, float, float]] = []
        for sym, arr, tw, max_c, _ in asset_cfg:
            curr = arr[idx]
            if arr[idx - 126] <= 0 or arr[idx - tw] <= 0:
                continue
            r21 = (curr / arr[idx - 21]) - 1.0
            r63 = (curr / arr[idx - 63]) - 1.0
            r126 = (curr / arr[idx - 126]) - 1.0
            sc = 0.25 * (r21 - rf_ann * (21.0 / 252.0)) + 0.40 * (r63 - rf_ann * (63.0 / 252.0)) + 0.35 * (r126 - rf_ann * (126.0 / 252.0))
            rets20 = [(arr[k] / arr[k - 1]) - 1.0 for k in range(idx - 19, idx + 1) if arr[k - 1] > 0]
            if len(rets20) < 20:
                continue
            mu20 = sum(rets20) / 20.0
            rv20 = max(8.0, math.sqrt(sum((x - mu20) ** 2 for x in rets20) / 20.0) * math.sqrt(252.0) * 100.0)
            sma_tw = sum(arr[idx - tw + 1 : idx + 1]) / float(tw)
            trend_ok = bool(curr > sma_tw)
            if sym in ("QQQ", "SPY") and eq_brake:
                trend_ok = False
            if sc > 0.0 and trend_ok:
                eligible.append((sym, sc, rv20, max_c))

        eligible.sort(key=lambda x: x[1], reverse=True)
        top = eligible[:2]
        w_tgt = {"QQQ": 0.0, "SPY": 0.0, "GLD": 0.0, "TLT": 0.0}
        if top:
            invs = [1.0 / r[2] for r in top]
            sum_inv = max(1e-9, sum(invs))
            base_weights = [iv / sum_inv for iv in invs]
            port_vol = sum(bw * r[2] for bw, r in zip(base_weights, top))
            port_scale = min(1.0, float(target_vol_pct) / max(8.0, port_vol))
            tot_w = 0.0
            for (sym, _, _rv20, max_c), bw in zip(top, base_weights):
                w_val = min(max_c, round((bw * port_scale) / 0.05) * 0.05)
                w_tgt[sym] = w_val
                tot_w += w_val
            if tot_w > 1.0:
                scale = 1.0 / tot_w
                for s in w_tgt:
                    w_tgt[s] = round((w_tgt[s] * scale) / 0.05) * 0.05

        import datetime as _dt
        is_friday = _dt.date.fromisoformat(dates[idx]).weekday() == 4
        sma200_qqq = sum(closes_ndx[idx - 199 : idx + 1]) / 200.0
        sma200_spy = sum(spy_closes[idx - 199 : idx + 1]) / 200.0
        below_200_override = bool((w_prev["QQQ"] > 0.0 and closes_ndx[idx] <= sma200_qqq) or (w_prev["SPY"] > 0.0 and spy_closes[idx] <= sma200_spy))
        crash_override = bool(eq_brake or below_200_override)
        eq_prev = w_prev["QQQ"] + w_prev["SPY"]
        eq_now = w_tgt["QQQ"] + w_tgt["SPY"]
        is_defensive_cut = ((eq_prev - eq_now) >= 0.15 - 1e-9) and eq_prev > 0.0
        max_diff = max(abs(w_tgt[s] - w_prev[s]) for s in w_tgt)
        if day_count > 1 and not is_friday and not crash_override:
            w_tgt = dict(w_prev)
        elif not is_defensive_cut and not crash_override:
            if max_diff < hyst:
                w_tgt = dict(w_prev)
            elif min_hold_days > 0 and eq_prev > 0.0 and days_since_trade < min_hold_days:
                w_tgt = dict(w_prev)

        turnover = sum(abs(w_tgt[s] - w_prev[s]) for s in w_tgt)
        if turnover >= 0.05:
            trades += 1
        if not crash_override and turnover >= 0.05 and eq_now > eq_prev + 1e-6:
            days_since_trade = 0
        else:
            days_since_trade += 1
        slippage = turnover * 0.0005
        w_prev = dict(w_tgt)

        r_qqq_d = (closes_ndx[i] / closes_ndx[i - 1]) - 1.0
        r_spy_d = (spy_closes[i] / spy_closes[i - 1]) - 1.0 if spy_closes[i - 1] > 0 else 0.0
        r_gld_d = (gold_closes[i] / gold_closes[i - 1]) - 1.0 if gold_closes[i - 1] > 0 else 0.0
        r_tlt_d = (tlt_closes[i] / tlt_closes[i - 1]) - 1.0 if tlt_closes[i - 1] > 0 else 0.0
        r_fx_d = ((cad_closes[i] / cad_closes[i - 1]) - 1.0) if (cad_unhedged and cad_closes[i - 1] > 0) else 0.0
        r_tqqq_day = max(-0.99, 3.0 * r_qqq_d - ((2.0 * (rf_ann + 0.0050) + 0.0095) / 252.0))

        w_eq = w_tgt["QQQ"] + w_tgt["SPY"]
        w_cash = max(0.0, 1.0 - sum(w_tgt.values()))
        sum_w_eq += w_eq
        sum_w_g += w_tgt["GLD"]
        sum_w_b += w_tgt["TLT"]
        sum_w_cash += w_cash

        er_map = {"QQQ": 0.0020 / 252.0, "SPY": 0.0009 / 252.0, "GLD": 0.0040 / 252.0, "TLT": 0.0015 / 252.0}
        ret_map = {"QQQ": r_qqq_d, "SPY": r_spy_d, "GLD": r_gld_d, "TLT": r_tlt_d}
        if cad_unhedged:
            usd_sleeves = ("QQQ", "SPY", "TLT")
            r_port_real = (
                sum(w_tgt[s] * ((1.0 + ret_map[s] - er_map[s]) * (1.0 + r_fx_d) - 1.0) for s in usd_sleeves)
                + w_tgt["GLD"] * (ret_map["GLD"] - er_map["GLD"])
                + w_cash * rf_daily
                - slippage
            )
        else:
            r_port_real = sum(w_tgt[s] * (ret_map[s] - er_map[s]) for s in w_tgt) + w_cash * rf_daily - slippage
        r_port_naive = sum(w_tgt[s] * ret_map[s] for s in w_tgt) + w_cash * rf_daily

        port_rets.append(r_port_real)
        excess_rets.append(r_port_real - rf_daily)
        is_dir_hit = int((w_eq > 0.0 and r_qqq_d > 0.0) or (w_eq == 0.0 and r_qqq_d <= 0.0))
        daily_dir_hits += is_dir_hit
        mh = monthly_hits.setdefault(ym_key, [0, 0])
        mh[0] += is_dir_hit
        mh[1] += 1
        month_ret_accum *= 1.0 + r_port_real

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
        eq_qqq *= 1.0 + r_qqq_d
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
        st["qqq"] *= 1.0 + r_qqq_d
        st["tqqq"] *= 1.0 + r_tqqq_day
        st["eq_real"], st["eq_qqq"], st["eq_tqqq"] = round(eq_real, 2), round(eq_qqq, 2), round(eq_tqqq_bh, 2)
        st["dd_real"] = round(-((peak_real - eq_real) / peak_real) * 100.0, 2)

        mst = monthly_stats.setdefault(ym_key, {
            "real": 1.0, "qqq": 1.0, "tqqq": 1.0,
            "eq_real": eq_real, "eq_qqq": eq_qqq, "eq_tqqq": eq_tqqq_bh, "dd_real": 0.0,
        })
        mst["real"] *= 1.0 + r_port_real
        mst["qqq"] *= 1.0 + r_qqq_d
        mst["tqqq"] *= 1.0 + r_tqqq_day
        mst["eq_real"], mst["eq_qqq"], mst["eq_tqqq"] = round(eq_real, 2), round(eq_qqq, 2), round(eq_tqqq_bh, 2)
        mst["dd_real"] = round(-((peak_real - eq_real) / peak_real) * 100.0, 2)

    if prev_ym is not None:
        period_pnls.append(month_ret_accum - 1.0)

    yrs = max(0.5, day_count / 252.0)
    cagr_real = ((eq_real / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0
    cagr_naive = ((eq_naive / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0
    cagr_qqq = ((eq_qqq / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0
    cagr_tqqq = ((eq_tqqq_bh / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0
    sharpe_raw, dsr_prob = _compute_sharpe_and_dsr(port_rets, excess_rets, m_trials=24)

    wins = [x for x in period_pnls if x > 0.0]
    losses = [x for x in period_pnls if x <= 0.0]
    win_rate = round((len(wins) / len(period_pnls)) * 100.0, 1) if period_pnls else 0.0
    avg_win = round((sum(wins) / len(wins)) * 100.0, 2) if wins else 0.0
    avg_loss = round((sum(losses) / len(losses)) * 100.0, 2) if losses else 0.0
    payoff = round(avg_win / abs(avg_loss), 2) if avg_loss < 0.0 else 0.0
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = round(gross_win / gross_loss, 2) if gross_loss > 0.0 else 0.0
    daily_hit_rate_pct = round((daily_dir_hits / max(1, day_count)) * 100.0, 1)
    qualifying_months = [v for v in monthly_hits.values() if v[1] >= 10]
    sub_50_months = sum(1 for h_cnt, tot_cnt in qualifying_months if (h_cnt / float(tot_cnt)) < 0.5)
    sub_50_month_pct = round((sub_50_months / max(1, len(qualifying_months))) * 100.0, 1)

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
        "deflated_sharpe_ratio": dsr_prob,
        "trades_per_year": round(trades / yrs, 1),
        "days_throttled_pct": 0.0,
        "avg_equity_pct": round((sum_w_eq / max(1, day_count)) * 100.0, 1),
        "avg_gold_pct": round((sum_w_g / max(1, day_count)) * 100.0, 1),
        "avg_bond_pct": round((sum_w_b / max(1, day_count)) * 100.0, 1),
        "avg_cash_pct": round((sum_w_cash / max(1, day_count)) * 100.0, 1),
        "swing_count": len(period_pnls),
        "win_rate_pct": win_rate,
        "avg_win_pct": avg_win,
        "avg_loss_pct": avg_loss,
        "payoff_ratio": payoff,
        "profit_factor": profit_factor,
        "daily_hit_rate_pct": daily_hit_rate_pct,
        "sub_50_month_pct": sub_50_month_pct,
        "worst_5d_return_pct": round(worst_5d_ret, 2),
    }
    if include_curve:
        out["equity_curve"] = [
            {
                "year": ym,
                "strategy_value": monthly_stats[ym]["eq_real"],
                "qqq_value": monthly_stats[ym]["eq_qqq"],
                "tqqq_bh_value": monthly_stats[ym]["eq_tqqq"],
                "strategy_return_pct": round((monthly_stats[ym]["real"] - 1.0) * 100.0, 2),
                "qqq_return_pct": round((monthly_stats[ym]["qqq"] - 1.0) * 100.0, 2),
                "tqqq_return_pct": round((monthly_stats[ym]["tqqq"] - 1.0) * 100.0, 2),
                "drawdown_pct": monthly_stats[ym]["dd_real"],
            }
            for ym in sorted(monthly_stats)
        ]
    return out


def run_backtest(
    cls,
    horizon: str = "16Y_POST_2010",
    strategy_mode: str = "TOO_BUSY_LONG_ONLY",
    hysteresis_pct: Optional[float] = None,
    initial_capital: float = 10000.0,
    lang: str = "en",
    use_live: bool = True,
    force_refresh: bool = False,
    vol_throttle_mode: str = "OFF",
    profit_lock_mode: Optional[str] = None,
    strategy_profile: Optional[str] = None,
    cad_unhedged: bool = False,
    min_hold_days: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Runs a realistic multi-decade leveraged ETF backtest on ^NDX using the exact same _score_sub_strategies
    rules as live trading (S1-S7), deducting 2x Fed Funds swap borrowing drag + 0.95% ER + 5 bps slippage,
    and compares PRISM Shield 2x, 3x Growth, 1x Core, and 1x Multi-Asset Dual Momentum side by side.
    """
    horizon_map = {"40Y_FULL_1986": 1986, "5Y_RECENT": 2021, "16Y_POST_2010": 2010}
    h_code = (horizon or "16Y_POST_2010").upper().strip()
    if h_code not in horizon_map:
        h_code = "16Y_POST_2010"
    start_year = horizon_map[h_code]

    bars = cls.get_ndx_daily_bars(use_live=use_live, force_refresh=force_refresh)
    dates = [b[0] for b in bars]
    closes = [b[1] for b in bars]

    selected_profile_cfg = cls.resolve_strategy_profile(strategy_profile)
    selected_profile_id = selected_profile_cfg["id"] if selected_profile_cfg is not None else None

    mode = cls._normalize_mode(strategy_mode)
    vol_mode = cls._normalize_vol_throttle_mode(vol_throttle_mode)
    explicit_pl = profit_lock_mode is not None
    raw_pl = (
        profit_lock_mode
        if explicit_pl
        else (selected_profile_cfg.get("default_profit_lock_mode", "OFF") if selected_profile_cfg else "OFF")
    )
    pl_mode = cls._normalize_profit_lock_mode(raw_pl)
    explicit_hyst = hysteresis_pct is not None
    hyst_pct_val = (
        float(hysteresis_pct)
        if explicit_hyst
        else (float(selected_profile_cfg.get("default_hysteresis_pct", 10.0)) if selected_profile_cfg else 10.0)
    )
    hyst = max(0.0, hyst_pct_val) / 100.0

    # Precompute exact Wilder RSI, 10D EMA, and 10D/20D RVol series in O(N)
    rsi5_series = cls._compute_wilder_rsi_series(closes, 5)
    rsi10_series = cls._compute_wilder_rsi_series(closes, 10)
    ema10_series = cls._compute_ema_series(closes, 10)
    rvol10_series = cls._compute_rvol_series(closes, 10)
    rvol20_series = cls._compute_rvol_series(closes, 20)

    def _fetch_vol_map(sym: str, use_adj: bool = False) -> Dict[str, float]:
        if use_adj:
            try:
                return cls.get_vol_daily_map(sym, use_live, force_refresh, use_adjclose=True)
            except TypeError:
                return cls.get_vol_daily_map(sym, use_live, force_refresh)
        return cls.get_vol_daily_map(sym, use_live, force_refresh)

    if use_live:
        with ThreadPoolExecutor(max_workers=8) as pool:
            fut_vxn = pool.submit(_fetch_vol_map, "^VXN", False)
            fut_vix = pool.submit(_fetch_vol_map, "^VIX", False)
            fut_vix3m = pool.submit(_fetch_vol_map, "^VIX3M", False)
            fut_gld = pool.submit(_fetch_vol_map, "GLD", False)
            fut_spy = pool.submit(_fetch_vol_map, "SPY", True)
            fut_tlt = pool.submit(_fetch_vol_map, "TLT", True)
            fut_irx = pool.submit(_fetch_vol_map, "^IRX", False)
            fut_cad = pool.submit(_fetch_vol_map, "CAD=X", False) if cad_unhedged else None
            vxn_map = fut_vxn.result()
            vix_map = fut_vix.result()
            vix3m_map = fut_vix3m.result()
            gld_map = fut_gld.result()
            spy_map = fut_spy.result()
            tlt_map = fut_tlt.result()
            irx_map = fut_irx.result()
            cad_map = fut_cad.result() if fut_cad is not None else {}
    else:
        vxn_map, vix_map, vix3m_map, gld_map, spy_map, tlt_map, irx_map, cad_map = {}, {}, {}, {}, {}, {}, {}, {}

    # Backward-ratio-anchored cross-asset & FX series eliminate IPO / missing-bar splice cliffs
    gold_closes = _build_aligned_series(dates, gld_map, default_base=110.0, drift_ann=0.085, amp=0.003, freq=0.09, max_step_ret=0.35, min_floor=20.0)
    spy_closes = _build_aligned_series(dates, spy_map, default_base=240.0, drift_ann=0.095, amp=0.0025, freq=0.07, max_step_ret=0.35, min_floor=20.0)
    tlt_closes = _build_aligned_series(dates, tlt_map, default_base=95.0, drift_ann=0.030, amp=0.002, freq=0.11, max_step_ret=0.35, min_floor=20.0)
    cad_closes = (
        _build_aligned_series(dates, cad_map, default_base=1.35, drift_ann=0.0, amp=0.0015, freq=0.05, max_step_ret=0.15, min_floor=0.80)
        if cad_unhedged
        else [1.35] * len(dates)
    )

    vix_series: List[float] = []
    vix3m_series: List[float] = []
    rf_ann_series: List[float] = []
    for idx_all, d_str in enumerate(dates):
        v_day = vix_map.get(d_str)
        v_eff = float(v_day) if (v_day is not None and float(v_day) > 0.0) else (rvol20_series[idx_all] / 1.18)
        v3_day = vix3m_map.get(d_str)
        v3_eff = float(v3_day) if (v3_day is not None and float(v3_day) > 0.0) else max(12.0, v_eff * 1.08)
        vix_series.append(v_eff)
        vix3m_series.append(v3_eff)
        irx_raw = irx_map.get(d_str)
        rf_eff = max(0.0, min(0.20, float(irx_raw) / 100.0)) if (irx_raw is not None and float(irx_raw) >= 0.0) else cls.get_historical_rf_rate(int(d_str[:4]))
        rf_ann_series.append(rf_eff)

    day_records: List[Tuple[int, float, float, float, Dict[str, Any]]] = []
    aux_records: List[Tuple[float, bool, float]] = []
    for i in range(251, len(closes)):
        yr = int(dates[i][:4])
        if yr < start_year:
            continue
        r_ndx = (closes[i] / closes[i - 1]) - 1.0
        # Decision uses day (i-1) 15:50 EST snapshot -> captures day (i) return (zero look-ahead bias)
        idx = i - 1
        rf_ann = rf_ann_series[idx]
        rf_daily = rf_ann / 252.0
        c = closes[idx]
        w20 = closes[idx - 19 : idx + 1]
        sma_20 = sum(w20) / 20.0
        sma_50 = sum(closes[idx - 49 : idx + 1]) / 50.0
        sma_50_prev5 = sum(closes[idx - 54 : idx - 4]) / 50.0
        sma_50_slope_5d = ((sma_50 / sma_50_prev5) - 1.0) * 100.0 if sma_50_prev5 > 0 else 0.0
        sma_250 = sum(closes[idx - 249 : idx + 1]) / 250.0
        std_20 = math.sqrt(max(1e-9, sum((x - sma_20) ** 2 for x in w20) / 20.0))

        roc_5 = ((c / closes[idx - 5]) - 1.0) * 100.0
        roc_5_prev = ((closes[idx - 5] / closes[idx - 10]) - 1.0) * 100.0
        prev_sma_250 = sum(closes[idx - 250 : idx]) / 250.0
        prev_sma_50 = sum(closes[idx - 50 : idx]) / 50.0
        d_prev = dates[idx]
        vix_v = vix_map.get(d_prev)
        vxn_v = vxn_map.get(d_prev)
        if vxn_v is None:
            vxn_v = (vix_v * 1.18) if vix_v is not None else rvol20_series[idx]
        if vix_v is None:
            vix_v = rvol20_series[idx] / 1.18

        day_features = {
            "date_str": dates[i],
            "current_close": c,
            "prev_above_250": bool(closes[idx - 1] > prev_sma_250),
            "prev_above_50": bool(closes[idx - 1] > prev_sma_50),
            "ema_10": ema10_series[idx],
            "sma_20": sma_20,
            "sma_50": sma_50,
            "sma_50_slope_5d_pct": round(sma_50_slope_5d, 3),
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
            day_records, m_code, hyst, initial_capital, include_curve=(m_code == mode and selected_profile_id is None),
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
    active_hold = int(min_hold_days) if min_hold_days is not None else (int(selected_profile_cfg.get("min_hold_days") or 0) if selected_profile_cfg is not None else 0)
    active_blk_s3 = bool(selected_profile_cfg.get("block_s3_breakdown", False)) if selected_profile_cfg is not None else False
    active_s4_cap = selected_profile_cfg.get("s4_panic_cap_pct") if selected_profile_cfg is not None else None
    active_def_step = float(selected_profile_cfg.get("defensive_exit_step_pct") or 20.0) / 100.0 if selected_profile_cfg is not None else 0.20
    active_gold_m = bool(selected_profile_cfg.get("gold_monthly_only", False)) if selected_profile_cfg is not None else False

    strategy_profile_comparison: List[Dict[str, Any]] = []
    primary_profile_sim: Optional[Dict[str, Any]] = None
    profile_order = ("PRISM_SHIELD_2X", "TOO_BUSY_3X_GROWTH", "CORE_1X_DEFENSIVE", "MULTI_ASSET_1X_CONSERVATIVE")
    for prof_id in profile_order:
        pcfg = cls.STRATEGY_PROFILES[prof_id]
        p_hyst = hyst if (selected_profile_id == prof_id and explicit_hyst) else (float(pcfg["default_hysteresis_pct"]) / 100.0)
        p_pl = pl_mode if (selected_profile_id == prof_id and explicit_pl) else str(pcfg.get("default_profit_lock_mode") or "OFF")
        p_hold = int(min_hold_days) if (selected_profile_id == prof_id and min_hold_days is not None) else int(pcfg.get("min_hold_days") or 0)
        if pcfg.get("is_multi_asset"):
            psim = _simulate_multi_asset_backtest_series(
                cls,
                dates=dates,
                closes_ndx=closes,
                spy_closes=spy_closes,
                gold_closes=gold_closes,
                tlt_closes=tlt_closes,
                cad_closes=cad_closes,
                vix_series=vix_series,
                vix3m_series=vix3m_series,
                start_year=start_year,
                initial_capital=initial_capital,
                hyst=p_hyst,
                min_hold_days=p_hold,
                cad_unhedged=cad_unhedged,
                target_vol_pct=float(pcfg.get("vol_scale_target") or 16.0),
                include_curve=(selected_profile_id == prof_id),
                rf_ann_series=rf_ann_series,
            )
            rule_en = "Cross-Asset Dual Momentum + Vol16: top 2 of QQQ/SPY/GLD/TLT, remainder in SGOV/CBIL.TO"
            rule_zh = "跨资产双动量 + Vol16：QQQ/SPY/GLD/TLT 择优配置，余下资金自动泊入 SGOV/CBIL.TO"
        else:
            p_mode = mode if (pcfg.get("allow_dual_override") and mode == "TOO_BUSY_DUAL") else pcfg["default_strategy_mode"]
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
                block_s3_breakdown=bool(pcfg.get("block_s3_breakdown", False)),
                s4_panic_cap_pct=pcfg.get("s4_panic_cap_pct"),
                defensive_exit_step=float(pcfg.get("defensive_exit_step_pct") or 20.0) / 100.0,
                gold_monthly_only=bool(pcfg.get("gold_monthly_only", False)),
            )
            rule_en = f"Residual 100% − Equity − {int(pcfg['gold_idle_cap_pct'])}% Gold auto-parks in SGOV/CBIL.TO (~4.5% T-Bill)"
            rule_zh = f"剩余资金 (100% − 股指 − 最高{int(pcfg['gold_idle_cap_pct'])}%黄金) 自动泊入 SGOV/CBIL.TO (~4.5% 短债)"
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
            "avg_bond_pct": psim.get("avg_bond_pct", 0.0),
            "avg_cash_pct": psim["avg_cash_pct"],
            "cash_reserve_rule_en": rule_en,
            "cash_reserve_rule_zh": rule_zh,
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

    active_sim_mode = (
        (mode if (selected_profile_cfg.get("allow_dual_override") and mode == "TOO_BUSY_DUAL") else selected_profile_cfg["default_strategy_mode"])
        if selected_profile_cfg is not None
        else mode
    )
    is_multi_asset_selected = bool(selected_profile_cfg and selected_profile_cfg.get("is_multi_asset"))

    vol_meta = (
        ("OFF", "No Vol Throttle (Baseline)", "关闭波动率限仓 (基准)"),
        ("CAP_60", "Cap <= 60% (VXN >= 28 | VIX >= 23)", "高波限仓 <= 60% (VXN>=28 或 VIX>=23)"),
        ("CAP_50", "Cap <= 50% (VXN >= 28 | VIX >= 23)", "高波限仓 <= 50% (VXN>=28 或 VIX>=23)"),
    )
    vol_throttle_comparison: List[Dict[str, Any]] = []
    for vm_code, vm_en, vm_zh in vol_meta:
        if is_multi_asset_selected and primary_profile_sim is not None:
            v_sim = dict(primary_profile_sim)
            v_sim["days_throttled_pct"] = 0.0
        elif vm_code == vol_mode and primary_profile_sim is not None:
            v_sim = primary_profile_sim
        elif vm_code == vol_mode and selected_profile_cfg is None:
            v_sim = mode_results[mode]
        else:
            v_sim = cls._simulate_backtest_series(
                day_records,
                active_sim_mode,
                hyst,
                initial_capital,
                include_curve=False,
                vol_throttle_mode=vm_code,
                profit_lock_mode=pl_mode,
                leverage_override=active_lev,
                vol_scale_target=active_vol_scale,
                gold_idle_cap_pct=active_gold_cap,
                min_hold_days=active_hold,
                cad_unhedged=cad_unhedged,
                aux_records=aux_records,
                block_s3_breakdown=active_blk_s3,
                s4_panic_cap_pct=active_s4_cap,
                defensive_exit_step=active_def_step,
                gold_monthly_only=active_gold_m,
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

    profit_lock_comparison: List[Dict[str, Any]] = []
    for pm_code, pm_en, pm_zh in pl_meta:
        if is_multi_asset_selected and primary_profile_sim is not None:
            p_sim = primary_profile_sim
        elif pm_code == pl_mode and primary_profile_sim is not None:
            p_sim = primary_profile_sim
        elif pm_code == pl_mode and selected_profile_cfg is None:
            p_sim = mode_results[mode]
        else:
            p_sim = cls._simulate_backtest_series(
                day_records, active_sim_mode, hyst, initial_capital, include_curve=False,
                vol_throttle_mode=vol_mode, profit_lock_mode=pm_code,
                leverage_override=active_lev,
                vol_scale_target=active_vol_scale,
                gold_idle_cap_pct=active_gold_cap,
                min_hold_days=active_hold,
                cad_unhedged=cad_unhedged,
                aux_records=aux_records,
                block_s3_breakdown=active_blk_s3,
                s4_panic_cap_pct=active_s4_cap,
                defensive_exit_step=active_def_step,
                gold_monthly_only=active_gold_m,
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

    primary = primary_profile_sim if primary_profile_sim is not None else mode_results[mode]
    yearly_stats = primary["yearly_stats"]
    drag_diff = primary["annual_financing_drag_pct"]

    if selected_profile_cfg is not None and selected_profile_cfg.get("is_multi_asset"):
        disc_en = (
            f"Cross-Asset 1x Strategy Audit: Simulates Weekly (W-FRI) + Crash-Override Dual Momentum (QQQ/SPY/GLD/TLT + Vol16) "
            f"with 0x swap financing, asset-specific ETF ER (0.09%–0.40%), and 5 bps EOD slippage (-{drag_diff:.2f}%/yr vs naive) "
            f"while crediting ^IRX T-Bill yield when parked in SGOV/CBIL.TO."
        )
        disc_zh = (
            f"跨资产 1x 轮动审计：以周五周期及风险突破即刻日频切换回测双动量 (QQQ/SPY/GLD/TLT + Vol16)，无杠杆融资利息，"
            f"按标的扣除真实 ETF 费率 (0.09%–0.40%) 及 5 bps 滑点（较未扣息净修 -{drag_diff:.2f}%/年），现金位计入 ^IRX 国债利息。"
        )
    else:
        swap_mult = max(0.0, active_lev - 1.0)
        swap_str_en = f"{swap_mult:.0f}x historical ^IRX / Fed Funds swap financing" if swap_mult > 0 else "0x swap financing (unleveraged)"
        swap_str_zh = f"{swap_mult:.0f}倍历史 ^IRX 融资成本" if swap_mult > 0 else "0倍免融资利息（无杠杆）"
        er_str = "0.95%" if active_lev > 1.0 else "0.20%"
        disc_en = (
            f"{int(active_lev)}x Strategy Backtest Audit: Simulates exact S1–S7 rule sequence after deducting "
            f"{swap_str_en}, {er_str} annual ETF expense ratio, and 5 bps EOD slippage "
            f"(-{drag_diff:.2f}%/yr vs naive) while crediting T-Bill yield when parked in SGOV/CBIL.TO."
        )
        disc_zh = (
            f"{int(active_lev)}倍策略真实净值审计：完整回测 S1–S7 规则链路，扣除 {swap_str_zh}、"
            f"{er_str} ETF 年管理费及 5 bps 尾盘滑点（较未扣息回测修正 -{drag_diff:.2f}%/年），空仓期计入短债利息。"
        )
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
        "daily_hit_rate_pct": primary.get("daily_hit_rate_pct"),
        "sub_50_month_pct": primary.get("sub_50_month_pct"),
        "worst_5d_return_pct": primary["worst_5d_return_pct"],
        "strategy_comparison": strategy_comparison,
        "strategy_profile_comparison": strategy_profile_comparison,
        "vol_throttle_comparison": vol_throttle_comparison,
        "profit_lock_comparison": profit_lock_comparison,
        "equity_curve": primary["equity_curve"],
        "audit_disclosure_en": disc_en,
        "audit_disclosure_zh": disc_zh,
    }
