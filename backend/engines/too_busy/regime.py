"""_facade().TooBusyEngine regime domain logic."""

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
            ma_spread_pct = ((sma_50 / sma_250) - 1.0) * 100.0 if sma_250 > 0 else 0.0
            if ma_spread_pct < 1.5 and sma_50_slope < -0.5:
                return {
                    "state": "GOLDEN_CONVERGING",
                    "is_golden_cross": True,
                    "is_fast_death_cross": is_fast_death_cross,
                    "label_en": "Golden Cross Converging (50D Falling Toward 250D — Looming Death Cross)",
                    "label_zh": "金叉收口警戒 (50日均线陡峭下压逼近250日年线 · 警惕死叉)",
                }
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

def _score_sub_strategies(
    features: Dict[str, Any],
    mode: str,
    vol_throttle_mode: str = "OFF",
    event_guardrail_enabled: bool = True,
    vol_scale_target: Optional[float] = None,
    block_s3_breakdown: bool = False,
    s4_panic_cap_pct: Optional[float] = None,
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
    sma_50_slope = float(features.get("sma_50_slope_5d_pct") or 0.0)
    trend_cross_state = features.get("trend_cross_state") or (
        "LATE_BULL_BREAKDOWN"
        if (is_golden_cross and c <= sma_250 and (sma_20 <= sma_250 or sma_50_slope < 0.0))
        else ("GOLDEN_INTACT" if (is_golden_cross and c > sma_250) else ("GOLDEN_SHAKEOUT" if is_golden_cross else "DEATH_CROSS"))
    )
    is_late_bull_breakdown = bool(trend_cross_state == "LATE_BULL_BREAKDOWN")
    s3_breakdown_blocked = False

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

    # S3: Bull-Market Pullback (+30% above 250D) & Golden-Cross 250D Shakeout Rebound (+40%),
    # blocked during lagging LATE_BULL_BREAKDOWN when profile enforces block_s3_breakdown.
    if c > sma_250 and c <= sma_50 and (rsi_10 < 40.0 or roc_5 <= -3.5):
        s3_weight, s3_state = 30.0, "ACTIVE"
    elif is_golden_cross and c <= sma_250 and (rsi_10 < 45.0 or (ext_50 <= -6.0 and rsi_10 < 48.0)) and d_roc_5 > 0.0:
        if block_s3_breakdown and is_late_bull_breakdown:
            s3_weight, s3_state = 0.0, "STANDBY"
            s3_breakdown_blocked = True
        else:
            s3_weight, s3_state = 40.0, "ACTIVE"
    else:
        s3_weight, s3_state = 0.0, "STANDBY"

    # S4: Right-side 20D reclaim (+30%), extreme panic capitulation V-bounce (<=50%, capped by profile),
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
        cap_s4 = float(s4_panic_cap_pct) if s4_panic_cap_pct is not None else 50.0
        s4_weight = min(50.0, max(0.0, round(cap_s4 / 10.0) * 10.0))
        s4_state = "ACTIVE" if s4_weight > 0.0 else "STANDBY"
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

    raw_s1_s4_pct = round(float(raw_long_pct), 1)
    if s5_cap_pct is not None and raw_long_pct > s5_cap_pct:
        target_long_pct, s5_state, s5_effect = s5_cap_pct, "ACTIVE_TRIM", f"Trimmed to {int(s5_cap_pct)}%"
    else:
        target_long_pct, s5_state, s5_effect = raw_long_pct, "STANDBY", "No Trim (Trend Healthy)"
    post_s5_long_pct = round(float(target_long_pct), 1)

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
    buffer_50d_triggered = False
    high_vol_near_50d_triggered = False
    declining_50d_slope_triggered = False
    rvol_cap_triggered = False
    vxn_stress_cap_triggered = False

    if mode != "CORE_1X" and c <= sma_50 and not is_panic_flush:
        prev_above_250 = bool(features.get("prev_above_250", True))
        if c > sma_250 and ext_250 < _facade().TooBusyEngine.RECLAIM_250D_BUFFER_PCT and not prev_above_250:
            if target_long_pct > 30.0:
                target_long_pct = 30.0
                buffer_250d_triggered = True
        if rv10_explicit is not None and rv10_explicit >= _facade().TooBusyEngine.BELOW_50D_RVOL_TRIGGER_PCT:
            rvol_cap_pct = max(
                20.0,
                min(50.0, round((_facade().TooBusyEngine.BELOW_50D_VOL_TARGET_NUMERATOR / rv10_explicit) * 10.0) * 10.0),
            )
            if pre_hardening_long_pct > rvol_cap_pct:
                rvol_cap_triggered = True
            if target_long_pct > rvol_cap_pct:
                target_long_pct = rvol_cap_pct
        is_extreme_iv_stress = bool(
            (vxn_level is not None and vxn_level >= _facade().TooBusyEngine.BELOW_50D_EXTREME_VXN_CAP_THRESHOLD)
            or (vix_level is not None and vix_level >= _facade().TooBusyEngine.BELOW_50D_EXTREME_VIX_CAP_THRESHOLD)
        )
        if is_extreme_iv_stress and target_long_pct > _facade().TooBusyEngine.BELOW_50D_EXTREME_VOL_CAP_PCT:
            target_long_pct = _facade().TooBusyEngine.BELOW_50D_EXTREME_VOL_CAP_PCT
            vxn_stress_cap_triggered = True
    elif mode != "CORE_1X" and c > sma_50 and not is_panic_flush:
        eng_cls = _facade().TooBusyEngine
        prev_above_50 = bool(features.get("prev_above_50", True))
        # E1 (H1b): 50D reclaim Day-1 confirmation buffer (< +0.75% -> cap raw at 60%)
        if (not prev_above_50) and ext_50 < eng_cls.RECLAIM_50D_BUFFER_PCT and pre_hardening_long_pct > eng_cls.RECLAIM_50D_CAP_PCT:
            buffer_50d_triggered = True
            target_long_pct = min(target_long_pct, eng_cls.RECLAIM_50D_CAP_PCT)
        # E2 (H2b): Smooth high-vol near-50D transition band (RVol_10 >= 30% & Ext_50 < +1.5% -> cap raw at 60%)
        if (
            rv10_explicit is not None
            and rv10_explicit >= eng_cls.BELOW_50D_RVOL_TRIGGER_PCT
            and ext_50 < eng_cls.NEAR_50D_HIGH_VOL_EXT_PCT
            and pre_hardening_long_pct > eng_cls.NEAR_50D_HIGH_VOL_CAP_PCT
        ):
            high_vol_near_50d_triggered = True
            target_long_pct = min(target_long_pct, eng_cls.NEAR_50D_HIGH_VOL_CAP_PCT)
        # E3: Declining-50D slope gate (5d slope < -0.5% & Ext_50 < +2.5% -> defer S2 turbo, cap raw at 70%)
        if (
            sma_50_slope < eng_cls.DECLINING_50D_SLOPE_THRESHOLD_PCT
            and ext_50 < eng_cls.DECLINING_50D_MAX_EXT_PCT
            and pre_hardening_long_pct > eng_cls.DECLINING_50D_SLOPE_CAP_PCT
        ):
            declining_50d_slope_triggered = True
            target_long_pct = min(target_long_pct, eng_cls.DECLINING_50D_SLOPE_CAP_PCT)

    any_hardening = bool(
        buffer_250d_triggered
        or buffer_50d_triggered
        or high_vol_near_50d_triggered
        or declining_50d_slope_triggered
        or rvol_cap_triggered
        or vxn_stress_cap_triggered
    )
    if any_hardening:
        target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))
    post_hardening_long_pct = float(target_long_pct)

    # Continuous Inverse-Vol Sizing (Vol20 target for active strategy profiles; exempts CORE_1X & panic flush)
    vol_scale_pre_long_pct = float(target_long_pct)
    vol_scale_eff_vol: Optional[float] = None
    vol_scale_factor = 1.0
    vol_scale_triggered = False
    if vol_scale_target is not None and float(vol_scale_target) > 0 and mode != "CORE_1X" and not is_panic_flush:
        rv_eff = rv10_explicit if rv10_explicit is not None else 15.0
        vxn_eff = float(vxn_level) if vxn_level is not None else rv_eff
        eff_vol = max(vxn_eff, float(rv_eff), 12.0)
        vol_scale_eff_vol = round(eff_vol, 2)
        vol_scale_factor = min(1.0, float(vol_scale_target) / eff_vol)
        if vol_scale_factor < 1.0 and target_long_pct > 0.0:
            scaled_long = round((target_long_pct * vol_scale_factor) / 10.0) * 10.0
            if scaled_long < target_long_pct:
                target_long_pct = max(0.0, scaled_long)
                target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))
                vol_scale_triggered = True
    vol_scale_post_long_pct = float(target_long_pct)

    # Active 5D Vertical Snapback Exhaustion Cap (empirically proven -0.323%/d 40Y mean; improves 16Y CAGR/Sharpe/Calmar)
    # Exempts CORE_1X and panic flushes; caps leveraged long exposure <= 30% to prevent peak chasing.
    eng_cls = _facade().TooBusyEngine
    pre_snapback_long_pct = float(target_long_pct)
    snapback_cap_triggered = False
    if (
        mode != "CORE_1X"
        and not is_panic_flush
        and roc_5 >= eng_cls.SNAPBACK_EXHAUSTION_ROC5_PCT
        and rsi_5 >= eng_cls.SNAPBACK_EXHAUSTION_RSI5
        and target_long_pct > eng_cls.SNAPBACK_EXHAUSTION_CAP_PCT
    ):
        target_long_pct = float(eng_cls.SNAPBACK_EXHAUSTION_CAP_PCT)
        target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))
        snapback_cap_triggered = True
    post_snapback_long_pct = float(target_long_pct)

    # Soft-Landing 50D SMA Knife-Edge Taper (±0.35% around 50D SMA when <= 250D SMA & roc_10 > 0)
    # Eliminates 1-point closing-auction cliffs (50% <-> 0%) while preserving immediate 0% crash exits below -0.35%.
    pre_taper_long_pct = float(target_long_pct)
    knife_edge_taper_triggered = False
    if (
        mode != "CORE_1X"
        and not is_panic_flush
        and c <= sma_250
        and abs(ext_50) <= eng_cls.KNIFE_EDGE_50D_BAND_PCT
        and roc_10 > 0.0
    ):
        taper_lvl = float(eng_cls.KNIFE_EDGE_50D_TAPER_PCT)
        if target_long_pct > taper_lvl:
            target_long_pct = taper_lvl
            knife_edge_taper_triggered = True
        elif target_long_pct == 0.0 and c > sma_20:
            target_long_pct = taper_lvl
            knife_edge_taper_triggered = True
        if knife_edge_taper_triggered:
            target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))
    post_taper_long_pct = float(target_long_pct)

    # Opt-in ^VXN / ^VIX Volatility-Regime Sizing Throttle (strictly OFF by default; leveraged tracks only)
    vol_mode = _facade().TooBusyEngine._normalize_vol_throttle_mode(vol_throttle_mode)
    cap_pct: Optional[float] = 60.0 if vol_mode == "CAP_60" else (50.0 if vol_mode == "CAP_50" else None)
    pre_throttle_long_pct = float(target_long_pct)
    vol_throttle_triggered = False
    vol_regime_high = bool(
        (vxn_level is not None and vxn_level >= _facade().TooBusyEngine.VOL_THROTTLE_VXN_THRESHOLD)
        or (vix_level is not None and vix_level >= _facade().TooBusyEngine.VOL_THROTTLE_VIX_THRESHOLD)
    )
    if cap_pct is not None and mode != "CORE_1X" and vol_regime_high and target_long_pct > cap_pct:
        target_long_pct = cap_pct
        target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))
        vol_throttle_triggered = True

    # Rule H3: Enhanced High-Risk Catalyst Guardrail (Tier-1 USD Macro + G7 Central Banks +
    # Algorithmic Market Structure [NDX Annual Reconstitution / Quad Witching] + Escalated Earnings)
    next_events = list(features.get("next_session_high_risk_events") or [])
    intraday_pending_events = list(features.get("intraday_pending_events") or [])
    advisory_events = list(features.get("next_session_advisory_events") or [])
    catalyst_categories = sorted({
        str(e.get("category") or "MACRO_USD")
        for e in next_events
        if isinstance(e, dict)
    })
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
    is_below_250d_bridge_only = bool(s1_weight == 0.0 and c <= sma_250 and c <= sma_50)
    if event_guardrail_enabled and next_events and mode != "CORE_1X":
        recommended_entry_window = "POST_EVENT_0945_ET"
        if is_fragile_regime and not is_panic_flush:
            event_triggered = True
            if is_below_250d_bridge_only:
                event_status = "EVENT_BRIDGE_DEFERRED"
                event_cap_pct = _facade().TooBusyEngine.EVENT_GUARDRAIL_BELOW_250D_BRIDGE_CAP_PCT
                recommended_entry_window = "POST_EVENT_NEXT_SESSION"
            else:
                event_status = "BINARY_EVENT_CAP_ACTIVE"
                event_cap_pct = _facade().TooBusyEngine.EVENT_GUARDRAIL_FRAGILE_CAP_PCT
            if target_long_pct > event_cap_pct:
                target_long_pct = event_cap_pct
            if target_short_pct > event_cap_pct:
                target_short_pct = event_cap_pct
            target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct, 1))
        else:
            event_status = "EVENT_WATCH_ADVISORY"
    elif event_guardrail_enabled and advisory_events and mode != "CORE_1X":
        event_status = "EVENT_WATCH_ADVISORY"

    return {
        "s1_state": s1_state, "s1_weight": s1_weight,
        "s2_state": s2_state, "s2_weight": s2_weight,
        "s3_state": s3_state, "s3_weight": s3_weight, "s3_breakdown_blocked": s3_breakdown_blocked,
        "s4_state": s4_state, "s4_weight": s4_weight,
        "s4_bridge_tier": s4_bridge_tier, "s4_vol_blocked": s4_vol_blocked,
        "s5_state": s5_state, "s5_cap_pct": s5_cap_pct, "s5_effect": s5_effect,
        "s6_weight": s6_weight, "s7_weight": s7_weight,
        "would_allocate_short_pct": would_short_pct,
        "target_long_pct": target_long_pct,
        "target_short_pct": target_short_pct,
        "target_cash_pct": target_cash_pct,
        "risk_hardening_triggered": any_hardening,
        "buffer_250d_triggered": buffer_250d_triggered,
        "buffer_50d_triggered": buffer_50d_triggered,
        "high_vol_near_50d_triggered": high_vol_near_50d_triggered,
        "declining_50d_slope_triggered": declining_50d_slope_triggered,
        "rvol_cap_triggered": rvol_cap_triggered,
        "vxn_stress_cap_triggered": vxn_stress_cap_triggered,
        "rvol_10_explicit": round(rv10_explicit, 2) if rv10_explicit is not None else None,
        "rvol_cap_pct": rvol_cap_pct,
        "raw_s1_s4_pct": raw_s1_s4_pct,
        "post_s5_long_pct": post_s5_long_pct,
        "pre_hardening_long_pct": pre_hardening_long_pct,
        "post_hardening_long_pct": post_hardening_long_pct,
        "vol_throttle_mode": vol_mode,
        "vol_throttle_vxn_level": vxn_level,
        "vol_throttle_vix_level": vix_level,
        "vol_throttle_cap_pct": cap_pct,
        "vol_throttle_triggered": vol_throttle_triggered,
        "pre_throttle_long_pct": pre_throttle_long_pct,
        "vol_scale_target": float(vol_scale_target) if vol_scale_target is not None else None,
        "vol_scale_eff_vol": vol_scale_eff_vol,
        "vol_scale_pre_long_pct": vol_scale_pre_long_pct,
        "vol_scale_post_long_pct": vol_scale_post_long_pct,
        "vol_scale_factor": round(vol_scale_factor, 4),
        "vol_scale_triggered": vol_scale_triggered,
        "snapback_cap_triggered": snapback_cap_triggered,
        "pre_snapback_long_pct": pre_snapback_long_pct,
        "post_snapback_long_pct": post_snapback_long_pct,
        "knife_edge_taper_triggered": knife_edge_taper_triggered,
        "pre_taper_long_pct": pre_taper_long_pct,
        "post_taper_long_pct": post_taper_long_pct,
        "event_guardrail_enabled": bool(event_guardrail_enabled),
        "event_status": event_status,
        "event_triggered": event_triggered,
        "event_cap_pct": event_cap_pct,
        "pre_event_long_pct": pre_event_long_pct,
        "post_event_long_pct": target_long_pct,
        "recommended_entry_window": recommended_entry_window,
        "next_session_events": next_events,
        "intraday_pending_events": intraday_pending_events,
        "advisory_events": advisory_events,
        "catalyst_categories": catalyst_categories,
    }

