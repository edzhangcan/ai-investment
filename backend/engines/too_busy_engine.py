"""
TooBusyEngine: Standalone 10-Minute EOD Systematic Index Allocation Engine ("Too Busy" Tool - Tab 5).
100% decoupled from Prism Loop's core single-stock engines.

Why this architecture is separate:
- Core strategies operate on ^NDX unleveraged index signals evaluated once daily at 15:50 EST
  (avoiding SEC <$25K Pattern Day Trader rules via overnight holding and filtering noisy morning whipsaws).
- Supports three risk tracks on one shared rule core:
  1. TOO_BUSY_LONG_ONLY: Leveraged Growth ETF (TQQQ / TQQQ.TO) + T-Bill Shield (SGOV / CASH.TO).
  2. TOO_BUSY_DUAL: Adds tactical bear shorts (SQQQ / SQQQ.TO) via S6/S7 with an RSI(10) >= 30 anti-squeeze floor.
  3. CORE_1X: Unleveraged QQQ / HXQ.TO control baseline using the same core rules.
"""

import json
import math
import re
import time
import logging
import datetime
import threading
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Dict, Any, List, Optional, Tuple

from backend.engines.too_busy_guide import (
    build_equivalent_etf_matrix,
    build_sub_strategy_cards,
    build_beginner_decision_guide as build_guide_payload,
)

logger = logging.getLogger(__name__)

# Live intraday caches remain strictly separated from offline deterministic bars so
# unit tests passing use_live=False never overwrite or poison production market state.
_ENGINE_LOCK = threading.Lock()
_NDX_LIVE_CACHE: Dict[str, Any] = {"timestamp": 0.0, "bars": [], "is_live_source": False}
_NDX_OFFLINE_CACHE: List[Tuple[str, float]] = []
from backend.core.resilience import BoundedTTLCache, create_ttl_cache, fetch_json_resilient

_ETF_PRICE_CACHE: BoundedTTLCache[str, float] = create_ttl_cache("toobusy_etf_prices", max_size=64, default_ttl=30.0)
_FUTURES_GAP_CACHE: BoundedTTLCache[str, Dict[str, Any]] = create_ttl_cache("toobusy_futures_gap", max_size=16, default_ttl=30.0)
_VOL_HISTORY_CACHE: BoundedTTLCache[str, Dict[str, float]] = create_ttl_cache("toobusy_vol_history", max_size=8, default_ttl=3600.0)
_GOLD_TREND_CACHE: BoundedTTLCache[str, Dict[str, Any]] = create_ttl_cache("toobusy_gold_trend", max_size=8, default_ttl=300.0)
_MARKET_NEWS_CACHE: Dict[str, Any] = {"timestamp": 0.0, "items": []}

_LIVE_PRICE_TTL_SECONDS = 30.0
_LIVE_BARS_TTL_SECONDS = 60.0
_LIVE_NEWS_TTL_SECONDS = 300.0
_BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


def _get_ny_tz() -> datetime.tzinfo:
    """Returns US/Eastern tzinfo, falling back to fixed UTC-5 if Windows lacks tzdata."""
    try:
        return ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        return datetime.timezone(datetime.timedelta(hours=-5))


