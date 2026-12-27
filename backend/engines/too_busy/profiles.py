"""_facade().TooBusyEngine profiles domain logic."""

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


def get_historical_rf_rate(cls, year: int) -> float:
    """Returns approximate historical annual US 3-Month T-Bill yield for year."""
    for max_yr, rate in cls._HISTORICAL_RF_BRACKETS:
        if year <= max_yr:
            return rate
    return 0.045

def resolve_strategy_profile(cls, strategy_profile: Optional[str]) -> Optional[Dict[str, Any]]:
    """Resolves optional strategy profile key; returns None when omitted for legacy backward compatibility."""
    if strategy_profile is None:
        return None
    key = str(strategy_profile).upper().strip()
    if not key:
        return None
    return dict(cls.STRATEGY_PROFILES.get(key) or cls.STRATEGY_PROFILES["PRISM_SHIELD_2X"])

def get_vehicle_map(
    cls,
    strategy_mode: str = "TOO_BUSY_LONG_ONLY",
    market: str = "US",
    strategy_profile: Optional[str] = None,
) -> Dict[str, Any]:
    """Maps strategy profile/mode + country (US USD vs CA CAD) to native ETF tickers and leverage factor."""
    mode = cls._normalize_mode(strategy_mode)
    mkt = (market or "US").upper().strip()
    profile = cls.resolve_strategy_profile(strategy_profile)
    if profile is not None:
        eff_mode = mode if (profile.get("allow_dual_override") and mode == "TOO_BUSY_DUAL") else profile["default_strategy_mode"]
        suffix = "ca" if mkt == "CA" else "us"
        out_v: Dict[str, Any] = {
            "strategy_profile": profile["id"],
            "effective_strategy_mode": eff_mode,
            "long_etf": profile[f"long_etf_{suffix}"],
            "short_etf": profile[f"short_etf_{suffix}"],
            "gold_etf": profile[f"gold_etf_{suffix}"],
            "cash_etf": profile[f"cash_etf_{suffix}"],
            "leverage": float(profile["leverage"]),
            "currency": "CAD" if mkt == "CA" else "USD",
        }
        if profile.get("is_multi_asset"):
            out_v["secondary_etf"] = profile[f"secondary_etf_{suffix}"]
            out_v["bond_etf"] = profile[f"bond_etf_{suffix}"]
        return out_v

    if mkt == "CA":
        # Global X BetaPro TQQQ.TO / SQQQ.TO provide native CAD 3x Alternative ETF exposure on TSX/Cboe Canada
        if mode == "CORE_1X":
            return {"long_etf": "HXQ.TO", "short_etf": "CASH.TO", "cash_etf": "CASH.TO", "leverage": 1.0, "currency": "CAD"}
        return {"long_etf": "TQQQ.TO", "short_etf": "SQQQ.TO", "cash_etf": "CASH.TO", "leverage": 3.0, "currency": "CAD"}

    if mode == "CORE_1X":
        return {"long_etf": "QQQ", "short_etf": "SGOV", "cash_etf": "SGOV", "leverage": 1.0, "currency": "USD"}
    return {"long_etf": "TQQQ", "short_etf": "SQQQ", "cash_etf": "SGOV", "leverage": 3.0, "currency": "USD"}