def _build_decision_waterfall(
    features: Dict[str, Any],
    scores: Dict[str, Any],
    vehicles: Dict[str, Any],
    mode: str,
    is_multi_asset: bool,
    multi_asset_info: Optional[Dict[str, Any]],
    vol_scale_info: Dict[str, Any],
    risk_hardening_info: Dict[str, Any],
    vol_throttle_info: Dict[str, Any],
    event_guardrail_info: Dict[str, Any],
    profit_lock_info: Dict[str, Any],
    target_gold_pct: float,
    target_bond_pct: float,
) -> List[Dict[str, Any]]:
    """
    Constructs a continuous stage-by-stage attribution waterfall connecting S1-S7 rules
    through S5/Hardening, Vol20 scaling, and overlays to the exact final ETF verdict.
    Invariant: step[k].before_pct == step[k-1].after_pct across every equity stage.
    """
    long_sym = str(vehicles.get("long_etf") or "QLD")
    short_sym = str(vehicles.get("short_etf") or "SQQQ")
    gold_sym = str(vehicles.get("gold_etf") or "GLD")
    cash_sym = str(vehicles.get("cash_etf") or "SGOV")
    final_long = round(float(scores["target_long_pct"]), 1)
    final_short = round(float(scores["target_short_pct"]), 1)
    final_cash = round(float(scores["target_cash_pct"]), 1)

    if is_multi_asset:
        ma = multi_asset_info or {}
        eq_brake = bool(ma.get("eq_backwardation_brake"))
        vr = ma.get("vix_term_ratio")
        sec_sym = str(vehicles.get("secondary_etf") or "SPY")
        bond_sym = str(vehicles.get("bond_etf") or "TLT")
        allocs = [r for r in (ma.get("allocations") or []) if float(r.get("weight_pct") or 0.0) > 0.0]
        elig_lbl = ", ".join(f"{r['native_symbol']} {r['weight_pct']:.0f}%" for r in allocs) or f"100% {cash_sym}"
        return [
            {
                "id": "multi_asset_momentum",
                "stage_number": 1,
                "title_en": "Dual Momentum Ranking (QQQ / SPY / GLD / TLT)",
                "title_zh": "跨资产双动量筛选 (QQQ / SPY / GLD / TLT)",
                "before_pct": 0.0,
                "after_pct": final_long,
                "delta_pct": final_long,
                "active": final_long > 0.0,
                "tone": "POSITIVE" if final_long > 0.0 else "NEUTRAL",
                "badge_en": f"Equity {final_long:.0f}%" if final_long > 0.0 else "Equity 0% (Defensive)",
                "badge_zh": f"股指 {final_long:.0f}%" if final_long > 0.0 else "股指 0% (避险防守)",
                "detail_en": f"Top 1M/3M/6M excess-return sleeves passing 200D/100D trend filters: {elig_lbl}.",
                "detail_zh": f"通过 1M/3M/6M 超额动量及 200D/100D 均线门禁的配置：{elig_lbl}。",
            },
            {
                "id": "multi_asset_vol_brake",
                "stage_number": 2,
                "title_en": "Portfolio Vol16 & VIX Term Brake",
                "title_zh": "组合 Vol16 降波与 VIX 倒挂刹车",
                "before_pct": final_long,
                "after_pct": final_long,
                "delta_pct": 0.0,
                "active": eq_brake or final_long > 0.0,
                "tone": "WARNING" if eq_brake else "NEUTRAL",
                "badge_en": f"VIX/VIX3M {vr:.2f} BRAKE" if eq_brake and vr is not None else "Vol16 Sized",
                "badge_zh": f"VIX倒挂 {vr:.2f} 刹车" if eq_brake and vr is not None else "Vol16 波动校准",
                "detail_en": (
                    "VIX/VIX3M >= 1.02 backwardation forced equity sleeves to 0%; rotating into Gold/Bonds/T-Bills."
                    if eq_brake
                    else "Inverse 20D-volatility weights capped at 16% portfolio target vol."
                ),
                "detail_zh": (
                    "VIX/VIX3M >= 1.02 倒挂已强制清零股指，切换黄金/长债/短债防守。"
                    if eq_brake
                    else "按 20日波动率倒数与 16% 组合目标波动率完成风控配比。"
                ),
            },
            {
                "id": "reserve_waterfall",
                "stage_number": 3,
                "title_en": "Final Multi-Asset Verdict (100%)",
                "title_zh": "最终跨资产执行方案 (100%)",
                "before_pct": final_long,
                "after_pct": final_long,
                "delta_pct": 0.0,
                "active": True,
                "tone": "POSITIVE" if final_long > 0.0 else "BRAND",
                "badge_en": f"{final_long:.0f}% Eq + {target_gold_pct:.0f}% Gold + {target_bond_pct:.0f}% Bond + {final_cash:.0f}% Cash",
                "badge_zh": f"{final_long:.0f}%股 + {target_gold_pct:.0f}%金 + {target_bond_pct:.0f}%债 + {final_cash:.0f}%现",
                "detail_en": f"Final split across {long_sym}/{sec_sym}, {gold_sym}, {bond_sym}, and {cash_sym} totals 100.0%.",
                "detail_zh": f"最终配置分布于 {long_sym}/{sec_sym}、{gold_sym}、{bond_sym} 与 {cash_sym}，总计 100.0%。",
            },
        ]

    raw_s1_s4 = round(float(scores.get("raw_s1_s4_pct", scores["pre_hardening_long_pct"])), 1)
    post_hard = round(float(scores["post_hardening_long_pct"]), 1)
    post_vs = round(float(vol_scale_info["post_scale_long_pct"]), 1)

    stack_parts_en: List[str] = []
    stack_parts_zh: List[str] = []
    for sid in ("s1", "s2", "s3", "s4"):
        w_val = float(scores.get(f"{sid}_weight") or 0.0)
        if w_val > 0.0:
            stack_parts_en.append(f"{sid.upper()} (+{int(w_val)}%)")
            stack_parts_zh.append(f"{sid.upper()} (+{int(w_val)}%)")
    stack_lbl = " + ".join(stack_parts_en) if stack_parts_en else "All S1–S4 Standby (0%)"
    stack_lbl_zh = " + ".join(stack_parts_zh) if stack_parts_zh else "S1–S4 全部待命 (0%)"

    s5_active = scores.get("s5_state") == "ACTIVE_TRIM"
    rh_active = bool(risk_hardening_info.get("is_triggered"))
    stage2_active = bool(s5_active or rh_active)
    stage2_parts_en: List[str] = []
    stage2_parts_zh: List[str] = []
    if s5_active:
        stage2_parts_en.append(f"S5 Trim ({scores.get('s5_effect')})")
        stage2_parts_zh.append(f"S5 超涨减仓 ({scores.get('s5_effect')})")
    if rh_active:
        stage2_parts_en.append(str(risk_hardening_info.get("note_en") or "Structural Hardening"))
        stage2_parts_zh.append(str(risk_hardening_info.get("note_zh") or "均线/高波结构限仓"))

    vs_active = bool(vol_scale_info.get("is_triggered"))
    vs_tgt = vol_scale_info.get("target_vol_pct")
    vs_eff = vol_scale_info.get("effective_vol_pct")
    vs_fac = float(vol_scale_info.get("scale_factor") or 1.0)
    if vs_active and vs_tgt is not None and vs_eff is not None:
        vs_badge_en = f"Vol{int(vs_tgt)} ×{vs_fac:.2f} ({int(post_hard)}% → {int(post_vs)}%)"
        vs_badge_zh = f"Vol{int(vs_tgt)} ×{vs_fac:.2f} ({int(post_hard)}% → {int(post_vs)}%)"
    elif vs_tgt is not None:
        vs_badge_en = f"Vol{int(vs_tgt)} Pass (×1.00)"
        vs_badge_zh = f"Vol{int(vs_tgt)} 通过 (×1.00)"
    else:
        vs_badge_en = "1x Core (Unscaled)"
        vs_badge_zh = "1x 核心 (无缩放)"

    ev_active = bool(event_guardrail_info.get("is_triggered"))
    vt_active = bool(vol_throttle_info.get("is_triggered"))
    pl_active = bool(profit_lock_info.get("is_triggered"))
    sb_active = bool(scores.get("snapback_cap_triggered"))
    ke_active = bool(scores.get("knife_edge_taper_triggered"))
    guard_active = bool(ev_active or vt_active or pl_active or sb_active or ke_active)
    guard_tags_en: List[str] = []
    guard_tags_zh: List[str] = []
    if sb_active:
        guard_tags_en.append("5D Snapback Cap (<=30%)")
        guard_tags_zh.append("5日急弹封顶 (<=30%)")
    if ke_active:
        guard_tags_en.append("Knife-Edge ±0.35% Taper (→20%)")
        guard_tags_zh.append("50D刀锋缓冲 (→20%)")
    if vt_active:
        guard_tags_en.append(f"Vol Throttle ({vol_throttle_info.get('mode')})")
        guard_tags_zh.append(f"高波限仓 ({vol_throttle_info.get('mode')})")
    if ev_active:
        guard_tags_en.append(str(event_guardrail_info.get("status") or "Event Cap"))
        guard_tags_zh.append("高危事件限仓")
    if pl_active:
        guard_tags_en.append(f"Profit-Lock ({profit_lock_info.get('stage')})")
        guard_tags_zh.append(f"分段锁利 ({profit_lock_info.get('stage')})")

    steps: List[Dict[str, Any]] = [
        {
            "id": "s1_s4_stack",
            "stage_number": 1,
            "title_en": "S1–S4 Raw Long Stack",
            "title_zh": "S1–S4 多头规则汇总",
            "before_pct": 0.0,
            "after_pct": raw_s1_s4,
            "delta_pct": raw_s1_s4,
            "active": raw_s1_s4 > 0.0,
            "tone": "POSITIVE" if raw_s1_s4 > 0.0 else "NEUTRAL",
            "badge_en": stack_lbl,
            "badge_zh": stack_lbl_zh,
            "detail_en": f"Additive S1–S4 long score before risk overlays = {raw_s1_s4:.0f}% {long_sym}.",
            "detail_zh": f"叠加 S1–S4 原始多头信号（未扣风控前）= {raw_s1_s4:.0f}% {long_sym}。",
        },
        {
            "id": "s5_and_hardening",
            "stage_number": 2,
            "title_en": "S5 Trim & 50D/250D Hardening",
            "title_zh": "S5 超涨与均线/波动加固",
            "before_pct": raw_s1_s4,
            "after_pct": post_hard,
            "delta_pct": round(post_hard - raw_s1_s4, 1),
            "active": stage2_active,
            "tone": "WARNING" if stage2_active else "NEUTRAL",
            "badge_en": (
                f"Capped {int(raw_s1_s4)}% → {int(post_hard)}%"
                if post_hard < raw_s1_s4
                else ("Active (No Cut)" if stage2_active else "Clear (Pass-Through)")
            ),
            "badge_zh": (
                f"限仓 {int(raw_s1_s4)}% → {int(post_hard)}%"
                if post_hard < raw_s1_s4
                else ("已检查" if stage2_active else "通过 (无衰减)")
            ),
            "detail_en": " ".join(stage2_parts_en) if stage2_parts_en else "No S5 velocity overheat or 50D/250D structural cap triggered.",
            "detail_zh": " ".join(stage2_parts_zh) if stage2_parts_zh else "未触发 S5 超涨减速或 50D/250D 均线波动率限仓。",
        },
        {
            "id": "vol_scale",
            "stage_number": 3,
            "title_en": f"Continuous Vol{int(vs_tgt or 20)} Sizing",
            "title_zh": f"Vol{int(vs_tgt or 20)} 连续波动率缩放",
            "before_pct": post_hard,
            "after_pct": post_vs,
            "delta_pct": round(post_vs - post_hard, 1),
            "active": vs_active,
            "tone": "BRAND" if vs_active else "NEUTRAL",
            "badge_en": vs_badge_en,
            "badge_zh": vs_badge_zh,
            "detail_en": str(vol_scale_info["note_en"]),
            "detail_zh": str(vol_scale_info["note_zh"]),
        },
        {
            "id": "guards_overlay",
            "stage_number": 4,
            "title_en": "Event / Vol Throttle / Profit-Lock",
            "title_zh": "事件护盾 / 高波限仓 / 锁利",
            "before_pct": post_vs,
            "after_pct": final_long,
            "delta_pct": round(final_long - post_vs, 1),
            "active": guard_active,
            "tone": "BRAND" if guard_active else "NEUTRAL",
            "badge_en": (" + ".join(guard_tags_en) + f" → {int(final_long)}%") if guard_active else "Clear (Pass-Through)",
            "badge_zh": (" + ".join(guard_tags_zh) + f" → {int(final_long)}%") if guard_active else "护盾放行 (无额外限仓)",
            "detail_en": (
                f"Overlays adjusted {long_sym} from {int(post_vs)}% to {int(final_long)}%."
                if guard_active
                else "Event Guard, Vol Throttle, and Profit-Lock left allocation unchanged."
            ),
            "detail_zh": (
                f"事件/波动率/止盈叠加机制将 {long_sym} 由 {int(post_vs)}% 调整至 {int(final_long)}%。"
                if guard_active
                else "事件护盾、高波限仓与分段锁利均未改动目标仓位。"
            ),
        },
    ]

    if mode == "TOO_BUSY_DUAL" and (final_short > 0.0 or scores.get("s6_weight", 0.0) > 0.0 or scores.get("s7_weight", 0.0) > 0.0):
        steps.append({
            "id": "short_sleeve",
            "stage_number": len(steps) + 1,
            "title_en": "S6–S7 Tactical Bear Shorts",
            "title_zh": "S6–S7 熊市战术做空",
            "before_pct": final_long,
            "after_pct": final_long,
            "delta_pct": 0.0,
            "active": final_short > 0.0,
            "tone": "BRAND" if final_short > 0.0 else "NEUTRAL",
            "badge_en": f"+{int(final_short)}% {short_sym}" if final_short > 0.0 else f"0% {short_sym}",
            "badge_zh": f"+{int(final_short)}% {short_sym}" if final_short > 0.0 else f"0% {short_sym}",
            "detail_en": f"Confirmed Death Cross with 0% Long unlocks {int(final_short)}% {short_sym}.",
            "detail_zh": f"确认宏观死叉且多头清零后激活 {int(final_short)}% {short_sym}。",
        })

    verdict_parts = []
    if final_long > 0.0:
        verdict_parts.append(f"{int(final_long)}% {long_sym}")
    if final_short > 0.0:
        verdict_parts.append(f"{int(final_short)}% {short_sym}")
    if target_gold_pct > 0.0:
        verdict_parts.append(f"{int(target_gold_pct)}% {gold_sym}")
    if final_cash > 0.0 or not verdict_parts:
        verdict_parts.append(f"{int(final_cash)}% {cash_sym}")
    verdict_str = " + ".join(verdict_parts)

    steps.append({
        "id": "reserve_waterfall",
        "stage_number": len(steps) + 1,
        "title_en": "Final Action Verdict (100%)",
        "title_zh": "今日最终执行方案 (100%)",
        "before_pct": final_long,
        "after_pct": final_long,
        "delta_pct": 0.0,
        "active": True,
        "tone": "POSITIVE" if final_long > 0.0 else ("BRAND" if final_short > 0.0 else "NEUTRAL"),
        "badge_en": verdict_str,
        "badge_zh": verdict_str,
        "detail_en": (
            f"Unencumbered reserve ({int(100.0 - final_long - final_short)}%) parks into "
            f"{f'{int(target_gold_pct)}% {gold_sym} + ' if target_gold_pct > 0 else ''}{int(final_cash)}% {cash_sym}."
        ),
        "detail_zh": (
            f"剩余防御资金 ({int(100.0 - final_long - final_short)}%) 自动泊入 "
            f"{f'{int(target_gold_pct)}% {gold_sym} + ' if target_gold_pct > 0 else ''}{int(final_cash)}% {cash_sym}。"
        ),
    })
    return steps


