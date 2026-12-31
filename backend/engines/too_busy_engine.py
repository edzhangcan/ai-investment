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

import datetime
import logging
import threading
from typing import Any, Dict, List, Optional, Tuple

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
from backend.core.market_time import get_ny_tz
from backend.core.resilience import BoundedTTLCache, create_ttl_cache, register_diagnostics_provider

_ETF_PRICE_CACHE: BoundedTTLCache[str, float] = create_ttl_cache("toobusy_etf_prices", max_size=64, default_ttl=30.0)
_FUTURES_GAP_CACHE: BoundedTTLCache[str, Dict[str, Any]] = create_ttl_cache("toobusy_futures_gap", max_size=16, default_ttl=30.0)
_VOL_HISTORY_CACHE: BoundedTTLCache[str, Dict[str, float]] = create_ttl_cache("toobusy_vol_history", max_size=8, default_ttl=3600.0)
_GOLD_TREND_CACHE: BoundedTTLCache[str, Dict[str, Any]] = create_ttl_cache("toobusy_gold_trend", max_size=8, default_ttl=300.0)
_MARKET_NEWS_CACHE: Dict[str, Any] = {"timestamp": 0.0, "items": []}

_LIVE_PRICE_TTL_SECONDS = 30.0
_LIVE_BARS_TTL_SECONDS = 60.0
_LIVE_NEWS_TTL_SECONDS = 300.0
_BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


_get_ny_tz = get_ny_tz


def _too_busy_aux_diagnostics() -> Dict[str, Any]:
    with _ENGINE_LOCK:
        return {
            "ndx_live_bars": len(_NDX_LIVE_CACHE.get("bars") or []),
            "ndx_live_source": bool(_NDX_LIVE_CACHE.get("is_live_source")),
            "market_news_items": len(_MARKET_NEWS_CACHE.get("items") or []),
        }


register_diagnostics_provider("too_busy_auxiliary_caches", _too_busy_aux_diagnostics)


from backend.engines.too_busy import backtest as _backtest, indicators as _indicators, profiles as _profiles, rebalance as _rebalance, regime as _regime