def fetch_gold_trend_state(
    cls,
    market: str = "US",
    use_live: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Checks GLD 20D/100D SMA trend gate (Close > 100D & 20D > 100D) for idle-cash Gold sleeve."""
    mkt = (market or "US").upper().strip()
    gold_etf = "CGL.TO" if mkt == "CA" else "GLD"
    offline_state = {
        "symbol": gold_etf,
        "reference_symbol": "GLD",
        "price": float(cls.DEFAULT_ETF_PRICES.get(gold_etf, 244.0)),
        "gld_price": float(cls.DEFAULT_ETF_PRICES.get("GLD", 244.0)),
        "sma_20": 238.5,
        "sma_100": 229.0,
        "trend_on": True,
        "source": "OFFLINE_DETERMINISTIC",
    }
    if not use_live:
        return offline_state

    cache_key = f"GLD|{gold_etf}"

    def _load() -> Optional[Dict[str, Any]]:
        chart = cls._fetch_yahoo_chart_json(
            "GLD", "range=1y&interval=1d", timeout=4.0, force_refresh=force_refresh
        )
        if not chart:
            return None
        raw_closes = chart.get("indicators", {}).get("quote", [{}])[0].get("close", [])
        closes = [float(x) for x in raw_closes if x is not None and float(x) > 0]
        if len(closes) < 100:
            return None
        gld_close = closes[-1]
        sma_20 = sum(closes[-20:]) / 20.0
        sma_100 = sum(closes[-100:]) / 100.0
        trend_on = bool(gld_close > sma_100 and sma_20 > sma_100)
        native_px = gld_close if gold_etf == "GLD" else cls.fetch_live_price(gold_etf, use_live=True, force_refresh=force_refresh)
        return {
            "symbol": gold_etf,
            "reference_symbol": "GLD",
            "price": round(float(native_px), 2),
            "gld_price": round(gld_close, 2),
            "sma_20": round(sma_20, 2),
            "sma_100": round(sma_100, 2),
            "trend_on": trend_on,
            "source": "YAHOO_FINANCE_LIVE",
        }

    loaded = _facade()._GOLD_TREND_CACHE.get_or_load(cache_key, _load, ttl=300.0, force_refresh=force_refresh)
    if loaded:
        return dict(loaded)
    return {
        **offline_state,
        "trend_on": False,
        "source": "UNAVAILABLE_FAIL_CLOSED",
    }

def _normalize_mode(cls, strategy_mode: Optional[str]) -> str:
    mode = (strategy_mode or "TOO_BUSY_LONG_ONLY").upper().strip()
    return mode if mode in cls.STRATEGY_MODES else "TOO_BUSY_LONG_ONLY"

def _normalize_vol_throttle_mode(cls, mode: Optional[str]) -> str:
    norm = (mode or "OFF").upper().strip()
    return norm if norm in cls.VOL_THROTTLE_MODES else "OFF"

def _normalize_profit_lock_mode(cls, mode: Optional[str]) -> str:
    norm = (mode or "OFF").upper().strip()
    return norm if norm in cls.PROFIT_LOCK_MODES else "OFF"

def _get_profit_lock_params(cls, mode: str, leverage: float) -> Optional[Dict[str, float]]:
    pl_mode = cls._normalize_profit_lock_mode(mode)
    if pl_mode == "OFF":
        return None
    lev = float(leverage or 3.0)
    if lev >= 2.5:
        table = {
            "BALANCED": {"t1": 20.0, "t2": 40.0, "cap1": 75.0, "cap2": 55.0},
            "CONSERVATIVE": {"t1": 15.0, "t2": 30.0, "cap1": 70.0, "cap2": 50.0},
        }
    elif lev >= 1.5:
        table = {
            "BALANCED": {"t1": 15.0, "t2": 30.0, "cap1": 75.0, "cap2": 55.0},
            "CONSERVATIVE": {"t1": 12.0, "t2": 24.0, "cap1": 70.0, "cap2": 50.0},
        }
    else:
        table = {
            "BALANCED": {"t1": 10.0, "t2": 20.0, "cap1": 75.0, "cap2": 55.0},
            "CONSERVATIVE": {"t1": 8.0, "t2": 16.0, "cap1": 70.0, "cap2": 50.0},
        }
    return dict(table[pl_mode])

def _apply_profit_lock(
    cls,
    target_long_pct: float,
    profit_lock_mode: str = "OFF",
    leverage: float = 3.0,
    current_gain_pct: Optional[float] = None,
    peak_gain_pct: Optional[float] = None,
    t1_hit: bool = False,
    t2_hit: bool = False,
    entry_date: Optional[str] = None,
    anchor_source: str = "NONE",
    long_etf: str = "TQQQ",
    cash_etf: str = "SGOV",
) -> Tuple[float, Dict[str, Any]]:
    """Opt-in leverage-scaled T1/T2 profit-taking caps & breakeven/T1 floor ratchet."""
    pl_mode = cls._normalize_profit_lock_mode(profit_lock_mode)
    pre_w = float(target_long_pct)
    lev = float(leverage or 3.0)
    params = cls._get_profit_lock_params(pl_mode, lev)
    if params is None:
        return pre_w, {
            "mode": "OFF",
            "leverage_tier": lev,
            "t1_trigger_pct": None,
            "t2_trigger_pct": None,
            "t1_cap_pct": None,
            "t2_cap_pct": None,
            "stage": "OFF",
            "anchor_source": "NONE",
            "entry_date": None,
            "current_gain_pct": round(float(current_gain_pct), 2) if current_gain_pct is not None else None,
            "peak_gain_pct": round(float(peak_gain_pct), 2) if peak_gain_pct is not None else None,
            "floor_stop_pct": None,
            "is_triggered": False,
            "pre_lock_long_pct": pre_w,
            "post_lock_long_pct": pre_w,
            "note_en": "Profit-Lock (T1/T2 House Money Ratchet) is OFF (baseline holding active).",
            "note_zh": "分段止盈与保本上移开关已关闭（保持原生趋势持仓节奏）。",
        }

    t1, t2 = params["t1"], params["t2"]
    cap1, cap2 = params["cap1"], params["cap2"]
    t2_floor = round(t1 * 0.85, 2)
    cur_g = round(float(current_gain_pct), 2) if current_gain_pct is not None else None
    pk_g = round(float(peak_gain_pct), 2) if peak_gain_pct is not None else cur_g
    if cur_g is not None and pk_g is not None:
        pk_g = max(pk_g, cur_g)

    eff_t2 = bool(t2_hit or (cur_g is not None and cur_g >= t2) or (pk_g is not None and pk_g >= t2))
    eff_t1 = bool(t1_hit or eff_t2 or (cur_g is not None and cur_g >= t1) or (pk_g is not None and pk_g >= t1))

    post_w = pre_w
    stage = "STANDBY"
    floor_stop: Optional[float] = None
    triggered = False

    if eff_t2 and cur_g is not None and cur_g < t2_floor and pre_w > 0.0:
        post_w = 0.0
        stage = "FLOOR_STOP_TRIGGERED"
        floor_stop = t2_floor
        triggered = True
        note_en = (
            f"Profit-Lock Floor Triggered: Gain retraced to {cur_g:+.1f}% (< +{t2_floor:.1f}% locked floor after T2); "
            f"rotating {int(pre_w)}% {long_etf} -> 0% (+100% {cash_etf})."
        )
        note_zh = (
            f"锁利底线触发：浮盈回落至 {cur_g:+.1f}%（跌破 T2 后锁定的 +{t2_floor:.1f}% 底线），"
            f"{long_etf} 从 {int(pre_w)}% 清仓落袋至 0%（全额泊入 {cash_etf}）。"
        )
    elif eff_t1 and not eff_t2 and cur_g is not None and cur_g < 0.0 and pre_w > 0.0:
        post_w = 0.0
        stage = "FLOOR_STOP_TRIGGERED"
        floor_stop = 0.0
        triggered = True
        note_en = (
            f"Breakeven Ratchet Triggered: Post-T1 gain slipped to {cur_g:+.1f}% (< 0% cost floor); "
            f"protecting capital in 100% {cash_etf}."
        )
        note_zh = (
            f"保本防线触发：触发 T1 后浮盈回落至 {cur_g:+.1f}%（跌破 0% 成本线），"
            f"自动获利了结并 100% 切回 {cash_etf} 保护本金。"
        )
    elif eff_t2:
        post_w = min(pre_w, cap2)
        stage = "T2_ACTIVE"
        floor_stop = t2_floor
        triggered = post_w < pre_w
        gain_txt = f"{cur_g:+.1f}%" if cur_g is not None else f">= +{t2:.0f}%"
        note_en = (
            f"T2 Profit-Lock ({pl_mode}, {gain_txt}): Capped {long_etf} <= {int(cap2)}% "
            f"(house-money mode with +{t2_floor:.1f}% profit floor)."
        )
        note_zh = (
            f"T2 二阶锁利 ({pl_mode}, 浮盈 {gain_txt})：{long_etf} 上限锁定 <= {int(cap2)}%"
            f"（余下利润泊入 {cash_etf}，止盈底线上移至 +{t2_floor:.1f}%）。"
        )
    elif eff_t1:
        post_w = min(pre_w, cap1)
        stage = "T1_ACTIVE"
        floor_stop = 0.0
        triggered = post_w < pre_w
        gain_txt = f"{cur_g:+.1f}%" if cur_g is not None else f">= +{t1:.0f}%"
        note_en = (
            f"T1 Profit-Lock ({pl_mode}, {gain_txt}): Trimmed {long_etf} cap to <= {int(cap1)}% "
            f"and armed 0% breakeven ratchet."
        )
        note_zh = (
            f"T1 一阶锁利 ({pl_mode}, 浮盈 {gain_txt})：{long_etf} 上限收窄至 <= {int(cap1)}%"
            f" 并启动 0% 保本底线保护。"
        )
    else:
        note_en = (
            f"Profit-Lock ({pl_mode}) standby: {long_etf} will scale down at T1 +{t1:.0f}% (cap {int(cap1)}%) "
            f"& T2 +{t2:.0f}% (cap {int(cap2)}%)."
        )
        note_zh = (
            f"分段锁利 ({pl_mode}) 待命：{long_etf} 浮盈达 +{t1:.0f}% 触发一阶减仓 (<= {int(cap1)}%)，"
            f"达 +{t2:.0f}% 触发二阶减仓 (<= {int(cap2)}%)。"
        )

    return post_w, {
        "mode": pl_mode,
        "leverage_tier": lev,
        "t1_trigger_pct": t1,
        "t2_trigger_pct": t2,
        "t1_cap_pct": cap1,
        "t2_cap_pct": cap2,
        "stage": stage,
        "anchor_source": anchor_source,
        "entry_date": entry_date,
        "current_gain_pct": cur_g,
        "peak_gain_pct": pk_g,
        "floor_stop_pct": floor_stop,
        "is_triggered": bool(triggered),
        "pre_lock_long_pct": pre_w,
        "post_lock_long_pct": post_w,
        "note_en": note_en,
        "note_zh": note_zh,
    }

def _compute_daily_risk_warning(
    cls,
    target_long_pct: float,
    rvol_10_pct: Optional[float],
    leverage: float = 3.0,
    total_equity: Optional[float] = None,
    risk_budget_pct: float = 4.0,
    long_etf: str = "TQQQ",
) -> Dict[str, Any]:
    """Display-only 1.5-sigma daily account risk gauge vs 4% equity shock budget."""
    rvol = max(8.0, float(rvol_10_pct)) if rvol_10_pct is not None else 20.0
    lev = float(leverage or 3.0)
    weight = max(0.0, float(target_long_pct)) / 100.0
    daily_sigma_ndx = (rvol / 100.0) / math.sqrt(252.0)
    daily_sigma_veh = lev * daily_sigma_ndx
    risk_pct = round(weight * 1.5 * daily_sigma_veh * 100.0, 2)
    dollar_risk = round(float(total_equity) * (risk_pct / 100.0), 2) if total_equity is not None else None
    implied_4pct_w = min(100.0, round((float(risk_budget_pct) / max(1e-6, 1.5 * daily_sigma_veh * 100.0)) * 100.0, 1))

    if risk_pct > 6.0:
        level = "HIGH_RISK"
        note_en = (
            f"High Daily Equity Risk (Display Only): At {target_long_pct:.0f}% {long_etf} & RVol {rvol:.1f}%, "
            f"a 1.5σ move swings {risk_pct:.2f}% of account equity (> {risk_budget_pct:.0f}% budget). "
            f"Informational parity weight ~{implied_4pct_w:.0f}%."
        )
        note_zh = (
            f"单日高波动风险提示（仅警示，不自动改仓）：当前 {target_long_pct:.0f}% {long_etf} 且 10日波动率 {rvol:.1f}%，"
            f"单日 1.5σ 冲击预计波动账户净值 {risk_pct:.2f}%（高于 {risk_budget_pct:.0f}% 舒适上限；等风险仓位约 {implied_4pct_w:.0f}%）。"
        )
    elif risk_pct > float(risk_budget_pct):
        level = "ELEVATED"
        note_en = (
            f"Elevated Daily Risk (Display Only): 1.5σ move equals {risk_pct:.2f}% of total equity "
            f"(above {risk_budget_pct:.0f}% comfort threshold; parity ~{implied_4pct_w:.0f}%)."
        )
        note_zh = (
            f"波动偏高提示（仅警示）：单日 1.5σ 冲击约为总账户净值的 {risk_pct:.2f}%"
            f"（略高于 {risk_budget_pct:.0f}% 预算，等风险仓位约 {implied_4pct_w:.0f}%）。"
        )
    else:
        level = "NORMAL"
        note_en = f"Daily 1.5σ equity risk ({risk_pct:.2f}%) sits comfortably within the {risk_budget_pct:.0f}% budget."
        note_zh = f"单日 1.5σ 账户净值风险仅 {risk_pct:.2f}%，处于 {risk_budget_pct:.0f}% 安全预算内。"

    return {
        "level": level,
        "is_triggered": level != "NORMAL",
        "display_only": True,
        "projected_1_5sigma_account_risk_pct": risk_pct,
        "projected_1_5sigma_dollar_risk": dollar_risk,
        "risk_budget_pct": float(risk_budget_pct),
        "rvol_10_pct": round(rvol, 2),
        "leverage_tier": lev,
        "implied_4pct_budget_weight_pct": implied_4pct_w,
        "note_en": note_en,
        "note_zh": note_zh,
    }

def _compute_mental_reset_guard(features: Dict[str, Any]) -> Dict[str, Any]:
    """Informational post-shock mental-reset cooldown notice against revenge sizing."""
    roc_1 = float(features.get("roc_1_pct") or 0.0)
    roc_5 = float(features.get("roc_5_pct") or 0.0)
    if roc_1 <= -3.0:
        triggered, reason = True, "DAILY_SHOCK_3PCT"
    elif roc_5 <= -6.0:
        triggered, reason = True, "WEEKLY_SHOCK_6PCT"
    else:
        triggered, reason = False, "NONE"
    if triggered:
        note_en = (
            f"Post-Loss Mental Reset (^NDX 1D {roc_1:+.2f}%, 5D {roc_5:+.2f}%): Follow the systematic target "
            f"weight mechanically — do not revenge-size, chase overnight spikes, or add to losers."
        )
        note_zh = (
            f"大跌后情绪冷却提示（^NDX 单日 {roc_1:+.2f}% / 5日 {roc_5:+.2f}%）：严格按模型目标权重机械执行，"
            f"切忌报复性加仓、夜盘追涨或亏损摊平。"
        )
    else:
        note_en = "Emotional discipline clear: no recent index shock requiring a post-loss cooldown."
        note_zh = "情绪风控正常：近期指数未出现剧烈单日暴跌，按正常纪律执行。"
    return {
        "is_triggered": triggered,
        "severity": "COOLDOWN" if triggered else "CLEAR",
        "trigger_reason": reason,
        "roc_1_pct": round(roc_1, 2),
        "roc_5_pct": round(roc_5, 2),
        "note_en": note_en,
        "note_zh": note_zh,
    }

def _compute_synthetic_swing_state(
    cls,
    bars: List[Tuple[str, float]],
    strategy_mode: str = "TOO_BUSY_LONG_ONLY",
    vol_throttle_mode: str = "OFF",
    profit_lock_mode: str = "OFF",
    leverage: float = 3.0,
    vol_scale_target: Optional[float] = None,
) -> Dict[str, Any]:
    """Replays trailing bars with zero look-ahead to anchor active 0%->long regime entry."""
    pl_mode = cls._normalize_profit_lock_mode(profit_lock_mode)
    if pl_mode == "OFF" or len(bars) < 252:
        return {
            "in_position": False, "entry_date": None, "current_gain_pct": None,
            "peak_gain_pct": None, "t1_hit": False, "t2_hit": False, "anchor_source": "NONE",
        }
    tail = bars[-500:]
    dates = [b[0] for b in tail]
    closes = [b[1] for b in tail]
    mode = cls._normalize_mode(strategy_mode)
    vol_mode = cls._normalize_vol_throttle_mode(vol_throttle_mode)
    lev = float(leverage or 3.0)
    params = cls._get_profit_lock_params(pl_mode, lev) or {"t1": 20.0, "t2": 40.0, "cap1": 75.0, "cap2": 55.0}
    rsi5_s = cls._compute_wilder_rsi_series(closes, 5)
    rsi10_s = cls._compute_wilder_rsi_series(closes, 10)
    ema10_s = cls._compute_ema_series(closes, 10)
    rvol10_s = cls._compute_rvol_series(closes, 10)

    in_pos = False
    entry_date: Optional[str] = None
    entry_px = 100.0
    cur_px = 100.0
    peak_gain = 0.0
    t1_hit = False
    t2_hit = False

    pl_cooldown = 0
    for idx in range(250, len(closes)):
        if idx > 250:
            r_ndx = (closes[idx] / closes[idx - 1]) - 1.0
            rf_ann = cls.get_historical_rf_rate(int(dates[idx][:4]))
            drag = ((max(0.0, lev - 1.0) * (rf_ann + 0.0050)) + (0.0095 if lev > 1.0 else 0.0020)) / 252.0
            cur_px *= 1.0 + max(-0.99, lev * r_ndx - drag)
        c = closes[idx]
        w20 = closes[idx - 19 : idx + 1]
        sma_20 = sum(w20) / 20.0
        sma_50 = sum(closes[idx - 49 : idx + 1]) / 50.0
        prev_sma_50 = sum(closes[idx - 50 : idx]) / 50.0
        sma_50_prev5 = sum(closes[idx - 54 : idx - 4]) / 50.0
        sma_50_slope_5d = ((sma_50 / sma_50_prev5) - 1.0) * 100.0 if sma_50_prev5 > 0 else 0.0
        sma_250 = sum(closes[idx - 249 : idx + 1]) / 250.0
        prev_sma_250 = sum(closes[idx - 250 : idx]) / 250.0
        std_20 = math.sqrt(max(1e-9, sum((x - sma_20) ** 2 for x in w20) / 20.0))
        roc_5 = ((c / closes[idx - 5]) - 1.0) * 100.0
        roc_5_prev = ((closes[idx - 5] / closes[idx - 10]) - 1.0) * 100.0
        feat = {
            "current_close": c,
            "prev_above_250": bool(closes[idx - 1] > prev_sma_250),
            "prev_above_50": bool(closes[idx - 1] > prev_sma_50),
            "sma_50_slope_5d_pct": round(sma_50_slope_5d, 3),
            "ema_10": ema10_s[idx],
            "sma_20": sma_20, "sma_50": sma_50, "sma_250": sma_250,
            "ext_50_pct": ((c / sma_50) - 1.0) * 100.0,
            "ext_250_pct": ((c / sma_250) - 1.0) * 100.0,
            "roc_1_pct": ((c / closes[idx - 1]) - 1.0) * 100.0,
            "roc_5_pct": roc_5,
            "roc_10_pct": ((c / closes[idx - 10]) - 1.0) * 100.0,
            "roc_20_pct": ((c / closes[idx - 20]) - 1.0) * 100.0,
            "d_roc_5_pct": roc_5 - roc_5_prev,
            "z_bb_20": (c - sma_20) / std_20,
            "rsi_5": rsi5_s[idx], "rsi_10": rsi10_s[idx], "rvol_10_pct": rvol10_s[idx],
        }
        sc = cls._score_sub_strategies(feat, mode, vol_throttle_mode=vol_mode, vol_scale_target=vol_scale_target)
        w = sc["target_long_pct"]
        if pl_cooldown > 0:
            if c > sma_20:
                pl_cooldown = 0
            else:
                pl_cooldown -= 1
                w = 0.0
        if in_pos and w > 0.0:
            cur_gain = ((cur_px / entry_px) - 1.0) * 100.0
            peak_gain = max(peak_gain, cur_gain)
            w, _pl = cls._apply_profit_lock(
                w, pl_mode, lev, current_gain_pct=cur_gain, peak_gain_pct=peak_gain,
                t1_hit=t1_hit, t2_hit=t2_hit, anchor_source="REGIME_ENTRY",
            )
            t1_hit = t1_hit or (_pl["stage"] in ("T1_ACTIVE", "T2_ACTIVE"))
            t2_hit = t2_hit or (_pl["stage"] == "T2_ACTIVE")
            if _pl.get("stage") == "FLOOR_STOP_TRIGGERED":
                pl_cooldown = 5
        if not in_pos and w > 0.0:
            in_pos = True
            entry_date = dates[idx]
            entry_px = cur_px
            peak_gain = 0.0
            t1_hit = False
            t2_hit = False
        elif in_pos and w == 0.0:
            in_pos = False
            entry_date = None
            peak_gain = 0.0
            t1_hit = False
            t2_hit = False

    cur_gain_out = ((cur_px / entry_px) - 1.0) * 100.0 if in_pos else None
    return {
        "in_position": in_pos,
        "entry_date": entry_date,
        "current_gain_pct": round(cur_gain_out, 2) if cur_gain_out is not None else None,
        "peak_gain_pct": round(peak_gain, 2) if in_pos else None,
        "t1_hit": t1_hit,
        "t2_hit": t2_hit,
        "anchor_source": "REGIME_ENTRY" if in_pos else "NONE",
        "params": params,
    }

def compute_multi_asset_allocation(
    cls,
    market: str = "US",
    use_live: bool = True,
    force_refresh: bool = False,
    target_vol_pct: float = 16.0,
    preloaded_closes: Optional[Dict[str, List[float]]] = None,
    rf_ann: Optional[float] = None,
    vix_term_ratio: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Cross-Asset 1x Dual Momentum + Vol16 Allocator (MULTI_ASSET_1X_CONSERVATIVE):
    Scores QQQ, SPY, GLD, TLT by 1M/3M/6M excess momentum above T-Bills, applies
    200D (equity) / 100D (gold & bond) trend filters + VIX backwardation brake,
    and weights top 1-2 passing sleeves by inverse 20D volatility (<=100%, residual in SGOV/CBIL.TO).
    """
    mkt = (market or "US").upper().strip()
    is_ca = mkt == "CA"
    asset_specs = [
        ("QQQ", "QQC.TO" if is_ca else "QQQ", "EQUITY", 200, 75.0),
        ("SPY", "XIC.TO" if is_ca else "SPY", "EQUITY", 200, 75.0),
        ("GLD", "CGL.TO" if is_ca else "GLD", "GOLD", 100, 45.0),
        ("TLT", "ZTL.TO" if is_ca else "TLT", "BOND", 100, 40.0),
    ]
    cash_sym = "CBIL.TO" if is_ca else "SGOV"

    def _offline_series(base: float, drift: float, phase: float) -> List[float]:
        out: List[float] = []
        px = base
        for idx in range(260):
            px *= math.exp((drift / 252.0) + 0.004 * math.sin(idx * 0.14 + phase))
            out.append(round(px, 2))
        return out

    series_map: Dict[str, List[float]] = {}
    if preloaded_closes is not None:
        series_map = {k: list(v) for k, v in preloaded_closes.items()}
    elif not use_live:
        series_map = {
            "QQQ": _offline_series(450.0, 0.14, 0.2),
            "SPY": _offline_series(540.0, 0.11, 1.1),
            "GLD": _offline_series(225.0, 0.09, 2.0),
            "TLT": _offline_series(92.0, -0.02, 2.8),
        }
    else:
        def _load_2y(sym: str) -> List[float]:
            chart = cls._fetch_yahoo_chart_json(sym, "range=2y&interval=1d", timeout=5.0, force_refresh=force_refresh)
            if not chart:
                return []
            raw = chart.get("indicators", {}).get("quote", [{}])[0].get("close", [])
            return [float(x) for x in raw if x is not None and float(x) > 0]

        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = {ref: pool.submit(_load_2y, ref) for ref, *_ in asset_specs}
            for ref, fut in futs.items():
                series_map[ref] = fut.result()

    if rf_ann is None:
        if use_live:
            irx_px, irx_prov = cls.fetch_live_price_with_provenance("^IRX", use_live=True, force_refresh=force_refresh)
            eff_rf = (irx_px / 100.0) if irx_prov != "FALLBACK_DEFAULT" and irx_px > 0 else 0.042
        else:
            eff_rf = 0.042
    else:
        eff_rf = float(rf_ann)

    if vix_term_ratio is None and use_live:
        vix_px, v_p = cls.fetch_live_price_with_provenance("^VIX", use_live=True, force_refresh=force_refresh)
        vix3m_px, v3_p = cls.fetch_live_price_with_provenance("^VIX3M", use_live=True, force_refresh=force_refresh)
        vr = (vix_px / vix3m_px) if (v_p != "FALLBACK_DEFAULT" and v3_p != "FALLBACK_DEFAULT" and vix3m_px > 0) else 0.92
    else:
        vr = float(vix_term_ratio) if vix_term_ratio is not None else 0.92

    eq_backwardation_brake = bool(vr >= 1.02)
    candidates: List[Dict[str, Any]] = []
    scored_rows: List[Dict[str, Any]] = []

    for ref, native, role, trend_win, max_cap in asset_specs:
        cls_list = series_map.get(ref) or []
        if len(cls_list) < max(127, trend_win):
            scored_rows.append({
                "symbol": ref, "native_symbol": native, "role": role, "weight_pct": 0.0,
                "score_pct": None, "rvol_20_pct": None, "trend_ok": False, "eligible": False,
            })
            continue
        curr = cls_list[-1]
        r21 = (curr / cls_list[-22]) - 1.0
        r63 = (curr / cls_list[-64]) - 1.0
        r126 = (curr / cls_list[-127]) - 1.0
        score = (
            0.25 * (r21 - eff_rf * (21.0 / 252.0))
            + 0.40 * (r63 - eff_rf * (63.0 / 252.0))
            + 0.35 * (r126 - eff_rf * (126.0 / 252.0))
        )
        rets_20 = [(cls_list[k] / cls_list[k - 1]) - 1.0 for k in range(-20, 0)]
        mu_20 = sum(rets_20) / 20.0
        rvol_20 = max(8.0, math.sqrt(sum((r - mu_20) ** 2 for r in rets_20) / 20.0) * math.sqrt(252.0) * 100.0)
        sma_trend = sum(cls_list[-trend_win:]) / float(trend_win)
        trend_ok = bool(curr > sma_trend)
        if role == "EQUITY" and eq_backwardation_brake:
            trend_ok = False
        eligible = bool(score > 0.0 and trend_ok)
        row = {
            "symbol": ref,
            "native_symbol": native,
            "role": role,
            "weight_pct": 0.0,
            "score_pct": round(score * 100.0, 2),
            "rvol_20_pct": round(rvol_20, 2),
            "trend_ok": trend_ok,
            "eligible": eligible,
            "max_cap_pct": max_cap,
        }
        scored_rows.append(row)
        if eligible:
            candidates.append(row)

    candidates.sort(key=lambda r: float(r["score_pct"]), reverse=True)
    top = candidates[:2]
    if top:
        inv_vols = [1.0 / float(r["rvol_20_pct"]) for r in top]
        sum_inv = sum(inv_vols)
        base_weights = [iv / max(1e-9, sum_inv) for iv in inv_vols]
        # Portfolio-level Vol16 scaling (assumes conservative rho=1.0 upper bound across top 1-2 sleeves)
        port_vol = sum(bw * float(r["rvol_20_pct"]) for bw, r in zip(base_weights, top))
        port_scale = min(1.0, float(target_vol_pct) / max(8.0, port_vol))
        raw_total = 0.0
        for row, bw in zip(top, base_weights):
            wt = min(float(row["max_cap_pct"]), bw * port_scale * 100.0)
            row["weight_pct"] = round(wt / 5.0) * 5.0
            raw_total += row["weight_pct"]
        if raw_total > 100.0:
            scale = 100.0 / raw_total
            for row in top:
                row["weight_pct"] = round((row["weight_pct"] * scale) / 5.0) * 5.0

    # Aggregate into primary equity (QQQ/SPY -> target_long_pct), gold (GLD -> target_gold_pct), bond (TLT -> target_bond_pct), cash (SGOV/CBIL)
    weights_by_role = {"EQUITY": 0.0, "GOLD": 0.0, "BOND": 0.0}
    for row in scored_rows:
        if row["weight_pct"] > 0:
            weights_by_role[row["role"]] += float(row["weight_pct"])
    eq_pct = round(weights_by_role["EQUITY"], 1)
    gold_pct = round(weights_by_role["GOLD"], 1)
    bond_pct = round(weights_by_role["BOND"], 1)
    cash_pct = max(0.0, round(100.0 - eq_pct - gold_pct - bond_pct, 1))

    return {
        "market": mkt,
        "cash_symbol": cash_sym,
        "rf_ann_pct": round(eff_rf * 100.0, 2),
        "vix_term_ratio": round(vr, 3),
        "eq_backwardation_brake": eq_backwardation_brake,
        "allocations": scored_rows,
        "target_equity_pct": eq_pct,
        "target_gold_pct": gold_pct,
        "target_bond_pct": bond_pct,
        "target_cash_pct": cash_pct,
    }


def get_vol_daily_map(
    cls,
    symbol: str,
    use_live: bool = True,
    force_refresh: bool = False,
    use_adjclose: bool = False,
) -> Dict[str, float]:
    """Loads full daily closing series (^VXN / ^VIX / ETFs) via period1/period2 (optionally adjclose total-return)."""
    if not use_live:
        return {}
    sym = symbol.upper().strip()
    cache_key = f"{sym}|ADJ" if use_adjclose else sym

    def _load() -> Optional[Dict[str, float]]:
        chart = cls._fetch_yahoo_chart_json(
            sym,
            f"period1=631152000&period2={int(time.time()) + 86400}&interval=1d",
            timeout=6.0,
            force_refresh=force_refresh,
        )
        if not chart:
            return None
        ts_list = chart.get("timestamp", [])
        ind = chart.get("indicators", {})
        adj_list = (ind.get("adjclose") or [{}])[0].get("adjclose", []) if use_adjclose else []
        raw_list = (ind.get("quote") or [{}])[0].get("close", [])
        closes = adj_list if (use_adjclose and len(adj_list) == len(ts_list) and any(x is not None for x in adj_list)) else raw_list
        vol_map: Dict[str, float] = {}
        for t, c in zip(ts_list, closes):
            if c is not None and float(c) > 0:
                d_str = _facade().datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d")
                vol_map[d_str] = round(float(c), 4 if use_adjclose else 2)
        return vol_map or None

    loaded = _facade()._VOL_HISTORY_CACHE.get_or_load(cache_key, _load, ttl=3600.0, force_refresh=force_refresh)
    return dict(loaded) if loaded else {}