def _build_eod_advisory_context(
    features: Dict[str, Any],
    tnx_level: Optional[float] = None,
    dxy_level: Optional[float] = None,
    vix_term_ratio: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Display-only EOD cross-asset macro stress & 5D vertical snapback exhaustion context.
    Never mutates target_long_pct or automated rebalance execution.
    """
    tnx_v = round(float(tnx_level), 2) if tnx_level is not None else None
    dxy_v = round(float(dxy_level), 2) if dxy_level is not None else None
    vr_v = round(float(vix_term_ratio), 3) if vix_term_ratio is not None else None
    roc_5 = float(features.get("roc_5_pct") or 0.0)
    rsi_5 = float(features.get("rsi_5") or 50.0)

    warnings: List[Dict[str, str]] = []
    macro_headwind = False
    snapback_exhaustion = False

    if tnx_v is not None and tnx_v >= 4.75:
        macro_headwind = True
        is_sev = tnx_v >= 5.0
        warnings.append({
            "code": "TNX_YIELD_STRESS",
            "severity": "HIGH" if is_sev else "MEDIUM",
            "badge_en": f"10Y YIELD {tnx_v:.2f}%",
            "badge_zh": f"10Y 美债 {tnx_v:.2f}%",
            "note_en": (
                f"10Y Treasury yield ({tnx_v:.2f}%) breached the {'5.00% severe' if is_sev else '4.75% elevated'} valuation-headwind zone."
            ),
            "note_zh": (
                f"10年期美债收益率 ({tnx_v:.2f}%) 触及 {'5.00% 高压' if is_sev else '4.75% 偏高'} 估值压制区。"
            ),
        })
    if dxy_v is not None and dxy_v >= 105.0:
        macro_headwind = True
        warnings.append({
            "code": "DXY_STRESS",
            "severity": "MEDIUM",
            "badge_en": f"DXY {dxy_v:.1f}",
            "badge_zh": f"美元指数 {dxy_v:.1f}",
            "note_en": f"US Dollar Index ({dxy_v:.2f} >= 105.0) signals tighter global USD liquidity.",
            "note_zh": f"美元指数 ({dxy_v:.2f} >= 105.0) 处于强势紧缩区间，压制风险资产。",
        })
    if vr_v is not None and vr_v >= 1.0:
        macro_headwind = True
        warnings.append({
            "code": "VIX_BACKWARDATION",
            "severity": "HIGH" if vr_v >= 1.05 else "MEDIUM",
            "badge_en": f"VIX/VIX3M {vr_v:.2f}",
            "badge_zh": f"VIX 倒挂 {vr_v:.2f}",
            "note_en": f"VIX term structure inverted ({vr_v:.2f} >= 1.00): near-term fear exceeds 3M implied vol.",
            "note_zh": f"VIX 期限结构倒挂 ({vr_v:.2f} >= 1.00)：短期避险需求高于3个月预期波动。",
        })
    if roc_5 >= 6.0 and rsi_5 >= 75.0:
        snapback_exhaustion = True
        warnings.append({
            "code": "SNAPBACK_EXHAUSTION",
            "severity": "MEDIUM",
            "badge_en": f"5D SNAPBACK ({roc_5:+.1f}% · RSI5 {rsi_5:.0f})",
            "badge_zh": f"5日急弹警戒 ({roc_5:+.1f}% · RSI5 {rsi_5:.0f})",
            "note_en": (
                f"Extended 5D snapback (^NDX {roc_5:+.2f}%, RSI_5 {rsi_5:.1f}) — vulnerable to overnight mean-reversion shocks (display only)."
            ),
            "note_zh": (
                f"5日短线急涨 ({roc_5:+.2f}%，RSI_5 {rsi_5:.1f}) — 易受盘后利空触发回吐（仅提示，不自动改仓）。"
            ),
        })

    if warnings:
        summary_en = "Display-only caution (does not auto-resize): " + " · ".join(w["note_en"] for w in warnings)
        summary_zh = "仅风险提示（不自动改仓）：" + " · ".join(w["note_zh"] for w in warnings)
    else:
        summary_en = "No cross-asset macro headwind or 5D snapback exhaustion flags active."
        summary_zh = "跨资产宏观压力与 5日急弹警示均未触发。"

    return {
        "display_only": True,
        "has_warnings": bool(warnings),
        "tnx_level": tnx_v,
        "dxy_level": dxy_v,
        "vix_term_ratio": vr_v,
        "macro_headwind_triggered": macro_headwind,
        "snapback_exhaustion_triggered": snapback_exhaustion,
        "warnings": warnings,
        "summary_en": summary_en,
        "summary_zh": summary_zh,
    }


def _compute_continuous_model_state(
    cls,
    bars: List[Tuple[str, float]],
    strategy_mode: str = "TOO_BUSY_LONG_ONLY",
    vol_throttle_mode: str = "OFF",
    strategy_profile: Optional[str] = None,
    vxn_map: Optional[Dict[str, float]] = None,
    vix_map: Optional[Dict[str, float]] = None,
    live_target_long_pct: Optional[float] = None,
    long_etf: str = "QQU.TO",
) -> Optional[Dict[str, Any]]:
    """
    Replays trailing ~60 daily bars through _score_sub_strategies + profile hysteresis/defensive-exit
    rules to expose what a continuous systematic follower holds today vs the fresh raw target.
    Prevents cold-start lump-sum chasing when continuous exposure is materially lower (e.g. 20% vs 50%).
    """
    if len(bars) < 260:
        return None
    profile_cfg = cls.resolve_strategy_profile(strategy_profile)
    if profile_cfg is not None and profile_cfg.get("is_multi_asset"):
        return None
    mode = cls._normalize_mode(strategy_mode)
    if profile_cfg is not None:
        mode = mode if (profile_cfg.get("allow_dual_override") and mode == "TOO_BUSY_DUAL") else profile_cfg["default_strategy_mode"]
    vol_mode = cls._normalize_vol_throttle_mode(vol_throttle_mode)
    hyst_pct = float(profile_cfg.get("default_hysteresis_pct", 15.0)) if profile_cfg else 15.0
    hyst = hyst_pct / 100.0
    def_step = float(profile_cfg.get("defensive_exit_step_pct", 20.0)) / 100.0 if profile_cfg else 0.20
    vol_scale_target = profile_cfg.get("vol_scale_target") if profile_cfg else None
    block_s3 = bool(profile_cfg.get("block_s3_breakdown", False)) if profile_cfg else False
    s4_cap = profile_cfg.get("s4_panic_cap_pct") if profile_cfg else None

    tail = bars[-320:]
    dates = [b[0] for b in tail]
    closes = [b[1] for b in tail]
    if len(closes) < 256:
        return None
    rsi5_s = cls._compute_wilder_rsi_series(closes, 5)
    rsi10_s = cls._compute_wilder_rsi_series(closes, 10)
    ema10_s = cls._compute_ema_series(closes, 10)
    rvol10_s = cls._compute_rvol_series(closes, 10)
    vxn_m = vxn_map or {}
    vix_m = vix_map or {}

    prev_w = 0.0
    last_trade_date: Optional[str] = None
    last_raw_pct = 0.0
    start_idx = max(255, len(closes) - 60)
    for idx in range(start_idx, len(closes)):
        c = closes[idx]
        d_str = dates[idx]
        w20 = closes[idx - 19 : idx + 1]
        sma_20 = sum(w20) / 20.0
        sma_50 = sum(closes[idx - 49 : idx + 1]) / 50.0
        prev_sma_50 = sum(closes[idx - 50 : idx]) / 50.0
        sma_50_p5 = sum(closes[idx - 54 : idx - 4]) / 50.0
        sma_50_slp = ((sma_50 / sma_50_p5) - 1.0) * 100.0 if sma_50_p5 > 0 else 0.0
        sma_250 = sum(closes[idx - 249 : idx + 1]) / 250.0
        prev_sma_250 = sum(closes[idx - 250 : idx]) / 250.0
        std_20 = math.sqrt(max(1e-9, sum((x - sma_20) ** 2 for x in w20) / 20.0))
        roc_5 = ((c / closes[idx - 5]) - 1.0) * 100.0
        roc_5_p = ((closes[idx - 5] / closes[idx - 10]) - 1.0) * 100.0
        feat = {
            "current_close": c,
            "prev_above_250": bool(closes[idx - 1] > prev_sma_250),
            "prev_above_50": bool(closes[idx - 1] > prev_sma_50),
            "sma_50_slope_5d_pct": round(sma_50_slp, 3),
            "ema_10": ema10_s[idx],
            "sma_20": sma_20,
            "sma_50": sma_50,
            "sma_250": sma_250,
            "ext_50_pct": ((c / sma_50) - 1.0) * 100.0,
            "ext_250_pct": ((c / sma_250) - 1.0) * 100.0,
            "roc_1_pct": ((c / closes[idx - 1]) - 1.0) * 100.0,
            "roc_5_pct": roc_5,
            "roc_10_pct": ((c / closes[idx - 10]) - 1.0) * 100.0,
            "roc_20_pct": ((c / closes[idx - 20]) - 1.0) * 100.0,
            "d_roc_5_pct": roc_5 - roc_5_p,
            "z_bb_20": (c - sma_20) / std_20,
            "rsi_5": rsi5_s[idx],
            "rsi_10": rsi10_s[idx],
            "rvol_10_pct": rvol10_s[idx],
            "vxn_level": vxn_m.get(d_str),
            "vix_level": vix_m.get(d_str),
        }
        sc = cls._score_sub_strategies(
            feat,
            mode=mode,
            vol_throttle_mode=vol_mode,
            event_guardrail_enabled=False,
            vol_scale_target=vol_scale_target,
            block_s3_breakdown=block_s3,
            s4_panic_cap_pct=s4_cap,
        )
        raw_w = float(sc["target_long_pct"]) / 100.0
        last_raw_pct = float(sc["target_long_pct"])
        is_safety_zero = (raw_w == 0.0 and prev_w > 0.0)
        is_def_cut = ((prev_w - raw_w) >= def_step - 1e-9) and (prev_w > 0.0)
        eff_w = raw_w
        if not (is_safety_zero or is_def_cut):
            if abs(raw_w - prev_w) < hyst:
                eff_w = prev_w
        if abs(eff_w - prev_w) >= 0.05:
            last_trade_date = d_str
        prev_w = eff_w

    cont_pct = round(prev_w * 100.0, 1)
    raw_ref = round(float(live_target_long_pct), 1) if live_target_long_pct is not None else round(last_raw_pct, 1)
    div_pct = round(raw_ref - cont_pct, 1)
    is_div = abs(div_pct) >= 10.0

    if is_div and raw_ref > cont_pct:
        note_en = (
            f"Continuous follower holds {int(cont_pct)}% {long_etf} (within {int(hyst_pct)}% hysteresis band since {last_trade_date or 'recent rebalance'}), "
            f"whereas fresh raw target reads {int(raw_ref)}%. Avoid lump-sum chasing above the continuous anchor."
        )
        note_zh = (
            f"连续实盘跟随模型当前仅持有 {int(cont_pct)}% {long_etf}（自 {last_trade_date or '上次调仓'} 以来处于 {int(hyst_pct)}% 迟滞过滤带内），"
            f"而空仓原始目标读数为 {int(raw_ref)}%。新开仓建议参考连续锚位分批试探，避免高位一步重仓。"
        )
    else:
        note_en = f"Continuous follower ({int(cont_pct)}% {long_etf}) is aligned with today's live target ({int(raw_ref)}%)."
        note_zh = f"连续实盘跟随模型 ({int(cont_pct)}% {long_etf}) 与今日实时目标 ({int(raw_ref)}%) 保持一致。"

    return {
        "continuous_long_pct": cont_pct,
        "raw_target_long_pct": raw_ref,
        "hysteresis_pct": round(hyst_pct, 1),
        "divergence_pct": div_pct,
        "is_divergent": is_div,
        "last_trade_date": last_trade_date,
        "note_en": note_en,
        "note_zh": note_zh,
    }


def _compute_regime_consensus(
    cls,
    features: Dict[str, Any],
    active_long_pct: float,
    multi_asset_state: Optional[Dict[str, Any]] = None,
    macro_advisory: Optional[Dict[str, Any]] = None,
    long_etf: str = "QQU.TO",
    cash_etf: str = "CBIL.TO",
) -> Dict[str, Any]:
    """
    Cross-Profile Regime Consensus comparing active tactical sleeve vs Multi-Asset 1x Dual Momentum,
    200D SMA structural trend, and 3M/6M momentum so users never miss hidden model divergence.
    """
    c = float(features.get("current_close") or 0.0)
    sma_200 = features.get("sma_200")
    is_above_200d = bool(c > float(sma_200)) if (sma_200 is not None and float(sma_200) > 0) else bool(features.get("is_above_250d", True))
    roc_63 = features.get("roc_63_pct")
    roc_126 = features.get("roc_126_pct")
    neg_med_mom = bool(roc_63 is not None and roc_126 is not None and float(roc_63) < 0.0 and float(roc_126) < 0.0)
    macro_hw = bool((macro_advisory or {}).get("macro_headwind_triggered"))

    if multi_asset_state is not None:
        ma_eq = round(float(multi_asset_state.get("target_equity_pct") or 0.0), 1)
        ma_cash = round(float(multi_asset_state.get("target_cash_pct") or 0.0), 1)
        ma_source = "MULTI_ASSET_LIVE"
    else:
        # Lightweight deterministic proxy when evaluate_from_features is called without live Multi-Asset state
        ma_eq = 75.0 if (is_above_200d and not neg_med_mom) else 0.0
        ma_cash = round(100.0 - ma_eq, 1)
        ma_source = "FEATURE_PROXY"

    act_eq = round(float(active_long_pct), 1)
    if act_eq >= 30.0 and (ma_eq == 0.0 or (not is_above_200d and neg_med_mom)):
        state = "SPLIT_CAUTION"
        label_en = "SPLIT REGIME — CAUTION"
        label_zh = "跨模型分歧 · 谨慎控仓"
        note_en = (
            f"Tactical sleeve reads {int(act_eq)}% {long_etf}, while Multi-Asset 1x Dual Momentum sits at {int(ma_eq)}% Equity / {int(ma_cash)}% {cash_etf}"
            f"{' (NDX below 200D SMA)' if not is_above_200d else ''}"
            f"{' & Macro yield/vol headwind active' if macro_hw else ''}. Respect pilot sizing & 50D support."
        )
        note_zh = (
            f"战术引擎读数为 {int(act_eq)}% {long_etf}，但多资产 1x 双动量模型处于 {int(ma_eq)}% 股指 / {int(ma_cash)}% {cash_etf} 避险状态"
            f"{'（纳指仍在200日均线下方）' if not is_above_200d else ''}"
            f"{'且宏观利率/波动压力激活' if macro_hw else ''}。建议以试探轻仓为主，严守50日线底线。"
        )
    elif act_eq >= 40.0 and ma_eq > 0.0 and is_above_200d:
        state = "ALIGNED_BULL"
        label_en = "ALIGNED RISK-ON"
        label_zh = "跨模型共振 · 多头一致"
        note_en = f"Both tactical ({int(act_eq)}% {long_etf}) and Multi-Asset 1x ({int(ma_eq)}% Equity) agree above 200D SMA."
        note_zh = f"战术引擎 ({int(act_eq)}% {long_etf}) 与多资产 1x 双动量 ({int(ma_eq)}% 股指) 在 200日均线上方形成多头共振。"
    elif act_eq <= 20.0 and ma_eq == 0.0:
        state = "ALIGNED_DEFENSIVE"
        label_en = "ALIGNED DEFENSIVE SHIELD"
        label_zh = "跨模型共振 · 防守避险"
        note_en = f"Both tactical ({int(act_eq)}% {long_etf}) and Multi-Asset 1x (0% Equity / {int(ma_cash)}% {cash_etf}) prioritize capital preservation."
        note_zh = f"战术引擎 ({int(act_eq)}% {long_etf}) 与多资产 1x (0% 股指 / {int(ma_cash)}% {cash_etf}) 一致以资本保全为主。"
    else:
        state = "TRANSITION_MIXED"
        label_en = "TRANSITION / MIXED"
        label_zh = "过渡震荡 · 信号分化"
        note_en = f"Tactical {int(act_eq)}% {long_etf} vs Multi-Asset 1x {int(ma_eq)}% Equity — intermediate trend transitioning."
        note_zh = f"战术仓位 {int(act_eq)}% {long_etf} 对照多资产 1x {int(ma_eq)}% 股指 — 中期趋势处于过渡观察区。"

    return {
        "state": state,
        "label_en": label_en,
        "label_zh": label_zh,
        "active_equity_pct": act_eq,
        "multi_asset_equity_pct": ma_eq,
        "multi_asset_cash_pct": ma_cash,
        "is_above_200d": is_above_200d,
        "negative_medium_momentum": neg_med_mom,
        "macro_headwind_active": macro_hw,
        "source": ma_source,
        "note_en": note_en,
        "note_zh": note_zh,
    }


def _classify_market_regime(features: Dict[str, Any], scores: Dict[str, Any]) -> Tuple[str, str, str]:
    """Returns (regime_code, regime_label_en, regime_label_zh) from trend averages & S4/S5 states."""
    c, sma_50, sma_250 = float(features["current_close"]), float(features["sma_50"]), float(features["sma_250"])

    if scores.get("knife_edge_taper_triggered"):
        return (
            "KNIFE_EDGE_50D_TAPER",
            "50D SMA Knife-Edge Zone (±0.35% — Soft-Landing 20% Buffer)",
            "50日均线刀锋震荡带（±0.35% 缓冲软着陆至 20%）",
        )
    if c > sma_250 and c > sma_50:
        if scores["s5_state"] == "ACTIVE_TRIM":
            return ("BULL_OVEREXTENDED_TRIM", "Bull Overextended (Velocity Trim to 30%–60%)", "牛市超涨减速（速率衰减降仓锁利至 30%–60%）")
        return ("PRIMARY_BULL_EXPANSION", "Primary Bull Expansion (Above 50D & 250D SMA)", "主升浪牛市趋势（站稳 50日 与 250日均线上方）")
    if c > sma_250 and c <= sma_50:
        return ("BULL_PULLBACK_ACCUMULATION", "Bull Pullback Zone (Above 250D SMA, Dip Below 50D)", "牛市回调蓄势区（250日均线上方，回踩50日均线低吸）")
    if c <= sma_250 and c > sma_50:
        prev_above_250 = bool(features.get("prev_above_250", False))
        roc_5 = float(features.get("roc_5_pct") or 0.0)
        d_roc_5 = float(features.get("d_roc_5_pct") or 0.0)
        if prev_above_250 or roc_5 <= 0.0 or d_roc_5 < -2.0:
            return (
                "POST_250D_ROLLOVER_WATCH",
                "250D Breakdown Watch (Holding Above 50D Support — Momentum Cooling)",
                "250日年线破位警戒（回踩50日线支撑 · 动量转弱）",
            )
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
    multi_asset_state: Optional[Dict[str, Any]] = None,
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
    is_multi_asset = bool(profile_cfg and profile_cfg.get("is_multi_asset"))
    scores = cls._score_sub_strategies(
        features,
        mode,
        vol_throttle_mode=vol_mode,
        event_guardrail_enabled=event_guardrail_enabled,
        vol_scale_target=eff_vol_scale,
        block_s3_breakdown=bool(profile_cfg.get("block_s3_breakdown", False)) if profile_cfg is not None else False,
        s4_panic_cap_pct=profile_cfg.get("s4_panic_cap_pct") if profile_cfg is not None else None,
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
    target_bond_pct = 0.0
    target_secondary_pct = 0.0
    target_primary_long_pct = float(scores["target_long_pct"])
    gold_sleeve: Optional[Dict[str, Any]] = None
    multi_asset_info: Optional[Dict[str, Any]] = None
    if is_multi_asset:
        ma_res = multi_asset_state or cls.compute_multi_asset_allocation(
            market=market,
            use_live=False,
            target_vol_pct=float(profile_cfg.get("vol_scale_target") or 16.0),
        )
        multi_asset_info = ma_res
        alloc_by_sym = {row["symbol"]: float(row.get("weight_pct") or 0.0) for row in (ma_res.get("allocations") or [])}
        target_primary_long_pct = round(alloc_by_sym.get("QQQ", 0.0), 1)
        target_secondary_pct = round(alloc_by_sym.get("SPY", 0.0), 1)
        target_gold_pct = round(float(ma_res.get("target_gold_pct") or 0.0), 1)
        target_bond_pct = round(float(ma_res.get("target_bond_pct") or 0.0), 1)
        scores["target_long_pct"] = round(float(ma_res.get("target_equity_pct") or 0.0), 1)
        scores["target_short_pct"] = 0.0
        scores["target_cash_pct"] = round(float(ma_res.get("target_cash_pct") or 0.0), 1)
        gold_sym = str(vehicles.get("gold_etf") or "GLD")
        g_row = next((r for r in (ma_res.get("allocations") or []) if r.get("symbol") == "GLD"), {})
        gold_on = bool(g_row.get("eligible", False))
        gold_sleeve = {
            "symbol": gold_sym,
            "reference_symbol": "GLD",
            "trend_on": gold_on,
            "target_gold_pct": target_gold_pct,
            "idle_cap_pct": float(g_row.get("max_cap_pct") or 45.0),
            "price": None,
            "sma_20": None,
            "sma_100": None,
            "source": "MULTI_ASSET_DUAL_MOMENTUM",
            "note_en": f"Cross-Asset Dual Momentum + Vol16 sleeve assigns {target_gold_pct:.0f}% to {gold_sym} and {target_bond_pct:.0f}% to {vehicles.get('bond_etf', 'TLT')}.",
            "note_zh": f"跨资产双动量 + Vol16 策略当前配置 {target_gold_pct:.0f}% {gold_sym} 黄金与 {target_bond_pct:.0f}% {vehicles.get('bond_etf', 'TLT')} 长债。",
        }
    elif profile_cfg is not None:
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
    h_buf50 = bool(scores.get("buffer_50d_triggered"))
    h_hv50 = bool(scores.get("high_vol_near_50d_triggered"))
    h_slope50 = bool(scores.get("declining_50d_slope_triggered"))
    h_rvol = bool(scores["rvol_cap_triggered"])
    h_vxn_stress = bool(scores.get("vxn_stress_cap_triggered"))
    h_trig = bool(scores["risk_hardening_triggered"])
    h_pre = scores["pre_hardening_long_pct"]
    h_post = scores["post_hardening_long_pct"]
    h_rv10 = scores["rvol_10_explicit"]
    h_slope_val = float(features.get("sma_50_slope_5d_pct") or 0.0)
    h_reasons_en, h_reasons_zh = [], []
    if h_buf:
        h_reasons_en.append(f"250D reclaim unconfirmed (< +{cls.RECLAIM_250D_BUFFER_PCT:.2f}% / 1d probe)")
        h_reasons_zh.append(f"250日线首日微幅突破尚待确认 (< +{cls.RECLAIM_250D_BUFFER_PCT:.2f}%)")
    if h_buf50:
        h_reasons_en.append(f"50D reclaim Day-1 probe (< +{cls.RECLAIM_50D_BUFFER_PCT:.2f}%, cap 60% raw)")
        h_reasons_zh.append(f"50日线首日微幅突破尚待确认 (< +{cls.RECLAIM_50D_BUFFER_PCT:.2f}%，原始上限 60%)")
    if h_hv50 and h_rv10 is not None:
        h_reasons_en.append(f"High-vol near-50D band (RVol_10 {h_rv10:.1f}% >= 30% & Ext_50 < +1.5%, cap 60% raw)")
        h_reasons_zh.append(f"50日线附近高波过渡带 (10日波动率 {h_rv10:.1f}% >= 30% 且偏离 < +1.5%，原始上限 60%)")
    if h_slope50:
        h_reasons_en.append(f"50D SMA still declining ({h_slope_val:+.2f}%/5d < -0.5%, S2 turbo deferred -> cap 70% raw)")
        h_reasons_zh.append(f"50日均线仍陡峭下行 ({h_slope_val:+.2f}%/5日 < -0.5%，暂缓 S2 加速 -> 原始上限 70%)")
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
        "buffer_50d_triggered": h_buf50,
        "high_vol_near_50d_triggered": h_hv50,
        "declining_50d_slope_triggered": h_slope50,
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
    intraday_pending = scores.get("intraday_pending_events") or []
    adv_list = scores.get("advisory_events") or []
    cat_list = scores.get("catalyst_categories") or []
    # Pick category-diverse headline events (e.g. BoJ + NDX Reconstitution) before filling up to 3 items
    picked_evs: List[Dict[str, Any]] = []
    seen_cats = set()
    for e in ev_list:
        cat = str(e.get("category") or "MACRO_USD")
        if cat not in seen_cats:
            picked_evs.append(e)
            seen_cats.add(cat)
    for e in ev_list:
        if len(picked_evs) >= 3:
            break
        if e not in picked_evs:
            picked_evs.append(e)
    ev_names = ", ".join(f"{e.get('title')} ({e.get('time_et', '08:30')} ET)" for e in picked_evs[:3])
    intraday_names = ", ".join(f"{e.get('title')} ({e.get('time_et', '14:00')} ET)" for e in intraday_pending[:3])
    adv_names = ", ".join(f"{e.get('title')} ({e.get('time_et', '16:30')} ET)" for e in adv_list[:3])
    ev_date = features.get("next_session_date_et") or (ev_list[0].get("date_et") if ev_list else None)
    cal_source = str(features.get("calendar_source") or "DETERMINISTIC_OFFLINE")
    cal_verified = bool(features["calendar_verified"]) if "calendar_verified" in features else (cal_source not in ("UNAVAILABLE", "STATIC_FALLBACK"))
    ev_status_out = scores["event_status"]
    has_struct_cat = "MARKET_STRUCTURE" in cat_list
    has_g7_cat = "CENTRAL_BANK_G7" in cat_list

    if scores["event_triggered"]:
        src_hint_en = " [Static Tier-1 Schedule Fallback — Live Feed Offline]" if not cal_verified else ""
        src_hint_zh = " [内置一级日程兜底 — 实时日历暂离线]" if not cal_verified else ""
        if ev_status_out == "EVENT_BRIDGE_DEFERRED":
            cat_hdr_en = (
                "HIGH-RISK CATALYST BRIDGE DEFER"
                if (has_struct_cat or has_g7_cat)
                else "BINARY EVENT BRIDGE DEFER"
            )
            cat_hdr_zh = (
                "高风险事件/结构调仓日 · 暂停弱势反抽建仓"
                if (has_struct_cat or has_g7_cat)
                else "宏观重磅事件 · 暂停弱势反抽建仓"
            )
            ev_note_en = (
                f"{cat_hdr_en} ({ev_date or 'Next Session'}: {ev_names}): ^NDX remains below both 50D & 250D SMAs (tactical bridge only) — "
                f"deferred {vehicles['long_etf']} probe from {int(scores['pre_event_long_pct'])}% to 0% (100% {vehicles['cash_etf']}). "
                f"Re-evaluate after event/rebalance clears.{src_hint_en}"
            )
            ev_note_zh = (
                f"{cat_hdr_zh} ({ev_date or '下一交易日'}: {ev_names})：^NDX 仍位于 50日与250日均线下方（仅弱势过渡反抽），"
                f"{vehicles['long_etf']} 试探仓位由 {int(scores['pre_event_long_pct'])}% 暂缓至 0%（保持 100% {vehicles['cash_etf']} 避险），待事件/调仓落地后再评估。{src_hint_zh}"
            )
        else:
            ev_note_en = (
                f"BINARY MACRO EVENT CAP ({ev_date or 'Next Session'}: {ev_names}): Fragile setup (<50D SMA / elevated vol) — "
                f"capped {vehicles['long_etf']} overnight at {int(scores['post_event_long_pct'])}% (from {int(scores['pre_event_long_pct'])}%). "
                f"Hold/trim at 15:50 ET; wait for 09:45–10:00 ET post-print confirmation before sizing up.{src_hint_en}"
            )
            ev_note_zh = (
                f"宏观重磅事件过夜限仓 ({ev_date or '下一交易日'}: {ev_names})：当前处于 50日线下/高波脆弱期，"
                f"{vehicles['long_etf']} 过夜仓位硬封顶 {int(scores['post_event_long_pct'])}%（原 {int(scores['pre_event_long_pct'])}%）。"
                f"15:50 ET 保守轻仓过夜，待明日 09:45–10:00 ET 事件落地企稳后再评估加仓。{src_hint_zh}"
            )
    elif ev_status_out == "EVENT_WATCH_ADVISORY":
        if ev_list:
            ev_note_en = (
                f"High-Risk Catalyst Watch ({ev_date or 'Next Session'}: {ev_names}): Primary bull trend intact above 50D SMA; "
                f"hold core exposure, defer new cash additions until post-event confirmation."
            )
            ev_note_zh = (
                f"高风险事件观察 ({ev_date or '下一交易日'}: {ev_names})：当前主趋势站稳 50日线且波动平稳，原仓位延续，新资金建议事件后再介入。"
            )
        else:
            ev_note_en = (
                f"^NDX Bellwether Earnings Watch ({adv_names}): Monitor after-hours/pre-market semiconductor & mega-cap guidance; "
                f"no automatic sizing cap applied."
            )
            ev_note_zh = (
                f"纳指100权重财报观察 ({adv_names})：密切关注盘后/盘前指引对纳指情绪的传导，当前仅作提示、不触发强制降仓。"
            )
    elif not event_guardrail_enabled:
        ev_note_en = "Macro Binary-Event Guardrail is manually disabled."
        ev_note_zh = "宏观事件过夜保护已手动关闭。"
    elif intraday_pending and ev_status_out == "CLEAR":
        ev_status_out = "INTRADAY_EVENT_PENDING"
        ev_note_en = (
            f"Upcoming Same-Day Catalyst ({intraday_names}): Do NOT add intraday ahead of release — "
            f"let the print settle and evaluate final exposure at 15:50 ET."
        )
        ev_note_zh = (
            f"今日盘中待落地重磅事件 ({intraday_names})：数据/纪要公布前切勿盘中加仓，待冲击消化后于 15:50 ET 尾盘再确认最终仓位。"
        )
    elif (not cal_verified) or cal_source == "UNAVAILABLE":
        ev_status_out = "UNVERIFIED_CALENDAR"
        ev_note_en = (
            "Live ForexFactory economic calendar is unavailable/unverified (checking static Tier-1 FOMC/CPI/NFP/G7 CB & algorithmic rebalance schedule only). "
            "Verify tomorrow's secondary macro releases & Fed speakers manually before sizing overnight risk."
        )
        ev_note_zh = (
            "实时财经日历源暂不可用（仅启用内置 FOMC/CPI/非农/G7央行静态日程与算法调仓日历兜底）：请人工二次核对明日官员讲话或次级数据后再决定隔夜仓位。"
        )
    else:
        ev_note_en = "No Tier-1 USD/G7 macro releases, Quad Witching, or ^NDX rebalance catalysts scheduled for the active/next session."
        ev_note_zh = "当前与下一交易日无美国/G7一级央行决议、四巫日或纳指100调仓等高风险隔夜催化。"
    event_guardrail_info = {
        "enabled": bool(event_guardrail_enabled),
        "status": ev_status_out,
        "is_triggered": bool(scores["event_triggered"]),
        "calendar_source": cal_source,
        "calendar_verified": bool(cal_verified),
        "target_date_et": ev_date,
        "events": ev_list,
        "intraday_pending_events": intraday_pending,
        "advisory_events": adv_list,
        "catalyst_categories": cat_list,
        "overnight_reversal_watch": None,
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
    macro_advisory_info = _build_eod_advisory_context(
        features,
        tnx_level=features.get("tnx_level"),
        dxy_level=features.get("dxy_level"),
        vix_term_ratio=features.get("vix_term_ratio"),
    )

    vs_target = float(eff_vol_scale) if (eff_vol_scale is not None and mode != "CORE_1X") else None
    vs_eff_vol = scores.get("vol_scale_eff_vol")
    vs_factor = float(scores.get("vol_scale_factor", 1.0))
    vs_pre = float(scores.get("vol_scale_pre_long_pct", scores["post_hardening_long_pct"]))
    vs_post = float(scores.get("vol_scale_post_long_pct", scores["pre_throttle_long_pct"]))
    vs_trig = bool(scores.get("vol_scale_triggered", False))
    if vs_target is None:
        vs_note_en = "Continuous Vol scaling disabled for 1x Spot Core."
        vs_note_zh = "1倍现货核心不启用波动率连续缩仓。"
    elif vs_trig and vs_eff_vol is not None:
        vs_note_en = (
            f"Vol{int(vs_target)} scaling active ({vs_target:.0f}% / {vs_eff_vol:.1f}% effective vol = {vs_factor:.2f}x): "
            f"scaled {vehicles['long_etf']} from {int(vs_pre)}% to {int(vs_post)}%."
        )
        vs_note_zh = (
            f"Vol{int(vs_target)} 连续降波缩仓生效（{vs_target:.0f}% / {vs_eff_vol:.1f}% 实际波动 = {vs_factor:.2f}x）："
            f"{vehicles['long_etf']} 由 {int(vs_pre)}% 平滑缩放至 {int(vs_post)}%。"
        )
    else:
        vs_note_en = (
            f"Vol{int(vs_target)} scaling clear (effective vol {vs_eff_vol:.1f}% <= {vs_target:.0f}% target or 0% base; 1.00x)."
            if vs_eff_vol is not None
            else f"Vol{int(vs_target)} target active (1.00x pass-through)."
        )
        vs_note_zh = (
            f"Vol{int(vs_target)} 波动率温和（当前 {vs_eff_vol:.1f}% <= 目标 {vs_target:.0f}% 或零仓位，1.00x 无需缩仓）。"
            if vs_eff_vol is not None
            else f"Vol{int(vs_target)} 目标就绪（1.00x 保持原仓位）。"
        )
    vol_scale_info = {
        "enabled": bool(vs_target is not None),
        "target_vol_pct": vs_target,
        "effective_vol_pct": round(float(vs_eff_vol), 2) if vs_eff_vol is not None else None,
        "scale_factor": round(vs_factor, 4),
        "is_triggered": vs_trig,
        "pre_scale_long_pct": vs_pre,
        "post_scale_long_pct": vs_post,
        "note_en": vs_note_en,
        "note_zh": vs_note_zh,
    }

    decision_waterfall = _build_decision_waterfall(
        features=features,
        scores=scores,
        vehicles=vehicles,
        mode=mode,
        is_multi_asset=is_multi_asset,
        multi_asset_info=multi_asset_info,
        vol_scale_info=vol_scale_info,
        risk_hardening_info=risk_hardening_info,
        vol_throttle_info=vol_throttle_info,
        event_guardrail_info=event_guardrail_info,
        profit_lock_info=profit_lock_info,
        target_gold_pct=target_gold_pct,
        target_bond_pct=target_bond_pct,
    )

    risk_hardening_info["snapback_cap_triggered"] = bool(scores.get("snapback_cap_triggered"))
    risk_hardening_info["pre_snapback_long_pct"] = float(scores.get("pre_snapback_long_pct", scores["target_long_pct"]))
    risk_hardening_info["post_snapback_long_pct"] = float(scores.get("post_snapback_long_pct", scores["target_long_pct"]))

    regime_consensus_info = cls._compute_regime_consensus(
        features=features,
        active_long_pct=float(scores["target_long_pct"]),
        multi_asset_state=multi_asset_info,
        macro_advisory=macro_advisory_info,
        long_etf=vehicles["long_etf"],
        cash_etf=vehicles["cash_etf"],
    )

    eng_cls = _facade().TooBusyEngine
    ext_50_v = float(features.get("ext_50_pct") or 0.0)
    ext_250_v = float(features.get("ext_250_pct") or 0.0)
    sma_50_v = float(features.get("sma_50") or 0.0)
    band_v = float(eng_cls.KNIFE_EDGE_50D_BAND_PCT)
    hard_exit_50d = round(sma_50_v * (1.0 - band_v / 100.0), 2) if sma_50_v > 0 else None
    ke_near_50d = abs(ext_50_v) <= band_v
    ke_near_250d = abs(ext_250_v) <= band_v
    ke_taper_trig = bool(scores.get("knife_edge_taper_triggered"))
    ke_pre = float(scores.get("pre_taper_long_pct", scores["target_long_pct"]))
    ke_post = float(scores.get("post_taper_long_pct", scores["target_long_pct"]))
    if ke_taper_trig:
        ke_note_en = (
            f"^NDX sits inside the ±{band_v:.2f}% 50D SMA Knife-Edge Zone ({ext_50_v:+.2f}%, 50D ${sma_50_v:,.2f}). "
            f"Soft-landing taper holds {int(ke_post)}% {vehicles['long_etf']} (instead of flipping {int(ke_pre)}% ↔ 0% on closing-bell noise); "
            f"confirmed 0% exit triggers cleanly below ${hard_exit_50d:,.2f} (-{band_v:.2f}%)."
        )
        ke_note_zh = (
            f"^NDX 正处于 50日均线 ±{band_v:.2f}% 刀锋震荡带内（偏离 {ext_50_v:+.2f}%，50日线 ${sma_50_v:,.2f}）。"
            f"软着陆缓冲机制已锁定为 {int(ke_post)}% {vehicles['long_etf']}（消除尾盘微小抖动引发的 {int(ke_pre)}% ↔ 0% 剧烈跳变）；"
            f"仅当有效跌破 ${hard_exit_50d:,.2f} (-{band_v:.2f}%) 时才触发 0% 全面清仓。"
        )
    elif ke_near_50d or ke_near_250d:
        ke_note_en = (
            f"^NDX is within ±{band_v:.2f}% of a major trend rail (50D {ext_50_v:+.2f}% / 250D {ext_250_v:+.2f}%) — watch for closing-auction whipsaw."
        )
        ke_note_zh = (
            f"^NDX 紧贴关键均线（50日 {ext_50_v:+.2f}% / 250日 {ext_250_v:+.2f}%），尾盘撮合时段谨防均线上下反复拉锯。"
        )
    else:
        ke_note_en = "Price is cleanly away from 50D/250D SMA knife-edge bands."
        ke_note_zh = "当前指数远离 50日/250日均线刀锋震荡带，信号稳定。"
    knife_edge_zone_info = {
        "is_active": bool(ke_near_50d or ke_near_250d),
        "near_50d": ke_near_50d,
        "near_250d": ke_near_250d,
        "ext_50_pct": round(ext_50_v, 2),
        "ext_250_pct": round(ext_250_v, 2),
        "band_pct": band_v,
        "hard_exit_line_50d": hard_exit_50d,
        "taper_triggered": ke_taper_trig,
        "pre_taper_long_pct": ke_pre,
        "post_taper_long_pct": ke_post,
        "note_en": ke_note_en,
        "note_zh": ke_note_zh,
    }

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
        "target_primary_long_pct": target_primary_long_pct,
        "target_secondary_pct": target_secondary_pct,
        "target_short_pct": scores["target_short_pct"],
        "target_gold_pct": target_gold_pct,
        "target_bond_pct": target_bond_pct,
        "target_cash_pct": scores["target_cash_pct"],
        "gold_sleeve": gold_sleeve,
        "multi_asset": multi_asset_info,
        "would_allocate_short_pct": scores["would_allocate_short_pct"],
        "risk_hardening": risk_hardening_info,
        "event_guardrail": event_guardrail_info,
        "vol_throttle": vol_throttle_info,
        "vol_scale": vol_scale_info,
        "decision_waterfall": decision_waterfall,
        "profit_lock": profit_lock_info,
        "daily_risk_warning": daily_risk_warning_info,
        "mental_reset": mental_reset_info,
        "macro_advisory": macro_advisory_info,
        "regime_consensus": regime_consensus_info,
        "knife_edge_zone": knife_edge_zone_info,
        "continuous_model_state": None,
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

def get_equivalent_etf_matrix(cls) -> Dict[str, Any]:
    """Returns 5 global ETF execution families plus US vs. Canada structural constraints."""
    return build_equivalent_etf_matrix()

def build_beginner_decision_guide(
    cls,
    regime: Dict[str, Any],
    is_live_intraday: bool = False,
    latest_bar_date: str = "",
    market_news: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Builds plain-English recommendation tracks, timeline explainer, action verdict, proposal rationale, and 4 key signals."""
    return build_guide_payload(regime, market_news=market_news)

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
            "nq_basis_unverified": False,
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
        cached_gap = _facade()._FUTURES_GAP_CACHE.get(gap_cache_key)
        if cached_gap is not None:
            return dict(cached_gap)

    chart = cls._fetch_yahoo_chart_json(
        "NQ=F", "range=5d&interval=5m&includePrePost=true", timeout=4.0, force_refresh=force_refresh
    )
    nq_live: Optional[float] = None
    nq_ref: Optional[float] = None
    nq_basis_unverified = False
    nq_last_dt: Optional[datetime.datetime] = None
    ny_tz = _facade()._get_ny_tz()
    now_et = _facade().datetime.datetime.now(ny_tz)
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
                dt_bar = _facade().datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).astimezone(ny_tz)
                valid_bars.append((dt_bar, float(c)))

        if valid_bars:
            nq_last_dt = valid_bars[-1][0]
        if meta_p and float(meta_p) > 0:
            nq_live = float(meta_p)
        elif valid_bars:
            nq_live = valid_bars[-1][1]

        if is_cash_open and nq_live is not None:
            nq_ref = nq_live
        elif valid_bars and nq_live is not None:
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
                # Never divide NQ=F futures by cash ^NDX close (basis mismatch fabricates fake gaps)
                nq_ref = nq_live
                nq_basis_unverified = True
        elif nq_live is not None:
            nq_ref = nq_live
            nq_basis_unverified = True

    if nq_live is None or nq_ref is None:
        nq_live = last_ndx_close
        nq_ref = last_ndx_close
        nq_basis_unverified = True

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
                dt_b = _facade().datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).astimezone(ny_tz)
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

    nq_chg_pct = 0.0 if nq_basis_unverified else (round(((nq_live / nq_ref) - 1.0) * 100.0, 2) if nq_ref > 0 else 0.0)
    # Only let TQQQ extended-hours override NQ=F when TQQQ extended-hours is fresh (within 15m of NQ=F).
    # Once NASDAQ extended-hours closes at 20:00 ET, overnight Asia/Europe NQ=F becomes authoritative.
    tqqq_ext_is_fresh = bool(
        tqqq_ext_chg_pct is not None
        and tqqq_last_dt is not None
        and (nq_last_dt is None or tqqq_last_dt >= nq_last_dt - datetime.timedelta(minutes=15))
    )
    effective_ndx_gap_pct = nq_chg_pct
    if tqqq_ext_is_fresh and tqqq_ext_chg_pct is not None and (nq_basis_unverified or abs(tqqq_ext_chg_pct / 3.0) > abs(nq_chg_pct)):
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

    nq_desc_en = (
        f"NQ=F {nq_live:,.2f} (awaiting 16:00 futures close bar — TQQQ Ext authoritative)"
        if nq_basis_unverified
        else f"NQ=F {nq_live:,.2f} ({nq_chg_pct:+.2f}% vs 16:00 bell {nq_ref:,.2f})"
    )
    nq_desc_zh = (
        f"NQ=F {nq_live:,.2f}（等待期货16:00基准柱，当前以 TQQQ 盘后实时为准）"
        if nq_basis_unverified
        else f"NQ=F {nq_live:,.2f}（较 16:00 收盘瞬间 {nq_ref:,.2f} 变动 {nq_chg_pct:+.2f}%）"
    )

    gap_payload = {
        "symbol": "NQ=F",
        "extended_session_phase": extended_session_phase,
        "futures_price": round(nq_live, 2),
        "reference_close": round(nq_ref, 2),
        "futures_change_pct": nq_chg_pct,
        "nq_basis_unverified": nq_basis_unverified,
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
            f"{tqqq_str_en}{nq_desc_en}{vix_str}. {rail_en}{overnight_caution_en}"
        ),
        "warning_zh": (
            f"{tqqq_str_zh}{nq_desc_zh}{vix_str}。{rail_zh}{overnight_caution_zh}"
        ),
    }
    _facade()._FUTURES_GAP_CACHE.set(gap_cache_key, gap_payload, ttl=_facade()._LIVE_PRICE_TTL_SECONDS)
    return dict(gap_payload)