class TooBusyEngine:
    """Standalone 10-Minute End-of-Day (15:50 EST) Systematic Index Engine for Busy & Small-Account (<$10K) Traders."""

    STRATEGY_MODES = ("TOO_BUSY_LONG_ONLY", "CORE_1X", "TOO_BUSY_DUAL")
    STRATEGY_PROFILES: Dict[str, Dict[str, Any]] = {
        "PRISM_SHIELD_2X": {
            "id": "PRISM_SHIELD_2X",
            "label_en": "Prism Shield 2x v2.0 (TFSA)",
            "label_zh": "棱镜护盾 2x v2.0 (TFSA 低撤高夏普)",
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
            "vol_scale_target": 20.0,
            "gold_idle_cap_pct": 40.0,
            "default_profit_lock_mode": "OFF",
            "default_hysteresis_pct": 40.0,
            "defensive_exit_step_pct": 20.0,
            "min_hold_days": 0,
            "block_s3_breakdown": True,
            "s4_panic_cap_pct": 30.0,
            "gold_monthly_only": True,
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
            "vol_scale_target": 20.0,
            "gold_idle_cap_pct": 35.0,
            "default_profit_lock_mode": "OFF",
            "default_hysteresis_pct": 15.0,
            "defensive_exit_step_pct": 20.0,
            "min_hold_days": 0,
            "block_s3_breakdown": True,
            "s4_panic_cap_pct": 40.0,
            "gold_monthly_only": False,
        },
        "CORE_1X_DEFENSIVE": {
            "id": "CORE_1X_DEFENSIVE",
            "label_en": "1x Defensive Core (Single Index)",
            "label_zh": "1x 稳健基石 (单指数低回撤)",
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
            "default_profit_lock_mode": "OFF",
            "default_hysteresis_pct": 20.0,
            "defensive_exit_step_pct": 20.0,
            "min_hold_days": 5,
            "block_s3_breakdown": True,
            "s4_panic_cap_pct": 30.0,
            "gold_monthly_only": True,
        },
        "MULTI_ASSET_1X_CONSERVATIVE": {
            "id": "MULTI_ASSET_1X_CONSERVATIVE",
            "label_en": "Multi-Asset 1x Conservative (Dual Mom)",
            "label_zh": "多资产 1x 稳健动量 (跨资产分散)",
            "leverage": 1.0,
            "default_strategy_mode": "CORE_1X",
            "allow_dual_override": False,
            "is_multi_asset": True,
            "long_etf_us": "QQQ",
            "long_etf_ca": "QQC.TO",
            "short_etf_us": "SGOV",
            "short_etf_ca": "CBIL.TO",
            "secondary_etf_us": "SPY",
            "secondary_etf_ca": "XIC.TO",
            "gold_etf_us": "GLD",
            "gold_etf_ca": "CGL.TO",
            "bond_etf_us": "TLT",
            "bond_etf_ca": "ZTL.TO",
            "cash_etf_us": "SGOV",
            "cash_etf_ca": "CBIL.TO",
            "vol_scale_target": 16.0,
            "gold_idle_cap_pct": 45.0,
            "default_profit_lock_mode": "OFF",
            "default_hysteresis_pct": 12.0,
            "defensive_exit_step_pct": 15.0,
            "min_hold_days": 5,
            "block_s3_breakdown": True,
            "s4_panic_cap_pct": 0.0,
            "gold_monthly_only": False,
        },
    }
    VOL_THROTTLE_MODES = ("OFF", "CAP_60", "CAP_50")
    PROFIT_LOCK_MODES = ("OFF", "BALANCED", "CONSERVATIVE")
    DAILY_RISK_BUDGET_PCT = 4.0
    VOL_THROTTLE_VXN_THRESHOLD = 28.0
    VOL_THROTTLE_VIX_THRESHOLD = 23.0
    RECLAIM_250D_BUFFER_PCT = 0.75
    RECLAIM_50D_BUFFER_PCT = 0.75
    RECLAIM_50D_CAP_PCT = 60.0
    NEAR_50D_HIGH_VOL_EXT_PCT = 1.5
    NEAR_50D_HIGH_VOL_CAP_PCT = 60.0
    DECLINING_50D_SLOPE_THRESHOLD_PCT = -0.5
    DECLINING_50D_MAX_EXT_PCT = 2.5
    DECLINING_50D_SLOPE_CAP_PCT = 70.0
    BELOW_50D_RVOL_TRIGGER_PCT = 30.0
    BELOW_50D_VOL_TARGET_NUMERATOR = 15.0
    BELOW_50D_EXTREME_VXN_CAP_THRESHOLD = 32.0
    BELOW_50D_EXTREME_VIX_CAP_THRESHOLD = 27.0
    BELOW_50D_EXTREME_VOL_CAP_PCT = 20.0
    EVENT_GUARDRAIL_FRAGILE_CAP_PCT = 20.0
    EVENT_GUARDRAIL_BELOW_250D_BRIDGE_CAP_PCT = 0.0
    SNAPBACK_EXHAUSTION_ROC5_PCT = 6.0
    SNAPBACK_EXHAUSTION_RSI5 = 75.0
    SNAPBACK_EXHAUSTION_CAP_PCT = 30.0
    KNIFE_EDGE_50D_BAND_PCT = 0.35
    KNIFE_EDGE_50D_TAPER_PCT = 20.0
    _YAHOO_TICKER_ALIASES: Dict[str, str] = {
        "HQU.TO": "QQU.TO",
        "HQD.TO": "QQD.TO",
    }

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
        "SPY": 595.00,
        "XIC.TO": 41.50,
        "TLT": 92.00,
        "ZTL.TO": 18.50,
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


    get_historical_rf_rate = classmethod(_profiles.get_historical_rf_rate)
    resolve_strategy_profile = classmethod(_profiles.resolve_strategy_profile)
    get_vehicle_map = classmethod(_profiles.get_vehicle_map)
    fetch_gold_trend_state = classmethod(_profiles.fetch_gold_trend_state)
    _normalize_mode = classmethod(_profiles._normalize_mode)
    _normalize_vol_throttle_mode = classmethod(_profiles._normalize_vol_throttle_mode)
    _normalize_profit_lock_mode = classmethod(_profiles._normalize_profit_lock_mode)
    _get_profit_lock_params = classmethod(_profiles._get_profit_lock_params)
    _apply_profit_lock = classmethod(_profiles._apply_profit_lock)
    _compute_daily_risk_warning = classmethod(_profiles._compute_daily_risk_warning)
    _compute_mental_reset_guard = staticmethod(_profiles._compute_mental_reset_guard)
    _compute_synthetic_swing_state = classmethod(_profiles._compute_synthetic_swing_state)
    compute_multi_asset_allocation = classmethod(_profiles.compute_multi_asset_allocation)
    get_vol_daily_map = classmethod(_profiles.get_vol_daily_map)
    _is_us_early_close_day = staticmethod(_indicators._is_us_early_close_day)
    get_execution_clock_status = classmethod(_indicators.get_execution_clock_status)
    _fetch_yahoo_chart_json = staticmethod(_indicators._fetch_yahoo_chart_json)
    fetch_live_price_with_provenance = classmethod(_indicators.fetch_live_price_with_provenance)
    fetch_live_price = classmethod(_indicators.fetch_live_price)
    generate_deterministic_ndx_history = classmethod(_indicators.generate_deterministic_ndx_history)
    get_ndx_daily_bars = classmethod(_indicators.get_ndx_daily_bars)
    _compute_wilder_rsi = staticmethod(_indicators._compute_wilder_rsi)
    _compute_wilder_rsi_series = staticmethod(_indicators._compute_wilder_rsi_series)
    _compute_ema_series = staticmethod(_indicators._compute_ema_series)
    _compute_rvol_series = staticmethod(_indicators._compute_rvol_series)
    compute_index_features = classmethod(_indicators.compute_index_features)
    classify_trend_cross = staticmethod(_regime.classify_trend_cross)
    _score_sub_strategies = staticmethod(_regime._score_sub_strategies)
    _classify_market_regime = staticmethod(_regime._classify_market_regime)
    _compute_continuous_model_state = classmethod(_regime._compute_continuous_model_state)
    _compute_regime_consensus = classmethod(_regime._compute_regime_consensus)
    evaluate_from_features = classmethod(_regime.evaluate_from_features)
    get_equivalent_etf_matrix = classmethod(_regime.get_equivalent_etf_matrix)
    build_beginner_decision_guide = classmethod(_regime.build_beginner_decision_guide)
    _merge_today_intraday_bar = classmethod(_regime._merge_today_intraday_bar)
    fetch_live_futures_gap = classmethod(_regime.fetch_live_futures_gap)
    fetch_market_news = classmethod(_regime.fetch_market_news)
    evaluate_live_regime = classmethod(_regime.evaluate_live_regime)
    compute_cross_border_duet = classmethod(_regime.compute_cross_border_duet)
    _audit_small_account_frictions = staticmethod(_rebalance._audit_small_account_frictions)
    compute_portfolio_beta_telemetry = classmethod(_rebalance.compute_portfolio_beta_telemetry)
    compute_rebalance_ticket = classmethod(_rebalance.compute_rebalance_ticket)
    get_daily_launch_advice = classmethod(_rebalance.get_daily_launch_advice)
    _simulate_backtest_series = classmethod(_backtest._simulate_backtest_series)
    run_backtest = classmethod(_backtest.run_backtest)