class TooBusyEngine:
    """Standalone 10-Minute End-of-Day (15:50 EST) Systematic Index Engine for Busy & Small-Account (<$10K) Traders."""

    STRATEGY_MODES = ("TOO_BUSY_LONG_ONLY", "CORE_1X", "TOO_BUSY_DUAL")
    STRATEGY_PROFILES: Dict[str, Dict[str, Any]] = {
        "PRISM_SHIELD_2X": {
            "id": "PRISM_SHIELD_2X",
            "label_en": "Prism Shield 2x (TFSA Low-Churn)",
            "label_zh": "棱镜护盾 2x (TFSA 低频高夏普)",
            "leverage": 2.0,
            "default_strategy_mode": "TOO_BUSY_LONG_ONLY",
            "allow_dual_override": False,
            "long_etf_us": "QLD",
            "long_etf_ca": "QQU.TO",
            "short_etf_us": "SQQQ",
            "short_etf_ca": "QQD.TO",
            "gold_etf_us": "GLD",
            "gold_etf_ca": "CGL.TO",
            "cash_etf_us": "SGOV",
            "cash_etf_ca": "CBIL.TO",
            "vol_scale_target": 18.0,
            "gold_idle_cap_pct": 45.0,
            "default_profit_lock_mode": "BALANCED",
            "default_hysteresis_pct": 25.0,
            "min_hold_days": 5,
        },
        "TOO_BUSY_3X_GROWTH": {
            "id": "TOO_BUSY_3X_GROWTH",
            "label_en": "3x Growth Attack (RRSP / High-Beta)",
            "label_zh": "3x 进攻成长 (RRSP / 高弹性)",
            "leverage": 3.0,
            "default_strategy_mode": "TOO_BUSY_LONG_ONLY",
            "allow_dual_override": True,
            "long_etf_us": "TQQQ",
            "long_etf_ca": "TQQQ.TO",
            "short_etf_us": "SQQQ",
            "short_etf_ca": "SQQQ.TO",
            "gold_etf_us": "GLD",
            "gold_etf_ca": "CGL.TO",
            "cash_etf_us": "SGOV",
            "cash_etf_ca": "CBIL.TO",
            "vol_scale_target": 18.0,
            "gold_idle_cap_pct": 35.0,
            "default_profit_lock_mode": "BALANCED",
            "default_hysteresis_pct": 15.0,
            "min_hold_days": 0,
        },
        "CORE_1X_DEFENSIVE": {
            "id": "CORE_1X_DEFENSIVE",
            "label_en": "1x Defensive Core (Ultra-Low DD)",
            "label_zh": "1x 稳健基石 (极低回撤)",
            "leverage": 1.0,
            "default_strategy_mode": "CORE_1X",
            "allow_dual_override": False,
            "long_etf_us": "QQQ",
            "long_etf_ca": "QQC.TO",
            "short_etf_us": "SGOV",
            "short_etf_ca": "CBIL.TO",
            "gold_etf_us": "GLD",
            "gold_etf_ca": "CGL.TO",
            "cash_etf_us": "SGOV",
            "cash_etf_ca": "CBIL.TO",
            "vol_scale_target": None,
            "gold_idle_cap_pct": 45.0,
            "default_profit_lock_mode": "BALANCED",
            "default_hysteresis_pct": 20.0,
            "min_hold_days": 5,
        },
    }
    VOL_THROTTLE_MODES = ("OFF", "CAP_60", "CAP_50")
    PROFIT_LOCK_MODES = ("OFF", "BALANCED", "CONSERVATIVE")
    DAILY_RISK_BUDGET_PCT = 4.0
    VOL_THROTTLE_VXN_THRESHOLD = 28.0
    VOL_THROTTLE_VIX_THRESHOLD = 23.0
    RECLAIM_250D_BUFFER_PCT = 0.75
    BELOW_50D_RVOL_TRIGGER_PCT = 30.0
    BELOW_50D_VOL_TARGET_NUMERATOR = 15.0
    BELOW_50D_EXTREME_VXN_CAP_THRESHOLD = 32.0
    BELOW_50D_EXTREME_VIX_CAP_THRESHOLD = 27.0
    BELOW_50D_EXTREME_VOL_CAP_PCT = 20.0
    EVENT_GUARDRAIL_FRAGILE_CAP_PCT = 20.0

    DEFAULT_ETF_PRICES: Dict[str, float] = {
        "^NDX": 20850.0,
        "^VIX": 18.0,
        "^VXN": 21.5,
        "QLD": 102.50,
        "GLD": 244.00,
        "CGL.TO": 28.40,
        "TQQQ": 78.50,
        "SQQQ": 28.40,
        "QQQ": 505.00,
        "SGOV": 100.25,
        "TQQQ.TO": 26.78,
        "SQQQ.TO": 8.21,
        "QQU.TO": 31.74,
        "QQD.TO": 25.31,
        "HQU.TO": 24.80,
        "HQD.TO": 14.20,
        "HXQ.TO": 76.40,
        "QQC.TO": 46.71,
        "CASH.TO": 50.00,
        "CBIL.TO": 50.01,
    }

    # Historical approximate 3-Month T-Bill / Fed Funds annualized yields used both for
    # safe-harbor cash interest and realistic leveraged ETF swap financing drag (2x borrowing cost).
    _HISTORICAL_RF_BRACKETS: Tuple[Tuple[int, float], ...] = (
        (1989, 0.075),
        (1994, 0.050),
        (2000, 0.055),
        (2004, 0.022),
        (2007, 0.045),
        (2015, 0.0025),
        (2019, 0.018),
        (2021, 0.002),
    )

    @classmethod
    def get_historical_rf_rate(cls, year: int) -> float:
        """Returns approximate historical annual US 3-Month T-Bill yield for year."""
        for max_yr, rate in cls._HISTORICAL_RF_BRACKETS:
            if year <= max_yr:
                return rate
        return 0.045

    @classmethod
    def resolve_strategy_profile(cls, strategy_profile: Optional[str]) -> Optional[Dict[str, Any]]:
        """Resolves optional strategy profile key; returns None when omitted for legacy backward compatibility."""
        if strategy_profile is None:
            return None
        key = str(strategy_profile).upper().strip()
        if not key:
            return None
        return dict(cls.STRATEGY_PROFILES.get(key) or cls.STRATEGY_PROFILES["PRISM_SHIELD_2X"])

    @classmethod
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
            return {
                "strategy_profile": profile["id"],
                "effective_strategy_mode": eff_mode,
                "long_etf": profile[f"long_etf_{suffix}"],
                "short_etf": profile[f"short_etf_{suffix}"],
                "gold_etf": profile[f"gold_etf_{suffix}"],
                "cash_etf": profile[f"cash_etf_{suffix}"],
                "leverage": float(profile["leverage"]),
                "currency": "CAD" if mkt == "CA" else "USD",
            }

        if mkt == "CA":
            # Global X BetaPro TQQQ.TO / SQQQ.TO provide native CAD 3x Alternative ETF exposure on TSX/Cboe Canada
            if mode == "CORE_1X":
                return {"long_etf": "HXQ.TO", "short_etf": "CASH.TO", "cash_etf": "CASH.TO", "leverage": 1.0, "currency": "CAD"}
            return {"long_etf": "TQQQ.TO", "short_etf": "SQQQ.TO", "cash_etf": "CASH.TO", "leverage": 3.0, "currency": "CAD"}

        if mode == "CORE_1X":
            return {"long_etf": "QQQ", "short_etf": "SGOV", "cash_etf": "SGOV", "leverage": 1.0, "currency": "USD"}
        return {"long_etf": "TQQQ", "short_etf": "SQQQ", "cash_etf": "SGOV", "leverage": 3.0, "currency": "USD"}

    @classmethod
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

        loaded = _GOLD_TREND_CACHE.get_or_load(cache_key, _load, ttl=300.0, force_refresh=force_refresh)
        return dict(loaded) if loaded else {**offline_state, "source": "OFFLINE_FALLBACK"}

    @classmethod
    def _normalize_mode(cls, strategy_mode: Optional[str]) -> str:
        mode = (strategy_mode or "TOO_BUSY_LONG_ONLY").upper().strip()
        return mode if mode in cls.STRATEGY_MODES else "TOO_BUSY_LONG_ONLY"

    @classmethod
    def _normalize_vol_throttle_mode(cls, mode: Optional[str]) -> str:
        norm = (mode or "OFF").upper().strip()
        return norm if norm in cls.VOL_THROTTLE_MODES else "OFF"

    @classmethod
    def _normalize_profit_lock_mode(cls, mode: Optional[str]) -> str:
        norm = (mode or "OFF").upper().strip()
        return norm if norm in cls.PROFIT_LOCK_MODES else "OFF"

    @classmethod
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

    @classmethod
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

    @classmethod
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

    @staticmethod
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

    @classmethod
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
            sma_250 = sum(closes[idx - 249 : idx + 1]) / 250.0
            prev_sma_250 = sum(closes[idx - 250 : idx]) / 250.0
            std_20 = math.sqrt(max(1e-9, sum((x - sma_20) ** 2 for x in w20) / 20.0))
            roc_5 = ((c / closes[idx - 5]) - 1.0) * 100.0
            roc_5_prev = ((closes[idx - 5] / closes[idx - 10]) - 1.0) * 100.0
            feat = {
                "current_close": c,
                "prev_above_250": bool(closes[idx - 1] > prev_sma_250),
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
            if in_pos:
                cur_gain = ((cur_px / entry_px) - 1.0) * 100.0
                peak_gain = max(peak_gain, cur_gain)
                w, _pl = cls._apply_profit_lock(
                    w, pl_mode, lev, current_gain_pct=cur_gain, peak_gain_pct=peak_gain,
                    t1_hit=t1_hit, t2_hit=t2_hit, anchor_source="REGIME_ENTRY",
                )
                t1_hit = t1_hit or (_pl["stage"] in ("T1_ACTIVE", "T2_ACTIVE"))
                t2_hit = t2_hit or (_pl["stage"] == "T2_ACTIVE")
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

    @classmethod
    def get_vol_daily_map(
        cls,
        symbol: str,
        use_live: bool = True,
        force_refresh: bool = False,
    ) -> Dict[str, float]:
        """Loads full daily closing volatility series (^VXN / ^VIX) via period1/period2 (never range=max)."""
        if not use_live:
            return {}
        sym = symbol.upper().strip()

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
            closes = chart.get("indicators", {}).get("quote", [{}])[0].get("close", [])
            vol_map: Dict[str, float] = {}
            for t, c in zip(ts_list, closes):
                if c is not None and float(c) > 0:
                    d_str = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d")
                    vol_map[d_str] = round(float(c), 2)
            return vol_map or None

        loaded = _VOL_HISTORY_CACHE.get_or_load(sym, _load, ttl=3600.0, force_refresh=force_refresh)
        return dict(loaded) if loaded else {}

    @staticmethod
    def _is_us_early_close_day(dt: datetime.datetime) -> bool:
        """Detects NYSE/NASDAQ 13:00 EST early-close sessions (Black Friday, Christmas Eve, July 3rd)."""
        weekday = dt.weekday()
        if weekday >= 5:
            return False
        # Black Friday: Friday after the 4th Thursday of November (Nov 23..29)
        if dt.month == 11 and weekday == 4 and 23 <= dt.day <= 29:
            return True
        if dt.month == 12 and dt.day == 24:
            return True
        if dt.month == 7 and dt.day == 3:
            return True
        return False

    @classmethod
    def get_execution_clock_status(cls, now_est: Optional[datetime.datetime] = None) -> Dict[str, Any]:
        """Classifies NY market clock into PRE_WINDOW, live EOD ACTION_WINDOW_OPEN (15:50 or 12:50 early-close), or MARKET_CLOSED."""
        if now_est is None:
            now_est = datetime.datetime.now(_get_ny_tz())
        weekday = now_est.weekday()
        hhmm = now_est.hour * 100 + now_est.minute
        time_str = now_est.strftime("%H:%M EST")

        early_close = cls._is_us_early_close_day(now_est)
        close_hhmm = 1300 if early_close else 1600
        win_start_hhmm = 1250 if early_close else 1550
        win_str = "12:50 EST (13:00 Early Close)" if early_close else "15:50 EST"

        if weekday >= 5 or hhmm < 930 or hhmm >= close_hhmm:
            return {
                "window_state": "MARKET_CLOSED",
                "current_time_est": time_str,
                "is_action_window_live": False,
                "is_early_close_session": early_close,
                "action_window_est": win_str,
                "label_en": f"Market Closed ({time_str}) — Previewing Signal for Next {win_str} Session",
                "label_zh": f"休市时段 ({time_str}) — 当前为下一交易日 {win_str} 尾盘预览信号",
            }
        if win_start_hhmm <= hhmm < close_hhmm:
            return {
                "window_state": "ACTION_WINDOW_OPEN",
                "current_time_est": time_str,
                "is_action_window_live": True,
                "is_early_close_session": early_close,
                "action_window_est": win_str,
                "label_en": f"{win_str} EOD Action Window LIVE ({time_str}) — Execute Rebalance Ticket Now",
                "label_zh": f"{win_str} 尾盘调仓窗口已开启 ({time_str}) — 可立即执行整数股调仓",
            }
        return {
            "window_state": "PRE_WINDOW",
            "current_time_est": time_str,
            "is_action_window_live": False,
            "is_early_close_session": early_close,
            "action_window_est": win_str,
            "label_en": f"Intraday Pre-Window ({time_str}) — Wait Until {win_str} Before Placing Orders",
            "label_zh": f"盘中观察期 ({time_str}) — 请耐心等待至收盘前 {win_str} 再统一下单",
        }

    # ------------------------------------------------------------------
    # Real-Time Yahoo Finance Feed Helpers (Single Shared HTTP Client)
    # ------------------------------------------------------------------

    @staticmethod
    def _fetch_yahoo_chart_json(
        symbol: str,
        query_string: str,
        timeout: float = 4.0,
        force_refresh: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """Shared Yahoo Finance v8 chart JSON fetcher with cache-busting support on manual refresh."""
        buster = f"&_ts={int(time.time() * 1000)}" if force_refresh else ""
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?{query_string}{buster}"
        headers = {"User-Agent": _BROWSER_UA}
        if force_refresh:
            headers["Cache-Control"] = "no-cache"
            headers["Pragma"] = "no-cache"

        data = fetch_json_resilient(
            url, host_key="yahoo_chart", timeout=timeout, retries=1, extra_headers=headers, force_refresh=force_refresh
        )
        if not isinstance(data, dict):
            return None
        results = data.get("chart", {}).get("result", [])
        return results[0] if results else None

    # Horizons ETFs rebranded 2x Nasdaq-100 TSX tickers on Yahoo Finance from HQU.TO/HQD.TO to QQU.TO/QQD.TO
    _YAHOO_TICKER_ALIASES: Dict[str, str] = {
        "HQU.TO": "QQU.TO",
        "HQD.TO": "QQD.TO",
    }

    @classmethod
    def fetch_live_price_with_provenance(
        cls,
        symbol: str,
        use_live: bool = True,
        force_refresh: bool = False,
    ) -> Tuple[float, str]:
        """Returns `(price, provenance)` where provenance is `LIVE` | `CACHED_LIVE` | `FALLBACK_DEFAULT`."""
        sym = symbol.upper().strip()
        if not use_live:
            return cls.DEFAULT_ETF_PRICES.get(sym, 100.0), "FALLBACK_DEFAULT"

        if not force_refresh:
            cached = _ETF_PRICE_CACHE.get(sym)
            if cached is not None:
                return float(cached), "CACHED_LIVE"

        yahoo_sym = cls._YAHOO_TICKER_ALIASES.get(sym, sym)
        chart = cls._fetch_yahoo_chart_json(yahoo_sym, "range=5d&interval=1d", timeout=3.5, force_refresh=force_refresh)
        if chart:
            meta_p = chart.get("meta", {}).get("regularMarketPrice")
            if meta_p and float(meta_p) > 0:
                val = round(float(meta_p), 2)
                _ETF_PRICE_CACHE.set(sym, val, ttl=_LIVE_PRICE_TTL_SECONDS)
                return val, "LIVE"

            closes = [c for c in chart.get("indicators", {}).get("quote", [{}])[0].get("close", []) if c is not None]
            if closes:
                val = round(float(closes[-1]), 2)
                _ETF_PRICE_CACHE.set(sym, val, ttl=_LIVE_PRICE_TTL_SECONDS)
                return val, "LIVE"

        return cls.DEFAULT_ETF_PRICES.get(sym, 100.0), "FALLBACK_DEFAULT"

    @classmethod
    def fetch_live_price(cls, symbol: str, use_live: bool = True, force_refresh: bool = False) -> float:
        """Returns real-time regularMarketPrice (30s TTL unless force_refresh=True), or offline default."""
        px, _ = cls.fetch_live_price_with_provenance(symbol, use_live=use_live, force_refresh=force_refresh)
        return px

    @classmethod
    def generate_deterministic_ndx_history(cls) -> List[Tuple[str, float]]:
        """
        Generates a deterministic, regime-accurate 40-year daily ^NDX series (1986-2026)
        used exclusively when offline or when unit tests specify use_live=False.
        """
        annual_drift_map = {
            1986: 0.07, 1987: 0.10, 1988: 0.13, 1989: 0.26, 1990: -0.10,
            1991: 0.64, 1992: 0.09, 1993: 0.10, 1994: 0.01, 1995: 0.42,
            1996: 0.42, 1997: 0.20, 1998: 0.85, 1999: 1.02, 2000: -0.37,
            2001: -0.33, 2002: -0.38, 2003: 0.49, 2004: 0.10, 2005: 0.01,
            2006: 0.07, 2007: 0.19, 2008: -0.42, 2009: 0.54, 2010: 0.19,
            2011: 0.03, 2012: 0.17, 2013: 0.35, 2014: 0.18, 2015: 0.08,
            2016: 0.06, 2017: 0.31, 2018: -0.01, 2019: 0.38, 2020: 0.47,
            2021: 0.27, 2022: -0.33, 2023: 0.54, 2024: 0.25, 2025: 0.18,
            2026: 0.14,
        }
        bars: List[Tuple[str, float]] = []
        price = 132.0
        for yr in range(1986, 2027):
            target_ann = annual_drift_map.get(yr, 0.12)
            daily_mu = math.log(max(0.15, 1.0 + target_ann)) / 252.0
            vol = 0.019 if target_ann < 0 else (0.015 if yr in (1998, 1999, 2020) else 0.011)
            for d_idx in range(252):
                month = min(12, (d_idx // 21) + 1)
                day = min(28, (d_idx % 21) + 1)
                wave = math.sin(d_idx * 0.23 + yr * 1.7) * vol + math.cos(d_idx * 0.61 + yr) * (vol * 0.45)
                price = max(20.0, price * math.exp(daily_mu + wave * 0.35))
                bars.append((f"{yr:04d}-{month:02d}-{day:02d}", round(price, 2)))
        return bars

    @classmethod
    def get_ndx_daily_bars(cls, use_live: bool = True, force_refresh: bool = False) -> List[Tuple[str, float]]:
        """Fetches daily ^NDX closing history since 1985-10-01 (60s TTL unless force_refresh=True)."""
        global _NDX_OFFLINE_CACHE
        if not use_live:
            if not _NDX_OFFLINE_CACHE:
                _NDX_OFFLINE_CACHE = cls.generate_deterministic_ndx_history()
            return list(_NDX_OFFLINE_CACHE)

        now = time.time()
        if not force_refresh:
            with _ENGINE_LOCK:
                if _NDX_LIVE_CACHE["bars"] and (now - _NDX_LIVE_CACHE["timestamp"]) < _LIVE_BARS_TTL_SECONDS:
                    return list(_NDX_LIVE_CACHE["bars"])

        chart = cls._fetch_yahoo_chart_json(
            "^NDX",
            f"period1=496972800&period2={int(now)}&interval=1d",
            timeout=5.0,
            force_refresh=force_refresh,
        )
        if chart:
            ts_list = chart.get("timestamp", [])
            closes = chart.get("indicators", {}).get("quote", [{}])[0].get("close", [])
            bars = [
                (datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d"), round(float(c), 2))
                for t, c in zip(ts_list, closes)
                if c is not None and float(c) > 0
            ]
            if len(bars) >= 300:
                with _ENGINE_LOCK:
                    _NDX_LIVE_CACHE["timestamp"] = now
                    _NDX_LIVE_CACHE["bars"] = bars
                    _NDX_LIVE_CACHE["is_live_source"] = True
                return list(bars)

        if not _NDX_OFFLINE_CACHE:
            _NDX_OFFLINE_CACHE = cls.generate_deterministic_ndx_history()
        with _ENGINE_LOCK:
            _NDX_LIVE_CACHE["is_live_source"] = False
        return list(_NDX_OFFLINE_CACHE)

    # ------------------------------------------------------------------
    # Technical Indicators & Single-Source-of-Truth S1-S7 Signal Rules
    # ------------------------------------------------------------------

    @staticmethod
    def _compute_wilder_rsi(closes: List[float], period: int = 10) -> float:
        """Computes Wilder's smoothed RSI (0-100) using exponential smoothing matching trading terminals."""
        n = len(closes)
        if n <= period:
            return 50.0
        window = closes[-min(n, period * 4 + 1):]
        deltas = [window[i] - window[i - 1] for i in range(1, len(window))]
        if len(deltas) < period:
            return 50.0

        avg_gain = sum(max(d, 0.0) for d in deltas[:period]) / float(period)
        avg_loss = sum(max(-d, 0.0) for d in deltas[:period]) / float(period)
        for d in deltas[period:]:
            avg_gain = ((avg_gain * (period - 1)) + max(d, 0.0)) / float(period)
            avg_loss = ((avg_loss * (period - 1)) + max(-d, 0.0)) / float(period)

        if avg_loss <= 1e-9:
            return 100.0 if avg_gain > 0 else 50.0
        rs = avg_gain / avg_loss
        return round(100.0 - (100.0 / (1.0 + rs)), 2)

    @staticmethod
    def _compute_wilder_rsi_series(closes: List[float], period: int) -> List[float]:
        """Precomputes O(N) Wilder RSI series so 40-year backtests share exact Wilder smoothing."""
        n = len(closes)
        out = [50.0] * n
        if n <= period:
            return out

        gains = [max(0.0, closes[i] - closes[i - 1]) for i in range(1, n)]
        losses = [max(0.0, closes[i - 1] - closes[i]) for i in range(1, n)]
        avg_gain = sum(gains[:period]) / float(period)
        avg_loss = sum(losses[:period]) / float(period)

        def _to_rsi(g: float, l: float) -> float:
            if l <= 1e-9:
                return 100.0 if g > 0 else 50.0
            return 100.0 - (100.0 / (1.0 + g / l))

        out[period] = _to_rsi(avg_gain, avg_loss)
        for idx in range(period + 1, n):
            avg_gain = ((avg_gain * (period - 1)) + gains[idx - 1]) / float(period)
            avg_loss = ((avg_loss * (period - 1)) + losses[idx - 1]) / float(period)
            out[idx] = _to_rsi(avg_gain, avg_loss)
        return out

    @staticmethod
    def _compute_ema_series(closes: List[float], period: int = 10) -> List[float]:
        """Precomputes O(N) Exponential Moving Average series (seeded at bar 0)."""
        n = len(closes)
        if n == 0:
            return []
        k = 2.0 / float(max(1, period) + 1)
        out = [float(closes[0])] * n
        for idx in range(1, n):
            out[idx] = float(closes[idx]) * k + out[idx - 1] * (1.0 - k)
        return out

    @staticmethod
    def _compute_rvol_series(closes: List[float], period: int = 10) -> List[float]:
        """Precomputes annualized N-day realized volatility (%) from simple daily returns."""
        n = len(closes)
        out = [0.0] * n
        if n <= period:
            return out
        rets = [0.0] * n
        for idx in range(1, n):
            prev = float(closes[idx - 1])
            rets[idx] = ((float(closes[idx]) / prev) - 1.0) if prev > 0.0 else 0.0
        for idx in range(period, n):
            win = rets[idx - period + 1 : idx + 1]
            mu = sum(win) / float(period)
            var = sum((r - mu) ** 2 for r in win) / float(period)
            out[idx] = math.sqrt(max(0.0, var)) * math.sqrt(252.0) * 100.0
        return out

    @classmethod
    def compute_index_features(
        cls,
        closes: List[float],
        live_price: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Computes today's trend, moving-average extension, velocity, Bollinger Z, Wilder RSI, EMA_10, and RVol_10."""
        series = list(closes) if closes else [20850.0] * 260
        if live_price is not None and float(live_price) > 0:
            series[-1] = float(live_price)

        n = len(series)
        curr = float(series[-1])
        w20, w50, w250 = min(20, n), min(50, n), min(250, n)

        sma_20 = sum(series[-w20:]) / float(w20)
        sma_50 = sum(series[-w50:]) / float(w50)
        sma_250 = sum(series[-w250:]) / float(w250)
        ema_10_series = cls._compute_ema_series(series, 10)
        ema_10 = float(ema_10_series[-1]) if ema_10_series else curr
        rvol_10_series = cls._compute_rvol_series(series, 10)
        rvol_10 = float(rvol_10_series[-1]) if rvol_10_series else 0.0

        ext_50_pct = ((curr / sma_50) - 1.0) * 100.0 if sma_50 > 0 else 0.0
        ext_250_pct = ((curr / sma_250) - 1.0) * 100.0 if sma_250 > 0 else 0.0

        roc_1 = ((curr / series[-min(2, n)]) - 1.0) * 100.0 if n >= 2 else 0.0
        roc_5 = ((curr / series[-min(6, n)]) - 1.0) * 100.0 if n >= 6 else 0.0
        roc_10 = ((curr / series[-min(11, n)]) - 1.0) * 100.0 if n >= 11 else 0.0
        roc_20 = ((curr / series[-min(21, n)]) - 1.0) * 100.0 if n >= 21 else 0.0
        roc_5_prev = ((series[-min(6, n)] / series[-min(11, n)]) - 1.0) * 100.0 if n >= 11 else roc_5
        d_roc_5 = roc_5 - roc_5_prev

        std_20 = math.sqrt(max(1e-9, sum((x - sma_20) ** 2 for x in series[-w20:]) / float(w20)))
        z_bb_20 = (curr - sma_20) / std_20

        if n >= 2:
            prev_series = series[:-1]
            w250_prev = min(250, len(prev_series))
            prev_sma_250 = sum(prev_series[-w250_prev:]) / float(w250_prev)
            prev_above_250 = bool(prev_series[-1] > prev_sma_250)
        else:
            prev_above_250 = True

        prev_close = float(series[-2]) if n >= 2 else curr
        day_change_pts = curr - prev_close

        if n >= 6:
            prev5_series = series[:-5]
            w50_prev5 = min(50, len(prev5_series))
            sma_50_5d_ago = sum(prev5_series[-w50_prev5:]) / float(w50_prev5)
            sma_50_slope_5d_pct = ((sma_50 / sma_50_5d_ago) - 1.0) * 100.0 if sma_50_5d_ago > 0 else 0.0
        else:
            sma_50_slope_5d_pct = 0.0

        high_250d = max(series[-w250:]) if w250 > 0 else curr
        drawdown_250d_pct = ((curr / high_250d) - 1.0) * 100.0 if high_250d > 0 else 0.0
        cross_info = cls.classify_trend_cross({
            "current_close": curr,
            "sma_20": sma_20,
            "sma_50": sma_50,
            "sma_250": sma_250,
            "sma_50_slope_5d_pct": sma_50_slope_5d_pct,
        })

        return {
            "current_close": round(curr, 2),
            "previous_close": round(prev_close, 2),
            "day_change_pts": round(day_change_pts, 2),
            "ema_10": round(ema_10, 2),
            "sma_20": round(sma_20, 2),
            "sma_50": round(sma_50, 2),
            "sma_250": round(sma_250, 2),
            "sma_50_slope_5d_pct": round(sma_50_slope_5d_pct, 2),
            "high_250d": round(high_250d, 2),
            "drawdown_250d_pct": round(drawdown_250d_pct, 2),
            "is_fast_death_cross": cross_info["is_fast_death_cross"],
            "trend_cross_state": cross_info["state"],
            "trend_cross_label_en": cross_info["label_en"],
            "trend_cross_label_zh": cross_info["label_zh"],
            "ext_50_pct": round(ext_50_pct, 2),
            "ext_250_pct": round(ext_250_pct, 2),
            "roc_1_pct": round(roc_1, 2),
            "roc_5_pct": round(roc_5, 2),
            "roc_10_pct": round(roc_10, 2),
            "roc_20_pct": round(roc_20, 2),
            "d_roc_5_pct": round(d_roc_5, 2),
            "z_bb_20": round(z_bb_20, 2),
            "rsi_5": cls._compute_wilder_rsi(series, 5),
            "rsi_10": cls._compute_wilder_rsi(series, 10),
            "rvol_10_pct": round(rvol_10, 2),
            "prev_above_250": prev_above_250,
            "is_above_250d": bool(curr > sma_250),
            "is_above_50d": bool(curr > sma_50),
            "is_above_20d": bool(curr > sma_20),
            "is_above_ema_10": bool(curr > ema_10),
        }

    @staticmethod
    def classify_trend_cross(features: Dict[str, Any]) -> Dict[str, Any]:
        """Distinguishes intact Golden Cross from lagging Late-Bull Breakdown (50D > 250D while Price & 20D < 250D)."""
        curr = float(features.get("current_close") or 0.0)
        sma_20 = float(features.get("sma_20") or curr)
        sma_50 = float(features.get("sma_50") or curr)
        sma_250 = float(features.get("sma_250") or curr)
        sma_50_slope = float(features.get("sma_50_slope_5d_pct") or 0.0)
        is_fast_death_cross = bool(sma_20 <= sma_250)

        if sma_50 > sma_250:
            if curr > sma_250:
                return {
                    "state": "GOLDEN_INTACT",
                    "is_golden_cross": True,
                    "is_fast_death_cross": is_fast_death_cross,
                    "label_en": "Golden Cross Intact (50D > 250D · Price > 250D)",
                    "label_zh": "宏观金叉完好 (50日 > 250日 · 站稳年线)",
                }
            if is_fast_death_cross or sma_50_slope < 0.0:
                return {
                    "state": "LATE_BULL_BREAKDOWN",
                    "is_golden_cross": True,
                    "is_fast_death_cross": is_fast_death_cross,
                    "label_en": "Late-Bull Breakdown (50D > 250D Lagging · Price & 20D < 250D)",
                    "label_zh": "牛末破位警戒 (50日滞后金叉 · 现价与20日均线跌破年线)",
                }
            return {
                "state": "GOLDEN_SHAKEOUT",
                "is_golden_cross": True,
                "is_fast_death_cross": is_fast_death_cross,
                "label_en": "Golden-Cross Shakeout (50D > 250D · Dip Below 250D)",
                "label_zh": "金叉深蹲回踩 (50日 > 250日 · 短线回踩年线下方)",
            }

        if curr > sma_50:
            return {
                "state": "EARLY_RECOVERY",
                "is_golden_cross": False,
                "is_fast_death_cross": is_fast_death_cross,
                "label_en": "Early Recovery (Death Cross Lagging · Reclaimed 50D)",
                "label_zh": "底部右侧修复 (50日滞后死叉 · 已收复50日线)",
            }
        return {
            "state": "DEATH_CROSS",
            "is_golden_cross": False,
            "is_fast_death_cross": is_fast_death_cross,
            "label_en": "Confirmed Death Cross (50D <= 250D)",
            "label_zh": "确认宏观死叉 (50日 <= 250日)",
        }

    @staticmethod
    def _score_sub_strategies(
        features: Dict[str, Any],
        mode: str,
        vol_throttle_mode: str = "OFF",
        event_guardrail_enabled: bool = True,
        vol_scale_target: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Single source of truth for S1-S7 sub-strategy scoring and 10%-step weight quantization.
        Shared identically between live 15:50 EST evaluation and historical backtesting.
        """
        c = float(features["current_close"])
        sma_20 = float(features["sma_20"])
        sma_50 = float(features["sma_50"])
        sma_250 = float(features["sma_250"])
        ext_50 = float(features["ext_50_pct"])
        ext_250 = float(features["ext_250_pct"])
        roc_1 = float(features["roc_1_pct"])
        roc_5 = float(features["roc_5_pct"])
        roc_10 = float(features["roc_10_pct"])
        roc_20 = float(features["roc_20_pct"])
        d_roc_5 = float(features["d_roc_5_pct"])
        z_bb_20 = float(features["z_bb_20"])
        rsi_5 = float(features["rsi_5"])
        rsi_10 = float(features["rsi_10"])
        ema_10 = float(features.get("ema_10", sma_20))
        # Fail closed above the 52% crash-vol ceiling if a legacy caller omits rvol_10_pct
        rvol_10_pct = float(features.get("rvol_10_pct", 99.0))

        is_golden_cross = bool(sma_50 > sma_250)

        # S1: Core trend-following floor (+70% in clean bull, +30% in controlled pullback or early recovery)
        s1_weight = 0.0
        if c > sma_250 and c > sma_50:
            s1_weight, s1_state = 70.0, "ACTIVE"
        elif (c > sma_250 and c <= sma_50) or (c <= sma_250 and c > sma_50 and roc_10 > 0.0):
            s1_weight, s1_state = 30.0, "ACTIVE"
        else:
            s1_state = "STANDBY"

        # S2: Momentum turbo (+30% when trend + short-term velocity agree)
        if (c > sma_50 and c > sma_20 and roc_10 >= 1.5 and d_roc_5 >= -0.5) or (c <= sma_250 and c > sma_50 and c > sma_20 and roc_10 > 0.0):
            s2_weight, s2_state = 30.0, "ACTIVE"
        else:
            s2_weight, s2_state = 0.0, "STANDBY"

        # S3: Bull-Market Pullback (+30% above 250D) & Golden-Cross 250D Shakeout Rebound (+40% when 50D > 250D, dROC_5 > 0, and RSI_10 < 45 or Ext_50 <= -6% with RSI_10 < 48)
        if c > sma_250 and c <= sma_50 and (rsi_10 < 40.0 or roc_5 <= -3.5):
            s3_weight, s3_state = 30.0, "ACTIVE"
        elif is_golden_cross and c <= sma_250 and (rsi_10 < 45.0 or (ext_50 <= -6.0 and rsi_10 < 48.0)) and d_roc_5 > 0.0:
            s3_weight, s3_state = 40.0, "ACTIVE"
        else:
            s3_weight, s3_state = 0.0, "STANDBY"

        # S4: Right-side 20D reclaim (+30%), extreme panic capitulation V-bounce (+50%),
        # or Golden-Cross Vol-Gated Rebound Bridge (+30% EMA_10 continuation / +40% 20D reclaim when RVol_10 <= 52%)
        is_panic_flush = bool(
            rsi_5 < 18.0 or (rsi_10 < 24.5 and roc_5 <= -7.0 and z_bb_20 <= -2.2)
        )
        is_vol_controlled = bool(rvol_10_pct <= 52.0)
        s4_bridge_tier: Optional[str] = None
        s4_vol_blocked = False

        if c > sma_250 and c <= sma_50 and c > sma_20 and roc_5 >= 1.0:
            s4_weight, s4_state = 30.0, "ACTIVE"
        elif c <= sma_250 and c <= sma_50 and is_panic_flush:
            s4_weight, s4_state = 50.0, "ACTIVE"
        elif is_golden_cross and c <= sma_250 and c <= sma_50 and s3_weight == 0.0:
            meets_20d_bridge = bool(c > sma_20 and roc_5 > 0.0 and d_roc_5 > 0.0)
            meets_ema10_bridge = bool(c > ema_10 and roc_5 >= 2.0 and d_roc_5 > 0.0 and rsi_10 < 58.0)
            if meets_20d_bridge or meets_ema10_bridge:
                if is_vol_controlled:
                    if meets_20d_bridge:
                        s4_weight, s4_state, s4_bridge_tier = 40.0, "ACTIVE", "GC_20D_RECLAIM"
                    else:
                        s4_weight, s4_state, s4_bridge_tier = 30.0, "ACTIVE", "GC_EMA10_CONTINUATION"
                else:
                    s4_weight, s4_state, s4_vol_blocked = 0.0, "STANDBY", True
            else:
                s4_weight, s4_state = 0.0, "STANDBY"
        else:
            s4_weight, s4_state = 0.0, "STANDBY"

        raw_long_pct = min(100.0, s1_weight + s2_weight + s3_weight + s4_weight)

        # S5: Velocity deceleration trimmer protects parabolic gains before snapbacks
        s5_cap_pct: Optional[float] = None
        if c > sma_250 and c > sma_50:
            if (ext_50 > 10.0 or ext_250 > 22.0) and d_roc_5 < 0.0 and roc_5 < 0.0:
                s5_cap_pct = 30.0
            elif ext_50 > 7.0 and rsi_10 > 76.0 and d_roc_5 < 0.0:
                s5_cap_pct = 60.0

        if s5_cap_pct is not None and raw_long_pct > s5_cap_pct:
            target_long_pct, s5_state, s5_effect = s5_cap_pct, "ACTIVE_TRIM", f"Trimmed to {int(s5_cap_pct)}%"
        else:
            target_long_pct, s5_state, s5_effect = raw_long_pct, "STANDBY", "No Trim (Trend Healthy)"

        # S6/S7: Tactical bear shorts (only active in TOO_BUSY_DUAL during a confirmed Death Cross: sma_50 <= sma_250).
        # Over 40 years of ^NDX history, shorting below 250D while 50D > 250D (Golden Cross shakeout) has negative expectancy (46.4% win rate).
        s6_weight = 0.0
        s7_weight = 0.0
        if not is_golden_cross and c <= sma_250 and c <= sma_50 and not is_panic_flush:
            if c >= sma_20 and rsi_5 > 65.0 and d_roc_5 < 0.0:
                s6_weight = 40.0
            if (
                c < sma_20
                and roc_10 <= -1.5
                and d_roc_5 < 0.0
                and ext_50 >= -9.0
                and rsi_10 >= 35.0
                and rsi_5 >= 28.0
            ):
                s7_weight = 50.0 if (roc_20 <= -6.0 and ext_50 >= -7.5) else 30.0

        raw_short_pct = min(50.0, s6_weight + s7_weight)
        would_short_pct = round(raw_short_pct / 10.0) * 10.0 if raw_long_pct == 0.0 else 0.0
        target_short_pct = raw_short_pct if (mode == "TOO_BUSY_DUAL" and target_long_pct == 0.0) else 0.0

        # Quantize final allocations cleanly to 10% discrete steps for <$10K accounts
        target_long_pct = round(target_long_pct / 10.0) * 10.0
        target_short_pct = 0.0 if target_long_pct > 0.0 else round(target_short_pct / 10.0) * 10.0
        target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))

        # Extract ^VXN / ^VIX once for Below-50D implied-vol hardening and opt-in Vol Throttle
        vxn_raw = features.get("vxn_level")
        vix_raw = features.get("vix_level")
        vxn_level = round(float(vxn_raw), 2) if vxn_raw is not None else None
        vix_level = round(float(vix_raw), 2) if vix_raw is not None else None

        # Rules H1 & H2: Core Structural Hardening (250D Buffer + Below-50D Inverse-RVol_10 & Extreme IV Cap)
        # Exempts CORE_1X and extreme S4 panic-flush capitulation (G-747-01).
        pre_hardening_long_pct = float(target_long_pct)
        has_rvol_explicit = ("rvol_10_pct" in features and features["rvol_10_pct"] is not None)
        rv10_explicit: Optional[float] = float(features["rvol_10_pct"]) if has_rvol_explicit else None
        rvol_cap_pct: Optional[float] = None
        buffer_250d_triggered = False
        rvol_cap_triggered = False
        vxn_stress_cap_triggered = False

        if mode != "CORE_1X" and c <= sma_50 and not is_panic_flush:
            prev_above_250 = bool(features.get("prev_above_250", True))
            if c > sma_250 and ext_250 < TooBusyEngine.RECLAIM_250D_BUFFER_PCT and not prev_above_250:
                if target_long_pct > 30.0:
                    target_long_pct = 30.0
                    buffer_250d_triggered = True
            if rv10_explicit is not None and rv10_explicit >= TooBusyEngine.BELOW_50D_RVOL_TRIGGER_PCT:
                rvol_cap_pct = max(
                    20.0,
                    min(50.0, round((TooBusyEngine.BELOW_50D_VOL_TARGET_NUMERATOR / rv10_explicit) * 10.0) * 10.0),
                )
                if pre_hardening_long_pct > rvol_cap_pct:
                    rvol_cap_triggered = True
                if target_long_pct > rvol_cap_pct:
                    target_long_pct = rvol_cap_pct
            is_extreme_iv_stress = bool(
                (vxn_level is not None and vxn_level >= TooBusyEngine.BELOW_50D_EXTREME_VXN_CAP_THRESHOLD)
                or (vix_level is not None and vix_level >= TooBusyEngine.BELOW_50D_EXTREME_VIX_CAP_THRESHOLD)
            )
            if is_extreme_iv_stress and target_long_pct > TooBusyEngine.BELOW_50D_EXTREME_VOL_CAP_PCT:
                target_long_pct = TooBusyEngine.BELOW_50D_EXTREME_VOL_CAP_PCT
                vxn_stress_cap_triggered = True

        if buffer_250d_triggered or rvol_cap_triggered or vxn_stress_cap_triggered:
            target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))
        post_hardening_long_pct = float(target_long_pct)

        # Continuous Inverse-Vol Sizing (Vol18 target for active strategy profiles; exempts CORE_1X & panic flush)
        vol_scale_factor = 1.0
        vol_scale_triggered = False
        if vol_scale_target is not None and float(vol_scale_target) > 0 and mode != "CORE_1X" and not is_panic_flush:
            rv_eff = rv10_explicit if rv10_explicit is not None else 15.0
            vxn_eff = float(vxn_level) if vxn_level is not None else rv_eff
            eff_vol = max(vxn_eff, float(rv_eff), 12.0)
            vol_scale_factor = min(1.0, float(vol_scale_target) / eff_vol)
            if vol_scale_factor < 1.0 and target_long_pct > 0.0:
                scaled_long = round((target_long_pct * vol_scale_factor) / 10.0) * 10.0
                if scaled_long < target_long_pct:
                    target_long_pct = max(0.0, scaled_long)
                    target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))
                    vol_scale_triggered = True

        # Opt-in ^VXN / ^VIX Volatility-Regime Sizing Throttle (strictly OFF by default; leveraged tracks only)
        vol_mode = TooBusyEngine._normalize_vol_throttle_mode(vol_throttle_mode)
        cap_pct: Optional[float] = 60.0 if vol_mode == "CAP_60" else (50.0 if vol_mode == "CAP_50" else None)
        pre_throttle_long_pct = float(target_long_pct)
        vol_throttle_triggered = False
        vol_regime_high = bool(
            (vxn_level is not None and vxn_level >= TooBusyEngine.VOL_THROTTLE_VXN_THRESHOLD)
            or (vix_level is not None and vix_level >= TooBusyEngine.VOL_THROTTLE_VIX_THRESHOLD)
        )
        if cap_pct is not None and mode != "CORE_1X" and vol_regime_high and target_long_pct > cap_pct:
            target_long_pct = cap_pct
            target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))
            vol_throttle_triggered = True

        # Rule H3: Macro Binary-Event Overnight Cap (NFP / CPI / FOMC / Core PCE)
        next_events = list(features.get("next_session_high_risk_events") or [])
        pre_event_long_pct = float(target_long_pct)
        event_status = "CLEAR"
        event_triggered = False
        event_cap_pct: Optional[float] = None
        recommended_entry_window = "STANDARD_1550_ET"
        is_fragile_regime = bool(
            (c <= sma_50)
            or (rv10_explicit is not None and rv10_explicit >= 28.0)
            or (vxn_level is not None and vxn_level >= 25.0)
            or (vix_level is not None and vix_level >= 22.0)
        )
        if event_guardrail_enabled and next_events and mode != "CORE_1X":
            recommended_entry_window = "POST_EVENT_0945_ET"
            if is_fragile_regime and not is_panic_flush:
                event_status = "BINARY_EVENT_CAP_ACTIVE"
                event_triggered = True
                event_cap_pct = TooBusyEngine.EVENT_GUARDRAIL_FRAGILE_CAP_PCT
                if target_long_pct > event_cap_pct:
                    target_long_pct = event_cap_pct
                if target_short_pct > event_cap_pct:
                    target_short_pct = event_cap_pct
                target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))
            else:
                event_status = "EVENT_WATCH_ADVISORY"

        return {
            "s1_state": s1_state, "s1_weight": s1_weight,
            "s2_state": s2_state, "s2_weight": s2_weight,
            "s3_state": s3_state, "s3_weight": s3_weight,
            "s4_state": s4_state, "s4_weight": s4_weight,
            "s4_bridge_tier": s4_bridge_tier, "s4_vol_blocked": s4_vol_blocked,
            "s5_state": s5_state, "s5_cap_pct": s5_cap_pct, "s5_effect": s5_effect,
            "s6_weight": s6_weight, "s7_weight": s7_weight,
            "would_allocate_short_pct": would_short_pct,
            "target_long_pct": target_long_pct,
            "target_short_pct": target_short_pct,
            "target_cash_pct": target_cash_pct,
            "risk_hardening_triggered": bool(buffer_250d_triggered or rvol_cap_triggered or vxn_stress_cap_triggered),
            "buffer_250d_triggered": buffer_250d_triggered,
            "rvol_cap_triggered": rvol_cap_triggered,
            "vxn_stress_cap_triggered": vxn_stress_cap_triggered,
            "rvol_10_explicit": round(rv10_explicit, 2) if rv10_explicit is not None else None,
            "rvol_cap_pct": rvol_cap_pct,
            "pre_hardening_long_pct": pre_hardening_long_pct,
            "post_hardening_long_pct": post_hardening_long_pct,
            "vol_throttle_mode": vol_mode,
            "vol_throttle_vxn_level": vxn_level,
            "vol_throttle_vix_level": vix_level,
            "vol_throttle_cap_pct": cap_pct,
            "vol_throttle_triggered": vol_throttle_triggered,
            "pre_throttle_long_pct": pre_throttle_long_pct,
            "vol_scale_target": float(vol_scale_target) if vol_scale_target is not None else None,
            "vol_scale_factor": round(vol_scale_factor, 4),
            "vol_scale_triggered": vol_scale_triggered,
            "event_guardrail_enabled": bool(event_guardrail_enabled),
            "event_status": event_status,
            "event_triggered": event_triggered,
            "event_cap_pct": event_cap_pct,
            "pre_event_long_pct": pre_event_long_pct,
            "post_event_long_pct": target_long_pct,
            "recommended_entry_window": recommended_entry_window,
            "next_session_events": next_events,
        }

    @staticmethod
    def _classify_market_regime(features: Dict[str, Any], scores: Dict[str, Any]) -> Tuple[str, str, str]:
        """Returns (regime_code, regime_label_en, regime_label_zh) from trend averages & S4/S5 states."""
        c, sma_50, sma_250 = float(features["current_close"]), float(features["sma_50"]), float(features["sma_250"])

        if c > sma_250 and c > sma_50:
            if scores["s5_state"] == "ACTIVE_TRIM":
                return ("BULL_OVEREXTENDED_TRIM", "Bull Overextended (Velocity Trim to 30%–60%)", "牛市超涨减速（速率衰减降仓锁利至 30%–60%）")
            return ("PRIMARY_BULL_EXPANSION", "Primary Bull Expansion (Above 50D & 250D SMA)", "主升浪牛市趋势（站稳 50日 与 250日均线上方）")
        if c > sma_250 and c <= sma_50:
            return ("BULL_PULLBACK_ACCUMULATION", "Bull Pullback Zone (Above 250D SMA, Dip Below 50D)", "牛市回调蓄势区（250日均线上方，回踩50日均线低吸）")
        if c <= sma_250 and c > sma_50:
            return ("RECOVERY_PIVOT", "Early Recovery Pivot (Reclaimed 50D Below 250D SMA)", "底部右侧复苏拐点（250日下方率先收复50日均线）")
        if scores.get("s4_bridge_tier") is not None:
            w_int = int(scores["s4_weight"])
            return (
                "GOLDEN_CROSS_REBOUND_BRIDGE",
                f"Golden-Cross Right-Side Rebound Bridge (+{w_int}% Tactical Long, Vol Controlled)",
                f"牛市金叉右侧修复过渡（波动率受控，回补 +{w_int}% 仓位）",
            )
        if scores["s4_weight"] > 0:
            return ("CAPITULATION_FLUSH_BOUNCE", "Extreme Oversold Flush Bounce (RSI Capitulation)", "极度超卖恐慌急跌反弹（RSI 极值博弈右侧反抽）")
        if scores["s3_weight"] > 0:
            return ("GOLDEN_CROSS_SHAKEOUT_REBOUND", "Golden-Cross 250D Shakeout Rebound (+40% Tactical Long)", "牛市金叉深蹲企稳反弹（50日>250日均线，动量转正右侧回补 +40%）")
        return ("BEAR_CASH_SHIELD", "Bear Market T-Bill Cash Shield (Below 50D & 250D SMA)", "熊市国债现金护盾期（跌破 50日与250日均线，100% 避险生息）")

    @classmethod
    def evaluate_from_features(
        cls,
        features: Dict[str, Any],
        strategy_mode: str = "TOO_BUSY_LONG_ONLY",
        market: str = "US",
        lang: str = "en",
        vol_throttle_mode: str = "OFF",
        event_guardrail_enabled: bool = True,
        profit_lock_mode: str = "OFF",
        profit_lock_state: Optional[Dict[str, Any]] = None,
        strategy_profile: Optional[str] = None,
        gold_trend_state: Optional[Dict[str, Any]] = None,
        vol_scale_target: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Evaluates S1-S7 rules + risk hardening, macro guardrails, profit-lock & risk telemetry."""
        if "trend_cross_state" not in features:
            cross_info = cls.classify_trend_cross(features)
            features = dict(features)
            features["is_fast_death_cross"] = cross_info["is_fast_death_cross"]
            features["trend_cross_state"] = cross_info["state"]
            features["trend_cross_label_en"] = cross_info["label_en"]
            features["trend_cross_label_zh"] = cross_info["label_zh"]
        profile_cfg = cls.resolve_strategy_profile(strategy_profile)
        mode = cls._normalize_mode(strategy_mode)
        vol_mode = cls._normalize_vol_throttle_mode(vol_throttle_mode)
        pl_mode = cls._normalize_profit_lock_mode(profit_lock_mode)
        vehicles = cls.get_vehicle_map(mode, market, strategy_profile=strategy_profile)
        mode = str(vehicles.get("effective_strategy_mode") or mode)
        eff_vol_scale = profile_cfg.get("vol_scale_target") if (vol_scale_target is None and profile_cfg is not None) else vol_scale_target
        scores = cls._score_sub_strategies(
            features,
            mode,
            vol_throttle_mode=vol_mode,
            event_guardrail_enabled=event_guardrail_enabled,
            vol_scale_target=eff_vol_scale,
        )
        pl_st = profit_lock_state or {}
        eff_lev = float(pl_st.get("leverage") or vehicles.get("leverage", 3.0))
        post_pl_long, profit_lock_info = cls._apply_profit_lock(
            scores["target_long_pct"],
            profit_lock_mode=pl_mode,
            leverage=eff_lev,
            current_gain_pct=pl_st.get("current_gain_pct"),
            peak_gain_pct=pl_st.get("peak_gain_pct"),
            t1_hit=bool(pl_st.get("t1_hit", False)),
            t2_hit=bool(pl_st.get("t2_hit", False)),
            entry_date=pl_st.get("entry_date"),
            anchor_source=str(pl_st.get("anchor_source") or ("REGIME_ENTRY" if pl_st.get("current_gain_pct") is not None else "NONE")),
            long_etf=vehicles["long_etf"],
            cash_etf=vehicles["cash_etf"],
        )
        if pl_mode != "OFF" and post_pl_long != scores["target_long_pct"]:
            scores["target_long_pct"] = post_pl_long
            scores["target_cash_pct"] = max(0.0, round(100.0 - post_pl_long - scores["target_short_pct"], 1))

        target_gold_pct = 0.0
        gold_sleeve: Optional[Dict[str, Any]] = None
        if profile_cfg is not None:
            gold_cap = float(profile_cfg.get("gold_idle_cap_pct") or 0.0)
            g_state = gold_trend_state or cls.fetch_gold_trend_state(market=market, use_live=False)
            gold_on = bool(g_state.get("trend_on", True))
            idle_cash = max(0.0, 100.0 - float(scores["target_long_pct"]) - float(scores["target_short_pct"]))
            target_gold_pct = round(min(idle_cash, gold_cap) if (gold_on and gold_cap > 0.0) else 0.0, 1)
            scores["target_cash_pct"] = max(
                0.0,
                round(100.0 - float(scores["target_long_pct"]) - float(scores["target_short_pct"]) - target_gold_pct, 1),
            )
            gold_sym = str(vehicles.get("gold_etf") or g_state.get("symbol") or "GLD")
            gold_sleeve = {
                "symbol": gold_sym,
                "reference_symbol": g_state.get("reference_symbol", "GLD"),
                "trend_on": gold_on,
                "target_gold_pct": target_gold_pct,
                "idle_cap_pct": gold_cap,
                "price": g_state.get("price"),
                "sma_20": g_state.get("sma_20"),
                "sma_100": g_state.get("sma_100"),
                "source": g_state.get("source", "OFFLINE_DETERMINISTIC"),
                "note_en": (
                    f"Trend-Gated Gold ON (GLD Close > 100D SMA & 20D > 100D): allocating {target_gold_pct:.0f}% idle cash into {gold_sym} (cap {gold_cap:.0f}%)."
                    if gold_on
                    else f"Trend-Gated Gold OFF (GLD below 100D SMA): 0% {gold_sym}; parking idle reserves in {vehicles['cash_etf']}."
                ),
                "note_zh": (
                    f"黄金趋势门控开启（GLD 站稳100日均线且20日>100日）：闲置现金配置 {target_gold_pct:.0f}% {gold_sym}（上限 {gold_cap:.0f}%）。"
                    if gold_on
                    else f"黄金趋势门控关闭（GLD 跌破100日均线）：{gold_sym} 清零，全部退回 {vehicles['cash_etf']} 收息。"
                ),
            }
        regime_code, label_en, label_zh = cls._classify_market_regime(features, scores)

        vxn_lvl = scores["vol_throttle_vxn_level"]
        vix_lvl = scores["vol_throttle_vix_level"]
        cap_pct = scores["vol_throttle_cap_pct"]
        is_trig = bool(scores["vol_throttle_triggered"])
        pre_l = scores["pre_throttle_long_pct"]
        post_l = scores["target_long_pct"]
        trigger_parts = []
        if vxn_lvl is not None and vxn_lvl >= cls.VOL_THROTTLE_VXN_THRESHOLD:
            trigger_parts.append(f"^VXN {vxn_lvl:.1f} >= {cls.VOL_THROTTLE_VXN_THRESHOLD:.0f}")
        if vix_lvl is not None and vix_lvl >= cls.VOL_THROTTLE_VIX_THRESHOLD:
            trigger_parts.append(f"^VIX {vix_lvl:.1f} >= {cls.VOL_THROTTLE_VIX_THRESHOLD:.0f}")
        sensor_txt = " & ".join(trigger_parts) if trigger_parts else "Volatility Regime"
        if vol_mode == "OFF":
            note_en = "Volatility-Regime Throttle is OFF (standard S1–S7 rules active)."
            note_zh = "高波动态限仓已关闭 (当前按标准 S1–S7 规则执行)。"
        elif is_trig and cap_pct is not None:
            gold_msg_en = f"{int(target_gold_pct)}% {vehicles.get('gold_etf', 'GLD')} + " if target_gold_pct > 0 else ""
            gold_msg_zh = f"{int(target_gold_pct)}% {vehicles.get('gold_etf', 'GLD')} + " if target_gold_pct > 0 else ""
            note_en = (
                f"Volatility Throttle active ({sensor_txt}): capped {vehicles['long_etf']} weight from "
                f"{int(pre_l)}% to {int(post_l)}% (freed reserve → {gold_msg_en}{int(scores['target_cash_pct'])}% {vehicles['cash_etf']})."
            )
            note_zh = (
                f"高波动态限仓触发 ({sensor_txt})：{vehicles['long_etf']} 目标权重由 "
                f"{int(pre_l)}% 约束至 {int(post_l)}%（腾出资金 → {gold_msg_zh}{int(scores['target_cash_pct'])}% {vehicles['cash_etf']}）。"
            )
        elif mode == "CORE_1X":
            note_en = f"Volatility Throttle ({vol_mode}) applies to 2x/3x leveraged sleeves; 1x Core spot ETF remains unthrottled."
            note_zh = f"高波动态限仓 ({vol_mode}) 仅作用于 2x/3x 杠杆主引擎，1x 现货核心不触发限仓。"
        else:
            note_en = (
                f"Volatility Throttle ({vol_mode}) on standby: caps {vehicles['long_etf']} <= {int(cap_pct or 60)}% "
                f"if ^VXN >= {cls.VOL_THROTTLE_VXN_THRESHOLD:.0f} or ^VIX >= {cls.VOL_THROTTLE_VIX_THRESHOLD:.0f}."
            )
            note_zh = (
                f"高波动态限仓 ({vol_mode}) 待命：当 ^VXN >= {cls.VOL_THROTTLE_VXN_THRESHOLD:.0f} 或 ^VIX >= "
                f"{cls.VOL_THROTTLE_VIX_THRESHOLD:.0f} 时，将 {vehicles['long_etf']} 仓位上限锁定为 {int(cap_pct or 60)}%。"
            )
        vol_throttle_info = {
            "mode": vol_mode,
            "vxn_level": vxn_lvl,
            "vix_level": vix_lvl,
            "vxn_threshold": cls.VOL_THROTTLE_VXN_THRESHOLD,
            "vix_threshold": cls.VOL_THROTTLE_VIX_THRESHOLD,
            "cap_pct": cap_pct,
            "is_triggered": is_trig,
            "pre_throttle_long_pct": pre_l,
            "post_throttle_long_pct": post_l,
            "note_en": note_en,
            "note_zh": note_zh,
        }

        h_buf = bool(scores["buffer_250d_triggered"])
        h_rvol = bool(scores["rvol_cap_triggered"])
        h_vxn_stress = bool(scores.get("vxn_stress_cap_triggered"))
        h_trig = bool(scores["risk_hardening_triggered"])
        h_pre = scores["pre_hardening_long_pct"]
        h_post = scores["post_hardening_long_pct"]
        h_rv10 = scores["rvol_10_explicit"]
        h_reasons_en, h_reasons_zh = [], []
        if h_buf:
            h_reasons_en.append(f"250D reclaim unconfirmed (< +{cls.RECLAIM_250D_BUFFER_PCT:.2f}% / 1d probe)")
            h_reasons_zh.append(f"250日线首日微幅突破尚待确认 (< +{cls.RECLAIM_250D_BUFFER_PCT:.2f}%)")
        if h_rvol and h_rv10 is not None:
            h_reasons_en.append(f"Below-50D RVol_10 {h_rv10:.1f}% >= 30% (inverse-vol cap {int(scores['rvol_cap_pct'] or 30)}%)")
            h_reasons_zh.append(f"50日均线下 10日波动率达 {h_rv10:.1f}% >= 30% (反比限仓 {int(scores['rvol_cap_pct'] or 30)}%)")
        if h_vxn_stress:
            h_reasons_en.append(f"Below-50D Extreme IV Stress (^VXN {vxn_lvl or '--'} / ^VIX {vix_lvl or '--'} -> cap <= {int(cls.BELOW_50D_EXTREME_VOL_CAP_PCT)}%)")
            h_reasons_zh.append(f"50日线下极端隐含波动率高压 (^VXN {vxn_lvl or '--'} / ^VIX {vix_lvl or '--'} -> 上限 <= {int(cls.BELOW_50D_EXTREME_VOL_CAP_PCT)}%)")
        if h_trig:
            rh_note_en = (
                f"Risk Hardening active ({' & '.join(h_reasons_en)}): capped {vehicles['long_etf']} from "
                f"{int(h_pre)}% to {int(h_post)}%."
            )
            rh_note_zh = (
                f"风控加固触发 ({' 且 '.join(h_reasons_zh)})：{vehicles['long_etf']} 权重由 "
                f"{int(h_pre)}% 收紧至 {int(h_post)}%."
            )
        else:
            rh_note_en = "Structural trend & realized-vol hardeners clear (no below-50D probe cap applied)."
            rh_note_zh = "均线确认与实际波动率风控通过，无额外降仓约束。"
        risk_hardening_info = {
            "is_triggered": h_trig,
            "buffer_250d_triggered": h_buf,
            "rvol_cap_triggered": h_rvol,
            "vxn_stress_cap_triggered": h_vxn_stress,
            "rvol_10_pct": h_rv10,
            "rvol_cap_pct": scores["rvol_cap_pct"],
            "pre_hardening_long_pct": h_pre,
            "post_hardening_long_pct": h_post,
            "note_en": rh_note_en,
            "note_zh": rh_note_zh,
        }

        ev_list = scores["next_session_events"]
        ev_names = ", ".join(f"{e.get('title')} ({e.get('time_et', '08:30')} ET)" for e in ev_list[:2])
        ev_date = features.get("next_session_date_et") or (ev_list[0].get("date_et") if ev_list else None)
        cal_source = str(features.get("calendar_source") or "DETERMINISTIC_OFFLINE")
        cal_verified = bool(features["calendar_verified"]) if "calendar_verified" in features else (cal_source not in ("UNAVAILABLE", "STATIC_FALLBACK"))
        ev_status_out = scores["event_status"]

        if scores["event_triggered"]:
            src_hint_en = " [Static Tier-1 Schedule Fallback — Live Feed Offline]" if not cal_verified else ""
            src_hint_zh = " [内置一级日程兜底 — 实时日历暂离线]" if not cal_verified else ""
            ev_note_en = (
                f"BINARY MACRO EVENT CAP ({ev_date or 'Next Session'}: {ev_names}): Fragile setup (<50D SMA / elevated vol) — "
                f"capped {vehicles['long_etf']} overnight at {int(scores['post_event_long_pct'])}% (from {int(scores['pre_event_long_pct'])}%). "
                f"Hold/trim at 15:50 ET; wait for 09:45–10:00 ET post-print confirmation before sizing up.{src_hint_en}"
            )
            ev_note_zh = (
                f"宏观重磅数据过夜限仓 ({ev_date or '下一交易日'}: {ev_names})：当前处于 50日线下/高波脆弱期，"
                f"{vehicles['long_etf']} 过夜仓位硬封顶 {int(scores['post_event_long_pct'])}%（原 {int(scores['pre_event_long_pct'])}%）。"
                f"15:50 ET 保守轻仓过夜，待明日 09:45–10:00 ET 数据公布企稳后再评估加仓。{src_hint_zh}"
            )
        elif ev_status_out == "EVENT_WATCH_ADVISORY":
            ev_note_en = (
                f"Tier-1 Macro Event Watch ({ev_date or 'Next Session'}: {ev_names}): Primary bull trend intact above 50D SMA; "
                f"hold core exposure, defer new cash additions until 09:45 ET post-print."
            )
            ev_note_zh = (
                f"宏观事件提示 ({ev_date or '下一交易日'}: {ev_names})：当前主趋势站稳 50日线且波动平稳，原仓位延续，新资金建议 09:45 ET 后介入。"
            )
        elif not event_guardrail_enabled:
            ev_note_en = "Macro Binary-Event Guardrail is manually disabled."
            ev_note_zh = "宏观事件过夜保护已手动关闭。"
        elif (not cal_verified) or cal_source == "UNAVAILABLE":
            ev_status_out = "UNVERIFIED_CALENDAR"
            ev_note_en = (
                "Live ForexFactory economic calendar is unavailable/unverified (checking static Tier-1 FOMC/CPI/NFP schedule only). "
                "Verify tomorrow's secondary macro releases & Fed speakers manually before sizing overnight risk."
            )
            ev_note_zh = (
                "实时财经日历源暂不可用（仅启用内置 FOMC/CPI/非农一级静态日程兜底）：请人工二次核对明日美联储官员讲话或次级经济数据后再决定隔夜仓位。"
            )
        else:
            ev_note_en = "No Tier-1 USD binary macro releases (NFP/CPI/FOMC/PCE) scheduled next session."
            ev_note_zh = "下一交易日无美国一级重磅数据 (非农/CPI/议息/PCE) 隔夜风险。"
        event_guardrail_info = {
            "enabled": bool(event_guardrail_enabled),
            "status": ev_status_out,
            "is_triggered": bool(scores["event_triggered"]),
            "calendar_source": cal_source,
            "calendar_verified": bool(cal_verified),
            "target_date_et": ev_date,
            "events": ev_list,
            "cap_pct": scores["event_cap_pct"],
            "pre_event_long_pct": scores["pre_event_long_pct"],
            "post_event_long_pct": scores["post_event_long_pct"],
            "recommended_entry_window": scores["recommended_entry_window"],
            "note_en": ev_note_en,
            "note_zh": ev_note_zh,
        }
        daily_risk_warning_info = cls._compute_daily_risk_warning(
            target_long_pct=scores["target_long_pct"],
            rvol_10_pct=features.get("rvol_10_pct"),
            leverage=float(vehicles.get("leverage", 3.0)),
            total_equity=None,
            long_etf=vehicles["long_etf"],
        )
        mental_reset_info = cls._compute_mental_reset_guard(features)

        return {
            "strategy_profile": profile_cfg["id"] if profile_cfg is not None else None,
            "strategy_profile_label_en": profile_cfg["label_en"] if profile_cfg is not None else None,
            "strategy_profile_label_zh": profile_cfg["label_zh"] if profile_cfg is not None else None,
            "strategy_mode": mode,
            "market": market.upper(),
            "regime_code": regime_code,
            "regime_label": label_zh if lang == "zh" else label_en,
            "regime_label_en": label_en,
            "regime_label_zh": label_zh,
            "target_long_pct": scores["target_long_pct"],
            "target_short_pct": scores["target_short_pct"],
            "target_gold_pct": target_gold_pct,
            "target_cash_pct": scores["target_cash_pct"],
            "gold_sleeve": gold_sleeve,
            "would_allocate_short_pct": scores["would_allocate_short_pct"],
            "risk_hardening": risk_hardening_info,
            "event_guardrail": event_guardrail_info,
            "vol_throttle": vol_throttle_info,
            "profit_lock": profit_lock_info,
            "daily_risk_warning": daily_risk_warning_info,
            "mental_reset": mental_reset_info,
            "vehicles": vehicles,
            "features": features,
            "sub_strategies": build_sub_strategy_cards(features, scores, vehicles, mode),
            "execution_window_est": "15:50 - 16:00 EST (Last 10 Minutes Before Market Close)",
            "pdt_exemption_note_en": "100% PDT-Exempt: Orders placed once daily at 15:50 EST are held overnight (0 intraday round-trips).",
            "pdt_exemption_note_zh": "100% 豁免 $25K PDT 日内交易限制：每日仅在收盘前10分钟 (15:50 EST) 调仓一次并隔夜持有（0 次日内回转）。",
        }

    # ------------------------------------------------------------------
    # Public Facades for Guides, Cross-Border Barbell, and Live Evaluation
    # ------------------------------------------------------------------

    @classmethod
    def get_equivalent_etf_matrix(cls) -> Dict[str, Any]:
        """Returns 5 global ETF execution families plus US vs. Canada structural constraints."""
        return build_equivalent_etf_matrix()

    @classmethod
    def build_beginner_decision_guide(
        cls,
        regime: Dict[str, Any],
        is_live_intraday: bool = False,
        latest_bar_date: str = "",
        market_news: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Builds plain-English recommendation tracks, timeline explainer, action verdict, proposal rationale, and 4 key signals."""
        return build_guide_payload(regime, market_news=market_news)

    @classmethod
    def _merge_today_intraday_bar(
        cls,
        bars: List[Tuple[str, float]],
        live_ndx: float,
        ny_now: datetime.datetime,
        is_live_source: bool,
    ) -> Tuple[List[float], str]:
        """Ensures today's live intraday ^NDX quote replaces or appends today's observation cleanly."""
        closes = [b[1] for b in bars]
        today_est = ny_now.strftime("%Y-%m-%d")
        latest_bar_date = bars[-1][0] if bars else today_est

        is_trading_day = ny_now.weekday() < 5
        after_open = (ny_now.hour > 9) or (ny_now.hour == 9 and ny_now.minute >= 30)
        if is_live_source and is_trading_day and after_open and live_ndx > 0 and bars:
            if bars[-1][0] == today_est:
                closes[-1] = float(live_ndx)
                latest_bar_date = today_est
            elif bars[-1][0] < today_est:
                closes.append(float(live_ndx))
                latest_bar_date = today_est

        return closes, latest_bar_date

    @classmethod
    def fetch_live_futures_gap(
        cls,
        last_ndx_close: float,
        use_live: bool = True,
        force_refresh: bool = False,
        features: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Triangulates real-time NASDAQ extended-hours TQQQ (16:00-20:00 & 04:00-09:30 ET),
        CME Globex NQ=F (23h overnight), and ^VIX/^VXN implied vol against today's 16:00 ET
        settled close and structural trend rails (250D SMA upside vs 20D SMA / 10D EMA support).
        """
        if not use_live:
            return {
                "symbol": "NQ=F",
                "futures_price": round(last_ndx_close, 2),
                "reference_close": round(last_ndx_close, 2),
                "futures_change_pct": 0.0,
                "implied_ndx_open": round(last_ndx_close, 2),
                "implied_tqqq_gap_pct": 0.0,
                "implied_sqqq_gap_pct": 0.0,
                "tqqq_regular_close": None,
                "tqqq_extended_price": None,
                "tqqq_extended_change_pct": None,
                "vix_live": None,
                "vxn_live": None,
                "posture_code": "NEUTRAL_NOISE",
                "posture_badge_en": "FLAT AFTER-HOURS",
                "posture_badge_zh": "盘后平稳震荡",
                "rail_status_en": "Offline simulation mode.",
                "rail_status_zh": "离线模拟模式。",
                "squeeze_warning_active": False,
                "warning_en": "Offline deterministic mode — no live NQ=F futures divergence.",
                "warning_zh": "离线模拟模式 — 无实时纳指期货偏离。",
            }

        gap_cache_key = f"{round(last_ndx_close, 1)}|{round(float((features or {}).get('sma_20') or 0.0), 1)}"
        if not force_refresh:
            cached_gap = _FUTURES_GAP_CACHE.get(gap_cache_key)
            if cached_gap is not None:
                return dict(cached_gap)

        chart = cls._fetch_yahoo_chart_json(
            "NQ=F", "range=5d&interval=5m&includePrePost=true", timeout=4.0, force_refresh=force_refresh
        )
        nq_live = last_ndx_close
        nq_ref = last_ndx_close
        nq_last_dt: Optional[datetime.datetime] = None
        ny_tz = _get_ny_tz()
        now_et = datetime.datetime.now(ny_tz)
        now_hhmm = now_et.hour * 100 + now_et.minute
        now_close_hhmm = 1300 if cls._is_us_early_close_day(now_et) else 1600
        is_cash_open = (now_et.weekday() < 5) and (930 <= now_hhmm < now_close_hhmm)

        if chart:
            meta_p = chart.get("meta", {}).get("regularMarketPrice")
            ts_list = chart.get("timestamp") or []
            raw_closes = chart.get("indicators", {}).get("quote", [{}])[0].get("close") or []
            valid_bars: List[Tuple[datetime.datetime, float]] = []
            for ts, c in zip(ts_list, raw_closes):
                if c is not None and float(c) > 0:
                    dt_bar = datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).astimezone(ny_tz)
                    valid_bars.append((dt_bar, float(c)))

            if valid_bars:
                nq_last_dt = valid_bars[-1][0]
            if meta_p and float(meta_p) > 0:
                nq_live = float(meta_p)
            elif valid_bars:
                nq_live = valid_bars[-1][1]

            if is_cash_open:
                nq_ref = nq_live
            elif valid_bars:
                # Yahoo CME NQ=F bars are delayed; the bar stamped at the cash close (16:00 / 13:00 ET) best matches
                # the settled ^NDX close + futures basis, so include it (<=) when anchoring the after-hours reference.
                reg_close_bars: List[Tuple[datetime.datetime, float]] = []
                for dt_bar, c_val in valid_bars:
                    if dt_bar.weekday() >= 5:
                        continue
                    bar_hhmm = dt_bar.hour * 100 + dt_bar.minute
                    bar_close_hhmm = 1300 if cls._is_us_early_close_day(dt_bar) else 1600
                    if 930 <= bar_hhmm <= bar_close_hhmm:
                        reg_close_bars.append((dt_bar, c_val))
                if reg_close_bars:
                    nq_ref = reg_close_bars[-1][1]
                else:
                    nq_ref = nq_live

        # Real-time NASDAQ Extended-Hours TQQQ quote (zero CME 10m lag during 16:00-20:00 & 04:00-09:30 ET)
        tqqq_reg_close: Optional[float] = None
        tqqq_ext_px: Optional[float] = None
        tqqq_ext_chg_pct: Optional[float] = None
        tqqq_last_dt: Optional[datetime.datetime] = None
        if not is_cash_open:
            tqqq_chart = cls._fetch_yahoo_chart_json(
                "TQQQ", "range=2d&interval=5m&includePrePost=true", timeout=3.5, force_refresh=force_refresh
            )
            if tqqq_chart:
                t_meta = tqqq_chart.get("meta", {})
                if t_meta.get("regularMarketPrice"):
                    tqqq_reg_close = round(float(t_meta["regularMarketPrice"]), 2)
                t_ts = tqqq_chart.get("timestamp") or []
                t_closes = tqqq_chart.get("indicators", {}).get("quote", [{}])[0].get("close") or []
                ext_bars: List[Tuple[datetime.datetime, float]] = []
                reg_t_bars: List[Tuple[datetime.datetime, float]] = []
                for ts, c in zip(t_ts, t_closes):
                    if c is None or float(c) <= 0:
                        continue
                    dt_b = datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).astimezone(ny_tz)
                    hhmm_b = dt_b.hour * 100 + dt_b.minute
                    c_hhmm = 1300 if cls._is_us_early_close_day(dt_b) else 1600
                    if dt_b.weekday() < 5 and 930 <= hhmm_b < c_hhmm:
                        reg_t_bars.append((dt_b, float(c)))
                    else:
                        ext_bars.append((dt_b, float(c)))
                if tqqq_reg_close is None and reg_t_bars:
                    tqqq_reg_close = round(reg_t_bars[-1][1], 2)
                if ext_bars and (not reg_t_bars or ext_bars[-1][0] > reg_t_bars[-1][0]):
                    tqqq_last_dt = ext_bars[-1][0]
                    tqqq_ext_px = round(ext_bars[-1][1], 2)
                    if tqqq_reg_close and tqqq_reg_close > 0:
                        tqqq_ext_chg_pct = round(((tqqq_ext_px / tqqq_reg_close) - 1.0) * 100.0, 2)

        # Fetch live VIX & VXN forward implied vol sensors
        vix_live: Optional[float] = None
        vxn_live: Optional[float] = None
        try:
            vix_live = cls.fetch_live_price("^VIX", use_live=True, force_refresh=False)
            vxn_live = cls.fetch_live_price("^VXN", use_live=True, force_refresh=False)
        except Exception:
            pass

        nq_chg_pct = round(((nq_live / nq_ref) - 1.0) * 100.0, 2) if nq_ref > 0 else 0.0
        # Only let TQQQ extended-hours override NQ=F when TQQQ extended-hours is fresh (within 15m of NQ=F).
        # Once NASDAQ extended-hours closes at 20:00 ET, overnight Asia/Europe NQ=F becomes authoritative.
        tqqq_ext_is_fresh = bool(
            tqqq_ext_chg_pct is not None
            and tqqq_last_dt is not None
            and (nq_last_dt is None or tqqq_last_dt >= nq_last_dt - datetime.timedelta(minutes=15))
        )
        effective_ndx_gap_pct = nq_chg_pct
        if tqqq_ext_is_fresh and tqqq_ext_chg_pct is not None and abs(tqqq_ext_chg_pct / 3.0) > abs(nq_chg_pct):
            effective_ndx_gap_pct = round(tqqq_ext_chg_pct / 3.0, 2)

        implied_ndx = round(last_ndx_close * (1.0 + effective_ndx_gap_pct / 100.0), 2)
        imp_tqqq = (
            tqqq_ext_chg_pct
            if (tqqq_ext_is_fresh and tqqq_ext_chg_pct is not None)
            else round(nq_chg_pct * 3.0, 2)
        )
        imp_sqqq = round(-imp_tqqq, 2)
        squeeze_warn = bool(effective_ndx_gap_pct >= 0.5)

        # Rail Distance & Actionable Long/Short Posture
        sma_20 = float((features or {}).get("sma_20") or 0.0)
        ema_10 = float((features or {}).get("ema_10") or 0.0)
        sma_250 = float((features or {}).get("sma_250") or 0.0)

        dist_20d_pct = round(((implied_ndx / sma_20) - 1.0) * 100.0, 2) if sma_20 > 0 else None
        dist_250d_pct = round(((implied_ndx / sma_250) - 1.0) * 100.0, 2) if sma_250 > 0 else None

        if sma_250 > 0 and implied_ndx > sma_250 >= last_ndx_close:
            posture_code = "BULLISH_BREAKOUT_WATCH"
            posture_en = "UPSIDE 250D BREAKOUT WATCH"
            posture_zh = "盘后突破 250D 年线观察"
        elif sma_20 > 0 and implied_ndx <= sma_20:
            posture_code = "RAIL_THREAT_DEFENSE_WATCH"
            posture_en = "DOWNSIDE 20D RAIL THREAT"
            posture_zh = "跌破 20D 支撑线预警"
        elif effective_ndx_gap_pct >= 0.25:
            posture_code = "BULLISH_DRIFT"
            posture_en = "BULLISH AFTER-HOURS BID"
            posture_zh = "盘后温和偏多"
        elif effective_ndx_gap_pct <= -0.15:
            posture_code = "SOFT_PULLBACK_RAILS_INTACT"
            posture_en = "MILD PULLBACK · RAILS INTACT"
            posture_zh = "盘后小幅回踩 · 均线支撑完好"
        else:
            posture_code = "NEUTRAL_NOISE"
            posture_en = "FLAT / NORMAL NOISE"
            posture_zh = "盘后窄幅微震 · 无需动作"

        rail_en = ""
        rail_zh = ""
        if sma_20 > 0 and sma_250 > 0:
            rail_en = (
                f"Implied ^NDX ~{implied_ndx:,.0f} vs 20D SMA {sma_20:,.0f} ({dist_20d_pct:+.2f}% cushion) "
                f"& 250D SMA {sma_250:,.0f} ({dist_250d_pct:+.2f}%)."
            )
            rail_zh = (
                f"隐含开盘 ^NDX ~{implied_ndx:,.0f} | 距下方 20D 支撑 {sma_20:,.0f} ({dist_20d_pct:+.2f}% 安全垫) "
                f"| 距上方 250D 年线 {sma_250:,.0f} ({dist_250d_pct:+.2f}%)。"
            )

        tqqq_str_en = (
            f"Real-time TQQQ Ext ${tqqq_ext_px:.2f} ({tqqq_ext_chg_pct:+.2f}% vs ${tqqq_reg_close:.2f} close) · "
            if (tqqq_ext_px is not None and tqqq_reg_close is not None and tqqq_ext_chg_pct is not None)
            else ""
        )
        tqqq_str_zh = (
            f"TQQQ 实时盘后 ${tqqq_ext_px:.2f}（较收盘 ${tqqq_reg_close:.2f} 变动 {tqqq_ext_chg_pct:+.2f}%）· "
            if (tqqq_ext_px is not None and tqqq_reg_close is not None and tqqq_ext_chg_pct is not None)
            else ""
        )
        vix_str = f" · VIX {vix_live:.2f} / VXN {vxn_live:.2f}" if (vix_live and vxn_live) else ""

        extended_session_phase = "REGULAR"
        try:
            from backend.engines.pre_market_engine import PreMarketEngine
            phase_map = {
                "REGULAR_SESSION": "REGULAR",
                "CLEARING_RANGE_OPEN": "REGULAR",
                "AFTER_HOURS": "AFTER_HOURS",
                "CLEARING_PAUSE_23_5": "CLEARING_PAUSE_23_5",
                "OVERNIGHT_23_5": "OVERNIGHT_23_5",
                "PRE_MARKET_SCAN": "PRE_MARKET",
                "BRIEFING_WINDOW_LIVE": "PRE_MARKET",
                "WEEKEND_OR_HOLIDAY": "WEEKEND_CLOSED",
            }
            pm_phase = PreMarketEngine.get_market_session_phase(now_et).get("phase", "REGULAR_SESSION")
            extended_session_phase = phase_map.get(pm_phase, "REGULAR")
        except Exception:
            extended_session_phase = "REGULAR" if is_cash_open else "AFTER_HOURS"

        overnight_caution_en = (
            " [23/5 Overnight 21:00–04:00 ET: Limit orders only — thin books; use strictly as emergency circuit breaker.]"
            if extended_session_phase == "OVERNIGHT_23_5"
            else ""
        )
        overnight_caution_zh = (
            " [23/5 隔夜夜盘 21:00–04:00 ET：仅限限价单、流动性较薄，仅作极端黑天鹅应急刹车使用。]"
            if extended_session_phase == "OVERNIGHT_23_5"
            else ""
        )

        gap_payload = {
            "symbol": "NQ=F",
            "extended_session_phase": extended_session_phase,
            "futures_price": round(nq_live, 2),
            "reference_close": round(nq_ref, 2),
            "futures_change_pct": nq_chg_pct,
            "implied_ndx_open": implied_ndx,
            "implied_tqqq_gap_pct": imp_tqqq,
            "implied_sqqq_gap_pct": imp_sqqq,
            "tqqq_regular_close": tqqq_reg_close,
            "tqqq_extended_price": tqqq_ext_px,
            "tqqq_extended_change_pct": tqqq_ext_chg_pct,
            "vix_live": vix_live,
            "vxn_live": vxn_live,
            "posture_code": posture_code,
            "posture_badge_en": posture_en,
            "posture_badge_zh": posture_zh,
            "rail_status_en": rail_en,
            "rail_status_zh": rail_zh,
            "squeeze_warning_active": squeeze_warn,
            "warning_en": (
                f"{tqqq_str_en}NQ=F {nq_live:,.2f} ({nq_chg_pct:+.2f}% vs 16:00 bell {nq_ref:,.2f}){vix_str}. {rail_en}{overnight_caution_en}"
            ),
            "warning_zh": (
                f"{tqqq_str_zh}NQ=F {nq_live:,.2f}（较 16:00 收盘瞬间 {nq_ref:,.2f} 变动 {nq_chg_pct:+.2f}%）{vix_str}。{rail_zh}{overnight_caution_zh}"
            ),
        }
        _FUTURES_GAP_CACHE.set(gap_cache_key, gap_payload, ttl=_LIVE_PRICE_TTL_SECONDS)
        return dict(gap_payload)

    @classmethod
    def fetch_market_news(cls, use_live: bool = True, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Fetches live Nasdaq-100 / QQQ / macro market news headlines from Yahoo Finance (300s TTL)
        with catalyst & sentiment classification, falling back to deterministic items when offline.
        """
        fallback_items = [
            {
                "title": "Nasdaq-100 Rebounds Into Weekend Close as AI & Mega-Cap Tech Momentum Stabilizes",
                "publisher": "Market Desk",
                "published_at_est": "Recent Session",
                "sentiment": "BULLISH",
                "catalyst_en": "AI & Tech Momentum Inflection",
                "catalyst_zh": "AI 与科技龙头动能企稳回升",
                "link": "https://finance.yahoo.com/quote/QQQ",
            },
            {
                "title": "Month-End & Early-December Institutional Flows Support Large-Cap Growth Benchmarks",
                "publisher": "Quantitative Research",
                "published_at_est": "Seasonal Window",
                "sentiment": "BULLISH",
                "catalyst_en": "Late-Nov / Early-Dec Seasonal Inflows",
                "catalyst_zh": "11月末至12月初机构季节性资金流入",
                "link": "https://finance.yahoo.com/quote/%5ENDX",
            },
        ]
        if not use_live:
            return fallback_items

        now = time.time()
        if not force_refresh:
            with _ENGINE_LOCK:
                if _MARKET_NEWS_CACHE["items"] and (now - _MARKET_NEWS_CACHE["timestamp"]) < _LIVE_NEWS_TTL_SECONDS:
                    return list(_MARKET_NEWS_CACHE["items"])

        buster = f"&_ts={int(now * 1000)}" if force_refresh else ""
        url = f"https://query1.finance.yahoo.com/v1/finance/search?q=QQQ&newsCount=6&quotesCount=0{buster}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": _BROWSER_UA})
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_news = data.get("news", [])
        except Exception as exc:
            logger.debug("TooBusyEngine Yahoo news fetch failed: %s", exc)
            raw_news = []

        items: List[Dict[str, Any]] = []
        bull_re = re.compile(
            r"\b(?:higher|advance|best week|comeback|optimism|adds|buying|buy|surge|surges|rally|rallies|rebound|rebounds|gains?)\b",
            re.I,
        )
        bear_re = re.compile(
            r"\b(?:worst|drop|drops|fall|falls|falling|crash|sell|selloff|warning|down|bear|bearish|slump|fear|plunge|plunges)\b",
            re.I,
        )
        ny_tz = _get_ny_tz()

        for n in raw_news[:5]:
            title = str(n.get("title") or "").strip()
            if not title:
                continue
            has_bear = bool(bear_re.search(title))
            has_bull = bool(bull_re.search(title))
            if has_bear and not has_bull:
                sentiment = "CAUTION"
                cat_en, cat_zh = "Macro Volatility / Caution Watch", "宏观波动 / 风险警示关注"
            elif has_bull and not has_bear:
                sentiment = "BULLISH"
                cat_en, cat_zh = "Bullish Tech / Institutional Flow Catalyst", "科技多头 / 机构资金流入催化"
            elif has_bear:
                sentiment = "CAUTION"
                cat_en, cat_zh = "Macro Volatility / Caution Watch", "宏观波动 / 风险警示关注"
            else:
                sentiment = "NEUTRAL"
                cat_en, cat_zh = "Index & ETF Constituent Update", "指数成分与 ETF 动态"

            ts = n.get("providerPublishTime")
            if isinstance(ts, (int, float)) and ts > 0:
                pub_str = datetime.datetime.fromtimestamp(ts, ny_tz).strftime("%Y-%m-%d %H:%M EST")
            else:
                pub_str = "Latest Session"

            items.append({
                "title": title,
                "publisher": str(n.get("publisher") or "Yahoo Finance"),
                "published_at_est": pub_str,
                "sentiment": sentiment,
                "catalyst_en": cat_en,
                "catalyst_zh": cat_zh,
                "link": str(n.get("link") or "https://finance.yahoo.com/quote/QQQ"),
            })

        if items:
            with _ENGINE_LOCK:
                _MARKET_NEWS_CACHE["timestamp"] = now
                _MARKET_NEWS_CACHE["items"] = items
            return items
        return fallback_items

    @classmethod
    def evaluate_live_regime(
        cls,
        strategy_mode: str = "TOO_BUSY_LONG_ONLY",
        market: str = "US",
        lang: str = "en",
        use_live: bool = True,
        force_refresh: bool = False,
        vol_throttle_mode: str = "OFF",
        event_guardrail_enabled: bool = True,
        profit_lock_mode: str = "OFF",
        strategy_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Evaluates today's live market state, ETF quotes, freshness provenance, and beginner guide."""
        bars = cls.get_ndx_daily_bars(use_live=use_live, force_refresh=force_refresh)
        live_ndx = cls.fetch_live_price("^NDX", use_live=use_live, force_refresh=force_refresh) if use_live else bars[-1][1]
        ny_now = datetime.datetime.now(_get_ny_tz())

        with _ENGINE_LOCK:
            is_live_source = bool(use_live and _NDX_LIVE_CACHE.get("is_live_source"))

        closes, latest_bar_date = cls._merge_today_intraday_bar(bars, live_ndx, ny_now, is_live_source)
        features = cls.compute_index_features(closes, live_price=live_ndx)
        if use_live:
            with ThreadPoolExecutor(max_workers=2) as pool:
                fut_vxn = pool.submit(cls.fetch_live_price, "^VXN", True, force_refresh)
                fut_vix = pool.submit(cls.fetch_live_price, "^VIX", True, force_refresh)
                features["vxn_level"] = fut_vxn.result()
                features["vix_level"] = fut_vix.result()
        else:
            features["vxn_level"] = cls.fetch_live_price("^VXN", use_live=False)
            features["vix_level"] = cls.fetch_live_price("^VIX", use_live=False)
        if use_live and event_guardrail_enabled:
            try:
                from backend.engines.pre_market_engine import PreMarketEngine
                ev_info = PreMarketEngine.get_next_session_macro_events(
                    now_et=ny_now, use_live=True, force_refresh=False
                )
                features["next_session_high_risk_events"] = ev_info.get("high_risk_events") or []
                features["next_session_date_et"] = ev_info.get("target_date_et")
                features["calendar_source"] = ev_info.get("calendar_source", "UNAVAILABLE")
                features["calendar_verified"] = bool(ev_info.get("calendar_verified", False))
            except Exception:
                features["next_session_high_risk_events"] = []
                features["calendar_source"] = "UNAVAILABLE"
                features["calendar_verified"] = False
        else:
            features.setdefault("next_session_high_risk_events", [])
            features.setdefault("calendar_source", "DETERMINISTIC_OFFLINE")
            features.setdefault("calendar_verified", True)
        profile_cfg = cls.resolve_strategy_profile(strategy_profile)
        gold_trend_state = (
            cls.fetch_gold_trend_state(market=market, use_live=use_live, force_refresh=force_refresh)
            if profile_cfg is not None
            else None
        )
        v_map = cls.get_vehicle_map(strategy_mode, market, strategy_profile=strategy_profile)
        eff_mode = str(v_map.get("effective_strategy_mode") or strategy_mode)
        pl_mode = cls._normalize_profit_lock_mode(profit_lock_mode)
        pl_state = None
        if pl_mode != "OFF":
            pl_bars = list(bars)
            if len(closes) > len(bars) and latest_bar_date:
                pl_bars.append((latest_bar_date, float(live_ndx)))
            elif pl_bars:
                pl_bars[-1] = (pl_bars[-1][0], float(live_ndx))
            pl_state = cls._compute_synthetic_swing_state(
                pl_bars,
                strategy_mode=eff_mode,
                vol_throttle_mode=vol_throttle_mode,
                profit_lock_mode=pl_mode,
                leverage=float(v_map.get("leverage", 3.0)),
                vol_scale_target=profile_cfg.get("vol_scale_target") if profile_cfg is not None else None,
            )
        res = cls.evaluate_from_features(
            features,
            strategy_mode=strategy_mode,
            market=market,
            lang=lang,
            vol_throttle_mode=vol_throttle_mode,
            event_guardrail_enabled=event_guardrail_enabled,
            profit_lock_mode=pl_mode,
            profit_lock_state=pl_state,
            strategy_profile=strategy_profile,
            gold_trend_state=gold_trend_state,
        )

        v = res["vehicles"]
        lp_l, prov_l = cls.fetch_live_price_with_provenance(v["long_etf"], use_live=use_live, force_refresh=force_refresh)
        lp_c, prov_c = cls.fetch_live_price_with_provenance(v["cash_etf"], use_live=use_live, force_refresh=force_refresh)
        lp_s, prov_s = cls.fetch_live_price_with_provenance(v["short_etf"], use_live=use_live, force_refresh=force_refresh)
        live_prices = {v["long_etf"]: lp_l, v["cash_etf"]: lp_c, v["short_etf"]: lp_s}
        price_provenance = {v["long_etf"]: prov_l, v["cash_etf"]: prov_c, v["short_etf"]: prov_s}
        if v.get("gold_etf"):
            gold_px = (gold_trend_state or {}).get("price")
            live_prices[v["gold_etf"]] = (
                float(gold_px)
                if (gold_px and float(gold_px) > 0)
                else cls.fetch_live_price(v["gold_etf"], use_live=use_live, force_refresh=force_refresh)
            )
        res["live_etf_prices"] = live_prices
        res["price_provenance"] = price_provenance
        res["as_of_date"] = latest_bar_date
        res["execution_clock"] = cls.get_execution_clock_status(now_est=ny_now)
        res["after_hours_futures"] = cls.fetch_live_futures_gap(
            last_ndx_close=float(features["current_close"]), use_live=use_live, force_refresh=force_refresh, features=features
        )
        res["market_news"] = cls.fetch_market_news(use_live=use_live, force_refresh=force_refresh)

        today_est = ny_now.strftime("%Y-%m-%d")
        prev_c = features.get("previous_close", live_ndx)
        chg_pts = features.get("day_change_pts", 0.0)
        chg_pct = features.get("roc_1_pct", 0.0)
        is_weekend_or_closed_day = latest_bar_date != today_est
        res["data_freshness"] = {
            "source": "YAHOO_FINANCE_LIVE" if is_live_source else "OFFLINE_DETERMINISTIC_FALLBACK",
            "is_live_intraday": is_live_source,
            "last_updated_est": ny_now.strftime("%Y-%m-%d %H:%M:%S EST"),
            "latest_bar_date": latest_bar_date,
            "signal_basis_en": (
                (
                    f"Weekend / Post-Close Lock ({latest_bar_date} Official Close): ^NDX settled at ${live_ndx:,.2f} "
                    f"({chg_pts:+,.2f} pts / {chg_pct:+.2f}% vs prior ${prev_c:,.2f} close). No weekend stock trades — signal locked for next session."
                    if is_weekend_or_closed_day
                    else f"Live today ({today_est}) ^NDX: ${live_ndx:,.2f} ({chg_pts:+,.2f} pts / {chg_pct:+.2f}% vs yesterday's ${prev_c:,.2f} close) — recalculated in real time."
                )
                if is_live_source
                else "Using deterministic offline simulation bars (use_live=False or feed fallback)."
            ),
            "signal_basis_zh": (
                (
                    f"周末/休市信号已锁定（基于 {latest_bar_date} 官方最终收盘结算价）：^NDX 收于 ${live_ndx:,.2f}"
                    f"（较前收盘 ${prev_c:,.2f} 变动 {chg_pts:+,.2f} 点 / {chg_pct:+.2f}%）。周末无股票交易，信号已稳定锁定。"
                    if is_weekend_or_closed_day
                    else f"今日 ({today_est}) ^NDX 实时现价: ${live_ndx:,.2f}（较昨日收盘 ${prev_c:,.2f} 变动 {chg_pts:+,.2f} 点 / {chg_pct:+.2f}%）— 全量指标已按当前最新行情实时重算。"
                )
                if is_live_source
                else "当前展示为离线确定性模拟行情（use_live=False 或网络降级）。"
            ),
            "timing_why_1550_en": "Measured at 15:50 EST using TODAY's settled institutional price action to position for tonight's overnight gap & TOMORROW's session.",
            "timing_why_1550_zh": "每日 15:50 EST 基于今日最新实时收盘前走势评估，旨在将资金布局到今晚隔夜跳空与明天的市场行情中。",
        }
        res["beginner_decision_guide"] = cls.build_beginner_decision_guide(
            res, is_live_intraday=is_live_source, latest_bar_date=latest_bar_date, market_news=res["market_news"]
        )
        res["equivalent_etf_matrix"] = cls.get_equivalent_etf_matrix()
        res["cross_border_duet"] = cls.compute_cross_border_duet(
            usd_equity=4000.0, cad_equity=4000.0, regime=res, lang=lang, use_live=use_live, force_refresh=False, vol_throttle_mode=vol_throttle_mode
        )
        return res

    @classmethod
    def compute_cross_border_duet(
        cls,
        usd_equity: float = 4000.0,
        cad_equity: float = 4000.0,
        regime: Optional[Dict[str, Any]] = None,
        lang: str = "en",
        use_live: bool = True,
        force_refresh: bool = False,
        vol_throttle_mode: str = "OFF",
    ) -> Dict[str, Any]:
        """
        Cross-Border Two-Account Barbell Calculator:
        - US Pod (USD): 3x Dual Attack (TQQQ + SQQQ + SGOV) without FX friction.
        - Canada Pod (CAD): 2x Long-Only (HQU.TO + CASH.TO) keeping CAD native in TFSA/RRSP.
        """
        usd_val, cad_val = max(0.0, float(usd_equity)), max(0.0, float(cad_equity))
        total_combined = max(1.0, usd_val + cad_val)
        usd_share, cad_share = usd_val / total_combined, cad_val / total_combined

        if regime is not None and regime.get("features") and not force_refresh:
            features = regime["features"]
        else:
            bars = cls.get_ndx_daily_bars(use_live=use_live, force_refresh=force_refresh)
            live_ndx = cls.fetch_live_price("^NDX", use_live=use_live, force_refresh=force_refresh) if use_live else bars[-1][1]
            ny_now = datetime.datetime.now(_get_ny_tz())
            with _ENGINE_LOCK:
                is_live_src = bool(use_live and _NDX_LIVE_CACHE.get("is_live_source"))
            closes, _ = cls._merge_today_intraday_bar(bars, live_ndx, ny_now, is_live_src)
            features = cls.compute_index_features(closes, live_price=live_ndx)

        us_dual = cls.evaluate_from_features(features, strategy_mode="TOO_BUSY_DUAL", market="US", lang=lang, vol_throttle_mode=vol_throttle_mode)
        ca_long = cls.evaluate_from_features(features, strategy_mode="TOO_BUSY_LONG_ONLY", market="CA", lang=lang, vol_throttle_mode=vol_throttle_mode)

        us_l, us_s, us_c = float(us_dual["target_long_pct"]), float(us_dual["target_short_pct"]), float(us_dual["target_cash_pct"])
        ca_l, ca_c = float(ca_long["target_long_pct"]), float(ca_long["target_cash_pct"])

        max_bull_lev = round(3.0 * usd_share + 2.0 * cad_share, 2)
        max_bear_lev = round(-3.0 * 0.8 * usd_share, 2)
        today_net_lev = round(((us_l - us_s) / 100.0) * 3.0 * usd_share + ((ca_l / 100.0) * 2.0 * cad_share), 2)

        us_alloc = f"{int(us_l)}% TQQQ / {int(us_s)}% SQQQ / {int(us_c)}% SGOV" if us_s > 0 else f"{int(us_l)}% TQQQ / {int(us_c)}% SGOV"
        ca_alloc = f"{int(ca_l)}% TQQQ.TO / {int(ca_c)}% CASH.TO"

        return {
            "usd_account_equity": round(usd_val, 2),
            "cad_account_equity": round(cad_val, 2),
            "usd_pod": {
                "role_en": "3x Dual Alpha Spear (Bull + Bear)",
                "role_zh": "3倍双向攻击尖刀 (美股牛熊通吃)",
                "strategy_mode": "TOO_BUSY_DUAL",
                "vehicles": "TQQQ (+3x) / SQQQ (-3x) / SGOV (T-Bills)",
                "target_long_pct": us_l,
                "target_short_pct": us_s,
                "target_cash_pct": us_c,
                "allocation_summary_en": us_alloc,
                "allocation_summary_zh": us_alloc,
                "rationale_en": f"Uses native USD zero-FX 3x liquidity. Today Dual mode sets {us_alloc} under the RSI_10 >= 30 anti-squeeze floor.",
                "rationale_zh": f"利用美股零换汇成本与最高 3倍流动性。今日双工策略目标配置 {us_alloc}（含 RSI_10 >= 30 防轧空保护）。",
            },
            "cad_pod": {
                "role_en": "3x Native CAD Shield Anchor",
                "role_zh": "3倍加元稳健护盾锚 (免换汇零损耗)",
                "strategy_mode": "TOO_BUSY_LONG_ONLY",
                "vehicles": "TQQQ.TO (+3x) / CASH.TO (High-Yield CAD)",
                "target_long_pct": ca_l,
                "target_short_pct": 0.0,
                "target_cash_pct": ca_c,
                "allocation_summary_en": ca_alloc,
                "allocation_summary_zh": ca_alloc,
                "rationale_en": f"Keeps CAD inside TFSA/RRSP with zero 1.5% FX conversion fee. Today Long-Only holds {ca_alloc}.",
                "rationale_zh": f"加元资金留在原生 TSX/Cboe (TFSA/RRSP)，彻底规避 1.5% 换汇手续费。今日目标配置 {ca_alloc}。",
            },
            "blended_summary": {
                "effective_bull_leverage": f"+{max_bull_lev:.2f}x",
                "effective_bear_leverage": f"{max_bear_lev:.2f}x",
                "today_effective_leverage": (
                    f"{today_net_lev:+.2f}x Net Short" if today_net_lev < 0
                    else (f"+{today_net_lev:.2f}x Net Long" if today_net_lev > 0 else "0.00x Capital Shield")
                ),
                "synergy_note_en": (
                    f"With USD ${usd_val:,.0f} + CAD ${cad_val:,.0f}, combined cross-border exposure is {today_net_lev:+.2f}x today: "
                    f"USD runs dual alpha ({us_alloc}) while CAD avoids FX drag ({ca_alloc})."
                ),
                "synergy_note_zh": (
                    f"按 USD ${usd_val:,.0f} + CAD ${cad_val:,.0f} 合并计算，今日跨市场实际净杠杆敞口为 {today_net_lev:+.2f}x："
                    f"美元账户执行高机动双向策略 ({us_alloc})，加元账户零换汇稳健防守 ({ca_alloc})。"
                ),
            },
        }

    # ------------------------------------------------------------------
    # <$10K Whole-Share EOD Rebalance Ticket Solver & Regulatory Audits
    # ------------------------------------------------------------------

    @staticmethod
    def _audit_small_account_frictions(
        opened_intraday_today: bool,
        has_sells: bool,
        total_equity: float,
        account_type: str,
        market: str,
        has_usd_subaccount: bool,
        long_sym: str,
    ) -> Tuple[str, List[Dict[str, str]]]:
        """Checks PDT compliance (<$25K), taxable wash-sale drag, and Canadian 1.5% FX conversion traps."""
        warnings: List[Dict[str, str]] = []
        if opened_intraday_today and has_sells and total_equity < 25000.0:
            pdt_status = "PDT_DAY_TRADE_WARNING"
            warnings.append({
                "code": "PDT_SAME_DAY_ROUNDTRIP",
                "severity": "HIGH",
                "message_en": "PDT Warning (<$25K Account): Selling a position opened earlier today counts as 1 day trade. Trade only at 15:50 EST so every hold is overnight.",
                "message_zh": "PDT 日内交易预警 (<$25,000 账户)：卖出今日早盘新建的仓位将计入 1 次日内交易。请严格仅在每日 15:50 EST 尾盘窗口操作以保持隔夜持仓。",
            })
        else:
            pdt_status = "PDT_SAFE_OVERNIGHT_HOLD"

        acct_upper = (account_type or "ROTH_IRA").upper().strip()
        if acct_upper == "TAXABLE":
            warnings.append({
                "code": "TAXABLE_WASH_SALE_DRAG",
                "severity": "MEDIUM",
                "message_en": "Taxable Account Notice: Frequent rotations generate short-term capital gains and potential IRS 30-day Wash-Sale disallowances. Prefer Roth IRA / TFSA / RRSP.",
                "message_zh": "应税账户摩擦提示：频繁调仓会产生短期资本利得税及 IRS 30天洗售规则 (Wash-Sale) 限制，强烈建议在 Roth IRA、TFSA 或 RRSP 中运行。",
            })

        if market.upper() == "CA" and not has_usd_subaccount and long_sym in ("TQQQ", "QLD", "QQQ"):
            warnings.append({
                "code": "CAD_USD_FX_FEE_TRAP",
                "severity": "HIGH",
                "message_en": "Canadian FX Trap: Trading USD-listed TQQQ in a CAD account incurs ~1.5% FX spread per trade. Use CAD BetaPro ETFs (TQQQ.TO + CASH.TO) or a USD sub-account.",
                "message_zh": "加元兑美元换汇损耗预警：无美元子账户交易美股 TQQQ 每次损失约 1.5% 换汇费，建议切换为加元原生 TQQQ.TO + CASH.TO。",
            })
        return pdt_status, warnings

    @classmethod
    def compute_rebalance_ticket(
        cls,
        strategy_mode: str = "TOO_BUSY_LONG_ONLY",
        market: str = "US",
        account_type: str = "ROTH_IRA",
        has_usd_subaccount: bool = True,
        cash_balance: float = 2000.0,
        current_long_shares: int = 50,
        current_short_shares: int = 0,
        current_cash_etf_shares: int = 20,
        hysteresis_pct: float = 10.0,
        opened_intraday_today: bool = False,
        custom_long_price: Optional[float] = None,
        custom_short_price: Optional[float] = None,
        custom_cash_etf_price: Optional[float] = None,
        override_target_long_pct: Optional[float] = None,
        override_target_short_pct: Optional[float] = None,
        lang: str = "en",
        use_live: bool = False,
        force_refresh: bool = False,
        vol_throttle_mode: str = "OFF",
        event_guardrail_enabled: bool = True,
        profit_lock_mode: str = "OFF",
        avg_long_entry_price: Optional[float] = None,
        strategy_profile: Optional[str] = None,
        current_gold_shares: int = 0,
        custom_gold_price: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Calculates exact whole-share <$10K EOD orders with 10% hysteresis and SELL-before-BUY sequencing."""
        pl_mode = cls._normalize_profit_lock_mode(profit_lock_mode)
        profile_cfg = cls.resolve_strategy_profile(strategy_profile)
        regime = cls.evaluate_live_regime(
            strategy_mode=strategy_mode,
            market=market,
            lang=lang,
            use_live=use_live,
            force_refresh=force_refresh,
            vol_throttle_mode=vol_throttle_mode,
            event_guardrail_enabled=event_guardrail_enabled,
            profit_lock_mode=pl_mode,
            strategy_profile=strategy_profile,
        )
        v = regime["vehicles"]
        long_sym, short_sym, cash_sym = v["long_etf"], v["short_etf"], v["cash_etf"]
        gold_sym = v.get("gold_etf") or ("CGL.TO" if market.upper() == "CA" else "GLD")

        p_long = float(custom_long_price) if (custom_long_price and custom_long_price > 0) else float(regime["live_etf_prices"][long_sym])
        p_short = float(custom_short_price) if (custom_short_price and custom_short_price > 0) else float(regime["live_etf_prices"][short_sym])
        p_cash = float(custom_cash_etf_price) if (custom_cash_etf_price and custom_cash_etf_price > 0) else float(regime["live_etf_prices"][cash_sym])
        p_gold = (
            float(custom_gold_price)
            if (custom_gold_price and custom_gold_price > 0)
            else float(regime["live_etf_prices"].get(gold_sym) or cls.DEFAULT_ETF_PRICES.get(gold_sym, 244.0))
        )

        n_long, n_short, n_cash = max(0, int(current_long_shares)), max(0, int(current_short_shares)), max(0, int(current_cash_etf_shares))
        n_gold = max(0, int(current_gold_shares))
        raw_cash = max(0.0, float(cash_balance))

        val_long = n_long * p_long
        val_short = n_short * p_short if short_sym != cash_sym else 0.0
        val_gold = n_gold * p_gold
        val_cash_etf = n_cash * p_cash
        total_equity = round(raw_cash + val_long + val_short + val_gold + val_cash_etf, 2) or 1000.0

        curr_long_pct = round((val_long / total_equity) * 100.0, 2)
        curr_short_pct = round((val_short / total_equity) * 100.0, 2)
        curr_gold_pct = round((val_gold / total_equity) * 100.0, 2)
        curr_cash_pct = max(0.0, round(100.0 - curr_long_pct - curr_short_pct - curr_gold_pct, 2))

        target_long_pct = float(override_target_long_pct) if override_target_long_pct is not None else float(regime["target_long_pct"])
        target_short_pct = float(override_target_short_pct) if override_target_short_pct is not None else float(regime["target_short_pct"])
        if regime["strategy_mode"] != "TOO_BUSY_DUAL":
            target_short_pct = 0.0
        if pl_mode != "OFF" and avg_long_entry_price is not None and float(avg_long_entry_price) > 0.0 and n_long > 0 and override_target_long_pct is None:
            pre_pl = float((regime.get("profit_lock") or {}).get("pre_lock_long_pct") or regime["target_long_pct"])
            user_gain_pct = ((p_long / float(avg_long_entry_price)) - 1.0) * 100.0
            post_user_pl, updated_pl = cls._apply_profit_lock(
                pre_pl,
                profit_lock_mode=pl_mode,
                leverage=float(v.get("leverage", 3.0)),
                current_gain_pct=user_gain_pct,
                peak_gain_pct=user_gain_pct,
                anchor_source="USER_AVG_ENTRY",
                long_etf=long_sym,
                cash_etf=cash_sym,
            )
            target_long_pct = post_user_pl
            regime["profit_lock"] = updated_pl

        target_gold_pct = 0.0
        if profile_cfg is not None:
            g_sleeve = regime.get("gold_sleeve") or {}
            g_on = bool(g_sleeve.get("trend_on", True))
            g_cap = float(profile_cfg.get("gold_idle_cap_pct") or 0.0)
            idle_cash = max(0.0, 100.0 - target_long_pct - target_short_pct)
            target_gold_pct = round(min(idle_cash, g_cap) if (g_on and g_cap > 0.0) else 0.0, 2)
        target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct - target_gold_pct, 2))

        hyst = max(0.0, min(30.0, float(hysteresis_pct)))
        rebalance_required = bool(
            abs(target_long_pct - curr_long_pct) >= hyst
            or abs(target_short_pct - curr_short_pct) >= hyst
            or abs(target_gold_pct - curr_gold_pct) >= hyst
        )

        if not rebalance_required:
            target_long_shares, target_short_shares, target_gold_shares, target_cash_shares = n_long, n_short, n_gold, n_cash
        else:
            target_long_shares = int(math.floor((total_equity * (target_long_pct / 100.0)) / p_long))
            target_short_shares = int(math.floor((total_equity * (target_short_pct / 100.0)) / p_short)) if (target_short_pct > 0 and short_sym != cash_sym) else 0
            target_gold_shares = int(math.floor((total_equity * (target_gold_pct / 100.0)) / p_gold)) if (target_gold_pct > 0 and p_gold > 0) else 0
            rem_equity = max(0.0, total_equity - (target_long_shares * p_long) - (target_short_shares * p_short) - (target_gold_shares * p_gold))
            target_cash_shares = int(math.floor(rem_equity / p_cash))

        sell_orders: List[Dict[str, Any]] = []
        buy_orders: List[Dict[str, Any]] = []

        if rebalance_required:
            order_specs = [
                (long_sym, target_long_shares - n_long, p_long, "GROWTH_ETF"),
                (short_sym, (target_short_shares - n_short) if short_sym != cash_sym else 0, p_short, "INVERSE_ETF"),
                (gold_sym, target_gold_shares - n_gold, p_gold, "GOLD_HEDGE_ETF"),
                (cash_sym, target_cash_shares - n_cash, p_cash, "TBILL_CASH_ETF"),
            ]
            for sym, diff, price, role in order_specs:
                if diff == 0:
                    continue
                action = "BUY" if diff > 0 else "SELL"
                shares_abs = abs(diff)
                est_dollars = round(shares_abs * price, 2)
                step = {
                    "action": action,
                    "symbol": sym,
                    "role": role,
                    "shares": shares_abs,
                    "estimated_price": price,
                    "estimated_amount": est_dollars,
                    "instruction_en": f"{action} {shares_abs} shares of {sym} @ ~${price:.2f} (~${est_dollars:,.2f})",
                    "instruction_zh": f"在 15:50 EST {'买入' if action == 'BUY' else '卖出'} {shares_abs} 股 {sym} @ ~${price:.2f} (约 ${est_dollars:,.2f})",
                }
                (sell_orders if action == "SELL" else buy_orders).append(step)

        # Sequence SELL orders strictly before BUY orders so small cash-account funds settle cleanly
        ordered_steps = sell_orders + buy_orders
        for idx, step in enumerate(ordered_steps, start=1):
            step["step_number"] = idx

        acct_upper = (account_type or "ROTH_IRA").upper().strip()
        pdt_status, friction_warnings = cls._audit_small_account_frictions(
            opened_intraday_today, len(sell_orders) > 0, total_equity, acct_upper, market, has_usd_subaccount, long_sym
        )
        ev_guard = regime.get("event_guardrail") or {}
        if ev_guard.get("is_triggered"):
            friction_warnings.append({
                "code": "BINARY_MACRO_EVENT_TOMORROW",
                "severity": "HIGH",
                "message_en": ev_guard.get("note_en", "Tier-1 Macro Binary Event tomorrow — cap overnight leverage at <=20%."),
                "message_zh": ev_guard.get("note_zh", "明日盘前存在美国一级重磅数据发布 — 建议过夜仓位封顶 <=20%。"),
            })
        elif ev_guard.get("status") == "UNVERIFIED_CALENDAR":
            friction_warnings.append({
                "code": "CALENDAR_UNVERIFIED",
                "severity": "MEDIUM",
                "message_en": ev_guard.get("note_en", "Live economic calendar is unverified — double-check Fed speakers/macro schedule manually."),
                "message_zh": ev_guard.get("note_zh", "实时财经日历源暂离线 — 调仓前请人工核对明日宏观日程。"),
            })
        daily_risk_warning = cls._compute_daily_risk_warning(
            target_long_pct=target_long_pct,
            rvol_10_pct=(regime.get("features") or {}).get("rvol_10_pct"),
            leverage=float(v.get("leverage", 3.0)),
            total_equity=total_equity,
            long_etf=long_sym,
        )
        if daily_risk_warning.get("is_triggered"):
            friction_warnings.append({
                "code": "DAILY_RISK_WARNING_1_5SIGMA",
                "severity": "HIGH" if daily_risk_warning["level"] == "HIGH_RISK" else "MEDIUM",
                "message_en": daily_risk_warning["note_en"],
                "message_zh": daily_risk_warning["note_zh"],
            })
        mental_reset = regime.get("mental_reset") or cls._compute_mental_reset_guard(regime.get("features") or {})

        gold_frag_en = f", {target_gold_pct:.0f}% {gold_sym}" if target_gold_pct > 0 else ""
        gold_frag_zh = f"、{gold_sym} 至 {target_gold_pct:.0f}%" if target_gold_pct > 0 else ""
        return {
            "strategy_profile": regime.get("strategy_profile"),
            "strategy_mode": regime["strategy_mode"],
            "market": market.upper(),
            "account_type": acct_upper,
            "total_equity": total_equity,
            "is_small_account_under_10k": bool(total_equity <= 10000.0),
            "hysteresis_pct": hyst,
            "rebalance_required": rebalance_required,
            "pdt_status": pdt_status,
            "current_allocation": {
                "long_etf": long_sym,
                "long_shares": n_long,
                "long_value": round(val_long, 2),
                "long_pct": curr_long_pct,
                "short_etf": short_sym,
                "short_shares": n_short,
                "short_value": round(val_short, 2),
                "short_pct": curr_short_pct,
                "gold_etf": gold_sym,
                "gold_shares": n_gold,
                "gold_value": round(val_gold, 2),
                "gold_pct": curr_gold_pct,
                "cash_etf": cash_sym,
                "cash_etf_shares": n_cash,
                "uninvested_cash": round(raw_cash, 2),
                "cash_total_pct": curr_cash_pct,
            },
            "target_allocation": {
                "target_long_pct": target_long_pct,
                "target_short_pct": target_short_pct,
                "target_gold_pct": target_gold_pct,
                "target_cash_pct": target_cash_pct,
                "target_long_shares": target_long_shares,
                "target_short_shares": target_short_shares,
                "target_gold_shares": target_gold_shares,
                "target_cash_etf_shares": target_cash_shares,
            },
            "gold_sleeve": regime.get("gold_sleeve"),
            "order_steps": ordered_steps,
            "risk_hardening": regime.get("risk_hardening"),
            "event_guardrail": regime.get("event_guardrail"),
            "vol_throttle": regime.get("vol_throttle"),
            "profit_lock": regime.get("profit_lock"),
            "daily_risk_warning": daily_risk_warning,
            "mental_reset": mental_reset,
            "friction_warnings": friction_warnings,
            "action_summary_en": (
                f"Execute {len(ordered_steps)} EOD order(s) at 15:50 EST to align {long_sym} to {target_long_pct:.0f}%{gold_frag_en} and {cash_sym} to {target_cash_pct:.0f}%."
                if rebalance_required
                else f"HOLD — Current allocation ({curr_long_pct:.1f}% {long_sym}) is within the {hyst:.0f}% hysteresis band of target ({target_long_pct:.0f}%)."
            ),
            "action_summary_zh": (
                f"请在 15:50 EST 尾盘执行 {len(ordered_steps)} 笔整数股调仓指令：将 {long_sym} 调整至 {target_long_pct:.0f}%{gold_frag_zh}，{cash_sym} 国债现金调整至 {target_cash_pct:.0f}%。"
                if rebalance_required
                else f"按兵不动 (HOLD) — 当前仓位 ({curr_long_pct:.1f}% {long_sym}) 与目标仓位 ({target_long_pct:.0f}%) 的偏差小于 {hyst:.0f}% 迟滞过滤阈值，无需交易。"
            ),
            "_regime": regime,
        }

    @classmethod
    def get_daily_launch_advice(
        cls,
        strategy_mode: str = "TOO_BUSY_LONG_ONLY",
        market: str = "US",
        account_type: str = "ROTH_IRA",
        has_usd_subaccount: bool = True,
        cash_balance: float = 2000.0,
        current_long_shares: int = 50,
        current_short_shares: int = 0,
        current_cash_etf_shares: int = 20,
        hysteresis_pct: float = 10.0,
        opened_intraday_today: bool = False,
        override_target_long_pct: Optional[float] = None,
        lang: str = "en",
        use_live: bool = True,
        force_refresh: bool = False,
        now_est: Optional[datetime.datetime] = None,
        vol_throttle_mode: str = "OFF",
        event_guardrail_enabled: bool = True,
        profit_lock_mode: str = "OFF",
        avg_long_entry_price: Optional[float] = None,
        strategy_profile: Optional[str] = None,
        current_gold_shares: int = 0,
    ) -> Dict[str, Any]:
        """Generates the App-Launch Daily Advice Banner banner payload with live clock & beginner verdict."""
        ticket = cls.compute_rebalance_ticket(
            strategy_mode=strategy_mode,
            market=market,
            account_type=account_type,
            has_usd_subaccount=has_usd_subaccount,
            cash_balance=cash_balance,
            current_long_shares=current_long_shares,
            current_short_shares=current_short_shares,
            current_cash_etf_shares=current_cash_etf_shares,
            hysteresis_pct=hysteresis_pct,
            opened_intraday_today=opened_intraday_today,
            override_target_long_pct=override_target_long_pct,
            lang=lang,
            use_live=use_live,
            force_refresh=force_refresh,
            vol_throttle_mode=vol_throttle_mode,
            event_guardrail_enabled=event_guardrail_enabled,
            profit_lock_mode=profit_lock_mode,
            avg_long_entry_price=avg_long_entry_price,
            strategy_profile=strategy_profile,
            current_gold_shares=current_gold_shares,
        )
        regime = ticket.pop("_regime")
        clock = cls.get_execution_clock_status(now_est=now_est)
        long_sym, short_sym, cash_sym = ticket["current_allocation"]["long_etf"], ticket["current_allocation"]["short_etf"], ticket["current_allocation"]["cash_etf"]
        curr_long_pct = ticket["current_allocation"]["long_pct"]
        tgt_long_pct = ticket["target_allocation"]["target_long_pct"]
        tgt_short_pct = ticket["target_allocation"]["target_short_pct"]
        tgt_gold_pct = ticket["target_allocation"].get("target_gold_pct", 0.0)
        tgt_cash_pct = ticket["target_allocation"]["target_cash_pct"]
        gold_sym = ticket["current_allocation"].get("gold_etf", "GLD")
        regime_code = regime["regime_code"]

        if not ticket["rebalance_required"]:
            action_signal = "HOLD_NO_ACTION"
            sig_en, sig_zh = f"HOLD — No Trade Today ({curr_long_pct:.0f}% {long_sym})", f"今日观望持仓 — 无需调仓 (当前 {curr_long_pct:.0f}% {long_sym})"
            adv_en = f"Your portfolio is aligned with today's {regime['regime_label_en']} regime (target {tgt_long_pct:.0f}% {long_sym} / {tgt_cash_pct:.0f}% {cash_sym}). Keep holding."
            adv_zh = f"当前持仓与今日趋势一致（{regime['regime_label_zh']}，目标 {tgt_long_pct:.0f}% {long_sym} / {tgt_cash_pct:.0f}% {cash_sym}），无需操作。"
        elif tgt_short_pct > 0.0:
            action_signal = "ROTATE_TO_BEAR_SHORT"
            sig_en, sig_zh = f"BEAR SHORT ACTIVE ({tgt_short_pct:.0f}% {short_sym} / {tgt_cash_pct:.0f}% {cash_sym})", f"开启熊市反向做空 ({tgt_short_pct:.0f}% {short_sym} / {tgt_cash_pct:.0f}% {cash_sym})"
            adv_en = f"Dual Attack detected a confirmed bear downtrend while RSI(10) >= 30. Rotate into {tgt_short_pct:.0f}% {short_sym} + {tgt_cash_pct:.0f}% {cash_sym} at 15:50 EST."
            adv_zh = f"双工激进引擎检测到确诊熊市下跌（且 RSI_10 >= 30 无暴弹风险），请在 15:50 EST 配置 {tgt_short_pct:.0f}% {short_sym} + {tgt_cash_pct:.0f}% {cash_sym}。"
        elif tgt_long_pct == 0.0:
            action_signal = "ROTATE_TO_CASH_SHIELD"
            sig_en, sig_zh = f"MOVE TO T-BILL SHIELD (0% {long_sym} / 100% {cash_sym})", f"切换国债避险护盾 (0% {long_sym} / 100% {cash_sym})"
            adv_en = f"^NDX broke below its 50D & 250D SMAs. Protect capital by rotating 100% into {cash_sym} T-Bills at 15:50 EST."
            adv_zh = f"纳指100跌破50日与250日生命线，请在 15:50 EST 尾盘清空 {long_sym} 并 100% 转入 {cash_sym} 国债现金避险生息。"
        elif tgt_long_pct < curr_long_pct or regime_code == "BULL_OVEREXTENDED_TRIM":
            action_signal = "TRIM_TAKE_PROFIT"
            sig_en, sig_zh = f"TRIM & LOCK PROFIT ({tgt_long_pct:.0f}% {long_sym} / {tgt_cash_pct:.0f}% {cash_sym})", f"减速止盈降仓 ({tgt_long_pct:.0f}% {long_sym} / {tgt_cash_pct:.0f}% {cash_sym})"
            adv_en = f"Trend velocity is overextended & decelerating ({regime['features']['ext_50_pct']:+.1f}% vs 50D SMA). Trim {long_sym} down to {tgt_long_pct:.0f}% at 15:50 EST."
            adv_zh = f"趋势超涨且5日动量减速（偏离50日线 {regime['features']['ext_50_pct']:+.1f}%），请在 15:50 EST 减仓 {long_sym} 至 {tgt_long_pct:.0f}% 锁利。"
        elif tgt_long_pct >= 90.0:
            action_signal = "STRONG_BUY_RISK_ON"
            sig_en, sig_zh = f"RISK-ON EXPANSION ({tgt_long_pct:.0f}% {long_sym})", f"主升浪满仓进攻 ({tgt_long_pct:.0f}% {long_sym})"
            adv_en = f"^NDX is in a healthy bull expansion above 50D & 250D SMAs. Scale {long_sym} up to {tgt_long_pct:.0f}% at 15:50 EST."
            adv_zh = f"纳指100处于50日与250日均线上方健康主升浪，请在 15:50 EST 将 {long_sym} 加仓至 {tgt_long_pct:.0f}%。"
        else:
            action_signal = "ACCUMULATE_DIP_OR_PIVOT"
            sig_en, sig_zh = f"BUY PULLBACK / PIVOT ({tgt_long_pct:.0f}% {long_sym})", f"回调低吸 / 拐点加仓 ({tgt_long_pct:.0f}% {long_sym})"
            adv_en = f"Bull pullback or 20D SMA reclaim detected ({regime['regime_label_en']}). Set {long_sym} to {tgt_long_pct:.0f}% at 15:50 EST."
            adv_zh = f"触发回调低吸或20日线拐点信号（{regime['regime_label_zh']}），请在 15:50 EST 将 {long_sym} 调整至 {tgt_long_pct:.0f}%。"

        return {
            "as_of_date": regime["as_of_date"],
            "strategy_profile": regime.get("strategy_profile"),
            "strategy_mode": regime["strategy_mode"],
            "market": regime["market"],
            "action_signal": action_signal,
            "signal_label_en": sig_en,
            "signal_label_zh": sig_zh,
            "daily_advice_en": adv_en,
            "daily_advice_zh": adv_zh,
            "regime_code": regime_code,
            "regime_label_en": regime["regime_label_en"],
            "regime_label_zh": regime["regime_label_zh"],
            "target_long_pct": tgt_long_pct,
            "target_gold_pct": tgt_gold_pct,
            "target_cash_pct": tgt_cash_pct,
            "target_short_pct": tgt_short_pct,
            "long_etf": long_sym,
            "gold_etf": gold_sym,
            "cash_etf": cash_sym,
            "gold_sleeve": regime.get("gold_sleeve"),
            "rebalance_required": ticket["rebalance_required"],
            "order_steps": ticket["order_steps"],
            "friction_warnings": ticket["friction_warnings"],
            "execution_clock": clock,
            "total_equity": ticket["total_equity"],
            "pdt_status": ticket["pdt_status"],
            "risk_hardening": regime.get("risk_hardening"),
            "event_guardrail": regime.get("event_guardrail"),
            "vol_throttle": regime.get("vol_throttle"),
            "profit_lock": regime.get("profit_lock"),
            "daily_risk_warning": ticket.get("daily_risk_warning"),
            "mental_reset": ticket.get("mental_reset"),
            "data_freshness": regime.get("data_freshness"),
            "beginner_decision_guide": regime.get("beginner_decision_guide"),
        }

    # ------------------------------------------------------------------
    # Multi-Decade Realistic Leveraged Backtest (Shares _score_sub_strategies)
    # ------------------------------------------------------------------

    @classmethod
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

    @classmethod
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