def fetch_market_news(cls, use_live: bool = True, force_refresh: bool = False) -> List[Dict[str, Any]]:
    """
    Fetches live Nasdaq-100 / QQQ / macro market news headlines from Yahoo Finance (300s TTL)
    with honest offline telemetry (never fabricating fake calendar-month headlines when live fetch fails).
    """
    if not use_live:
        return [
            {
                "title": "Live news feed disabled in offline mode (use_live=False) — signals depend strictly on ^NDX price & volatility math.",
                "publisher": "System Telemetry (Offline Mode)",
                "published_at_est": "Offline Simulation",
                "sentiment": "NEUTRAL",
                "catalyst_en": "Offline Deterministic Audit",
                "catalyst_zh": "离线确定性回放模式（无实时新闻源）",
                "link": "https://finance.yahoo.com/quote/%5ENDX",
            }
        ]

    now = time.time()
    if not force_refresh:
        with _facade()._ENGINE_LOCK:
            if _facade()._MARKET_NEWS_CACHE["items"] and (now - _facade()._MARKET_NEWS_CACHE["timestamp"]) < _facade()._LIVE_NEWS_TTL_SECONDS:
                return list(_facade()._MARKET_NEWS_CACHE["items"])

    buster = f"&_ts={int(now * 1000)}" if force_refresh else ""
    url = f"https://query1.finance.yahoo.com/v1/finance/search?q=QQQ&newsCount=6&quotesCount=0{buster}"
    data = fetch_json_resilient(
        url,
        host_key="yahoo_search",
        timeout=3.5,
        retries=1,
        extra_headers={"User-Agent": _facade()._BROWSER_UA},
        force_refresh=force_refresh,
    )
    raw_news = data.get("news", []) if isinstance(data, dict) else []

    items: List[Dict[str, Any]] = []
    bull_re = re.compile(
        r"\b(?:higher|advance|best week|comeback|optimism|adds|buying|buy|surge|surges|rally|rallies|rebound|rebounds|gains?)\b",
        re.I,
    )
    bear_re = re.compile(
        r"\b(?:worst|drop|drops|fall|falls|falling|crash|sell|selloff|warning|down|bear|bearish|slump|fear|plunge|plunges)\b",
        re.I,
    )
    ny_tz = _facade()._get_ny_tz()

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
            pub_str = _facade().datetime.datetime.fromtimestamp(ts, ny_tz).strftime("%Y-%m-%d %H:%M EST")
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
        with _facade()._ENGINE_LOCK:
            _facade()._MARKET_NEWS_CACHE["timestamp"] = now
            _facade()._MARKET_NEWS_CACHE["items"] = items
        return items
    return []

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
    ny_now = _facade().datetime.datetime.now(_facade()._get_ny_tz())

    with _facade()._ENGINE_LOCK:
        is_live_source = bool(use_live and _facade()._NDX_LIVE_CACHE.get("is_live_source"))

    fail_closed_outage = bool(use_live and not is_live_source)
    if use_live and is_live_source:
        live_ndx = cls.fetch_live_price("^NDX", use_live=True, force_refresh=force_refresh)
    else:
        live_ndx = bars[-1][1]

    closes, latest_bar_date = cls._merge_today_intraday_bar(bars, live_ndx, ny_now, is_live_source)
    # QI-01: NEVER stamp live ^NDX onto synthetic bars on outage
    features = cls.compute_index_features(closes, live_price=(live_ndx if (use_live and is_live_source) else None))

    if use_live:
        with ThreadPoolExecutor(max_workers=5) as pool:
            fut_vxn = pool.submit(cls.fetch_live_price_with_provenance, "^VXN", True, force_refresh)
            fut_vix = pool.submit(cls.fetch_live_price_with_provenance, "^VIX", True, force_refresh)
            fut_tnx = pool.submit(cls.fetch_live_price_with_provenance, "^TNX", True, force_refresh)
            fut_dxy = pool.submit(cls.fetch_live_price_with_provenance, "DX-Y.NYB", True, force_refresh)
            fut_v3m = pool.submit(cls.fetch_live_price_with_provenance, "^VIX3M", True, force_refresh)
            vxn_px, vxn_prov = fut_vxn.result()
            vix_px, vix_prov = fut_vix.result()
            tnx_px, tnx_prov = fut_tnx.result()
            dxy_px, dxy_prov = fut_dxy.result()
            v3m_px, v3m_prov = fut_v3m.result()
        rvol_ref = float(features.get("rvol_10_pct") or 24.0)
        if vxn_prov == "FALLBACK_DEFAULT":
            vxn_px = round(max(28.0, rvol_ref), 2)
        if vix_prov == "FALLBACK_DEFAULT":
            vix_px = round(max(23.0, rvol_ref * 0.85), 2)
        features["vxn_level"] = vxn_px
        features["vix_level"] = vix_px
        # Populate cross-asset advisory sensors strictly from live/cached feeds (never fake on outage)
        features["tnx_level"] = round(float(tnx_px), 2) if tnx_prov != "FALLBACK_DEFAULT" else None
        features["dxy_level"] = round(float(dxy_px), 2) if dxy_prov != "FALLBACK_DEFAULT" else None
        features["vix_term_ratio"] = (
            round(float(vix_px) / float(v3m_px), 3)
            if (vix_prov != "FALLBACK_DEFAULT" and v3m_prov != "FALLBACK_DEFAULT" and float(v3m_px) > 0)
            else None
        )
        vol_provenance = (
            "FALLBACK_STRESS"
            if ("FALLBACK_DEFAULT" in (vxn_prov, vix_prov))
            else ("CACHED_LIVE" if "CACHED_LIVE" in (vxn_prov, vix_prov) else "LIVE")
        )
    else:
        features["vxn_level"] = cls.fetch_live_price("^VXN", use_live=False)
        features["vix_level"] = cls.fetch_live_price("^VIX", use_live=False)
        vol_provenance = "OFFLINE_DETERMINISTIC"
    if use_live and event_guardrail_enabled:
        try:
            from backend.engines.pre_market_engine import PreMarketEngine
            ev_info = PreMarketEngine.get_next_session_macro_events(
                now_et=ny_now, use_live=True, force_refresh=False
            )
            features["next_session_high_risk_events"] = ev_info.get("high_risk_events") or []
            features["intraday_pending_events"] = ev_info.get("intraday_pending_events") or []
            features["next_session_advisory_events"] = ev_info.get("advisory_events") or []
            features["catalyst_categories"] = ev_info.get("catalyst_categories") or []
            features["next_session_date_et"] = ev_info.get("target_date_et")
            features["calendar_source"] = ev_info.get("calendar_source", "UNAVAILABLE")
            features["calendar_verified"] = bool(ev_info.get("calendar_verified", False))
        except Exception:
            features["next_session_high_risk_events"] = []
            features["intraday_pending_events"] = []
            features["next_session_advisory_events"] = []
            features["catalyst_categories"] = []
            features["calendar_source"] = "UNAVAILABLE"
            features["calendar_verified"] = False
    else:
        features.setdefault("next_session_high_risk_events", [])
        features.setdefault("intraday_pending_events", [])
        features.setdefault("next_session_advisory_events", [])
        features.setdefault("catalyst_categories", [])
        features.setdefault("calendar_source", "DETERMINISTIC_OFFLINE")
        features.setdefault("calendar_verified", True)
    profile_cfg = cls.resolve_strategy_profile(strategy_profile)
    is_multi_asset = bool(profile_cfg and profile_cfg.get("is_multi_asset"))
    gold_trend_state = (
        cls.fetch_gold_trend_state(market=market, use_live=use_live, force_refresh=force_refresh)
        if (profile_cfg is not None and not is_multi_asset)
        else None
    )
    multi_asset_state = None
    if is_multi_asset:
        v_raw = features.get("vix_level")
        v3_px, v3_p = (
            cls.fetch_live_price_with_provenance("^VIX3M", use_live=use_live, force_refresh=force_refresh)
            if use_live
            else (None, "OFFLINE_DETERMINISTIC")
        )
        vr_arg = (
            float(v_raw) / float(v3_px)
            if (use_live and v_raw and v3_px and float(v3_px) > 0 and v3_p != "FALLBACK_DEFAULT")
            else (0.92 if not use_live else None)
        )
        multi_asset_state = cls.compute_multi_asset_allocation(
            market=market,
            use_live=use_live,
            force_refresh=force_refresh,
            target_vol_pct=float(profile_cfg.get("vol_scale_target") or 16.0),
            vix_term_ratio=vr_arg,
        )
    elif use_live and not fail_closed_outage:
        try:
            multi_asset_state = cls.compute_multi_asset_allocation(
                market=market,
                use_live=True,
                force_refresh=False,
                target_vol_pct=16.0,
                vix_term_ratio=features.get("vix_term_ratio"),
            )
        except Exception:
            multi_asset_state = None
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
        multi_asset_state=multi_asset_state,
    )
    if not is_multi_asset and not fail_closed_outage:
        # Refresh consensus with live multi_asset_state when available
        if multi_asset_state is not None:
            res["regime_consensus"] = cls._compute_regime_consensus(
                features=features,
                active_long_pct=float(res["target_long_pct"]),
                multi_asset_state=multi_asset_state,
                macro_advisory=res.get("macro_advisory"),
                long_etf=res["vehicles"]["long_etf"],
                cash_etf=res["vehicles"]["cash_etf"],
            )
        try:
            vxn_hist = cls.get_vol_daily_map("^VXN", use_live=use_live, force_refresh=False) if use_live else {}
            vix_hist = cls.get_vol_daily_map("^VIX", use_live=use_live, force_refresh=False) if use_live else {}
            cont_bars = list(bars)
            if len(closes) > len(bars) and latest_bar_date:
                cont_bars.append((latest_bar_date, float(live_ndx)))
            elif cont_bars and is_live_source:
                cont_bars[-1] = (cont_bars[-1][0], float(live_ndx))
            res["continuous_model_state"] = cls._compute_continuous_model_state(
                cont_bars,
                strategy_mode=eff_mode,
                vol_throttle_mode=vol_throttle_mode,
                strategy_profile=strategy_profile,
                vxn_map=vxn_hist,
                vix_map=vix_hist,
                live_target_long_pct=float(res["target_long_pct"]),
                long_etf=res["vehicles"]["long_etf"],
            )
        except Exception:
            res["continuous_model_state"] = None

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
    for extra_key in ("secondary_etf", "bond_etf"):
        extra_sym = v.get(extra_key)
        if extra_sym and extra_sym not in live_prices:
            ep, ep_prov = cls.fetch_live_price_with_provenance(extra_sym, use_live=use_live, force_refresh=force_refresh)
            live_prices[extra_sym] = ep
            price_provenance[extra_sym] = ep_prov
    res["live_etf_prices"] = live_prices
    res["price_provenance"] = price_provenance
    signal_status = (
        "DATA_UNAVAILABLE_FAIL_CLOSED"
        if fail_closed_outage
        else ("OK" if use_live else "OFFLINE_SIMULATION")
    )
    rebalance_locked = bool(fail_closed_outage)
    if fail_closed_outage:
        res["target_long_pct"] = 0.0
        res["target_primary_long_pct"] = 0.0
        res["target_secondary_pct"] = 0.0
        res["target_short_pct"] = 0.0
        res["target_gold_pct"] = 0.0
        res["target_bond_pct"] = 0.0
        res["target_cash_pct"] = 100.0
    res["signal_status"] = signal_status
    res["rebalance_locked"] = rebalance_locked
    res["vol_provenance"] = vol_provenance
    res["as_of_date"] = latest_bar_date
    res["execution_clock"] = cls.get_execution_clock_status(now_est=ny_now)
    res["after_hours_futures"] = cls.fetch_live_futures_gap(
        last_ndx_close=float(features["current_close"]), use_live=use_live, force_refresh=force_refresh, features=features
    )
    # Tier-3 Live Tape Sensor: surface overnight pressure on MARKET_CLOSED preview without mutating 16:00 bar math
    ah_gap = res.get("after_hours_futures") or {}
    ev_g = res.get("event_guardrail")
    if (
        use_live
        and isinstance(ev_g, dict)
        and (res.get("execution_clock") or {}).get("window_state") == "MARKET_CLOSED"
        and (float(res.get("target_long_pct") or 0.0) > 0.0 or float(ev_g.get("pre_event_long_pct") or 0.0) > 0.0)
    ):
        tqqq_ext_chg = ah_gap.get("tqqq_extended_change_pct")
        nq_chg = float(ah_gap.get("futures_change_pct") or 0.0)
        if (tqqq_ext_chg is not None and float(tqqq_ext_chg) <= -1.5) or nq_chg <= -0.5:
            tqqq_txt = f"TQQQ Ext {float(tqqq_ext_chg):+.2f}% · " if tqqq_ext_chg is not None else ""
            ev_g["overnight_reversal_watch"] = {
                "is_triggered": True,
                "nq_change_pct": round(nq_chg, 2),
                "tqqq_ext_change_pct": round(float(tqqq_ext_chg), 2) if tqqq_ext_chg is not None else None,
                "note_en": (
                    f"OVERNIGHT REVERSAL WATCH ({tqqq_txt}NQ=F {nq_chg:+.2f}%): After-hours/overnight tape is already pulling back; "
                    f"do not chase overnight — live 15:50 ET evaluation will recalculate after the cash session."
                ),
                "note_zh": (
                    f"隔夜回撤预警 ({tqqq_txt}NQ=F {nq_chg:+.2f}%)：盘后/夜盘已出现回吐，切勿在流动性稀薄时段追高；"
                    f"明日 15:50 ET 将按正式日盘走势实时重算信号。"
                ),
            }
    res["market_news"] = cls.fetch_market_news(use_live=use_live, force_refresh=force_refresh)

    today_est = ny_now.strftime("%Y-%m-%d")
    prev_c = features.get("previous_close", live_ndx)
    chg_pts = features.get("day_change_pts", 0.0)
    chg_pct = features.get("roc_1_pct", 0.0)
    is_weekend_or_closed_day = latest_bar_date != today_est
    res["data_freshness"] = {
        "source": (
            "YAHOO_FINANCE_LIVE"
            if is_live_source
            else ("DATA_UNAVAILABLE_FAIL_CLOSED" if fail_closed_outage else "OFFLINE_DETERMINISTIC_FALLBACK")
        ),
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
            else (
                "FAIL-CLOSED: Live ^NDX historical bars unavailable — order generation is locked (100% Cash Shield) to prevent synthetic signal poisoning."
                if fail_closed_outage
                else "Using deterministic offline simulation bars (use_live=False)."
            )
        ),
        "signal_basis_zh": (
            (
                f"周末/休市信号已锁定（基于 {latest_bar_date} 官方最终收盘结算价）：^NDX 收于 ${live_ndx:,.2f}"
                f"（较前收盘 ${prev_c:,.2f} 变动 {chg_pts:+,.2f} 点 / {chg_pct:+.2f}%）。周末无股票交易，信号已稳定锁定。"
                if is_weekend_or_closed_day
                else f"今日 ({today_est}) ^NDX 实时现价: ${live_ndx:,.2f}（较昨日收盘 ${prev_c:,.2f} 变动 {chg_pts:+,.2f} 点 / {chg_pct:+.2f}%）— 全量指标已按当前最新行情实时重算。"
            )
            if is_live_source
            else (
                "故障安全锁定 (FAIL-CLOSED)：^NDX 实时历史K线暂不可用 — 已强制锁仓 100% 现金护盾并暂停下单计算，严禁使用模拟均线指导实盘。"
                if fail_closed_outage
                else "当前展示为离线确定性模拟行情（use_live=False）。"
            )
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
        ny_now = _facade().datetime.datetime.now(_facade()._get_ny_tz())
        with _facade()._ENGINE_LOCK:
            is_live_src = bool(use_live and _facade()._NDX_LIVE_CACHE.get("is_live_source"))
        closes, _ = cls._merge_today_intraday_bar(bars, live_ndx, ny_now, is_live_src)
        features = cls.compute_index_features(closes, live_price=live_ndx)

    us_dual = cls.evaluate_from_features(features, strategy_mode="TOO_BUSY_DUAL", market="US", lang=lang, vol_throttle_mode=vol_throttle_mode)
    ca_long = cls.evaluate_from_features(features, strategy_mode="TOO_BUSY_LONG_ONLY", market="CA", lang=lang, vol_throttle_mode=vol_throttle_mode)

    us_l, us_s, us_c = float(us_dual["target_long_pct"]), float(us_dual["target_short_pct"]), float(us_dual["target_cash_pct"])
    ca_l, ca_c = float(ca_long["target_long_pct"]), float(ca_long["target_cash_pct"])

    ca_lev = float((ca_long.get("vehicles") or {}).get("leverage") or 3.0)
    max_bull_lev = round(3.0 * usd_share + ca_lev * cad_share, 2)
    max_bear_lev = round(-3.0 * 0.8 * usd_share, 2)
    today_net_lev = round(((us_l - us_s) / 100.0) * 3.0 * usd_share + ((ca_l / 100.0) * ca_lev * cad_share), 2)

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
            "rationale_en": f"Uses native USD zero-FX 3x liquidity. Today Dual mode sets {us_alloc} under the RSI_10 >= 35 & RSI_5 >= 28 anti-squeeze floor.",
            "rationale_zh": f"利用美股零换汇成本与最高 3倍流动性。今日双工策略目标配置 {us_alloc}（含 RSI_10 >= 35 且 RSI_5 >= 28 防轧空保护）。",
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
