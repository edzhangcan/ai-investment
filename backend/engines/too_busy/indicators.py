"""_facade().TooBusyEngine indicators domain logic."""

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


def _is_us_early_close_day(dt: datetime.datetime) -> bool:
    return is_us_early_close_day(dt)

def get_execution_clock_status(cls, now_est: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """Classifies NY market clock into PRE_WINDOW, live EOD ACTION_WINDOW_OPEN (15:50 or 12:50 early-close), or MARKET_CLOSED."""
    if now_est is None:
        now_est = _facade().datetime.datetime.now(_facade()._get_ny_tz())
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

def _fetch_yahoo_chart_json(
    symbol: str,
    query_string: str,
    timeout: float = 4.0,
    force_refresh: bool = False,
) -> Optional[Dict[str, Any]]:
    """Delegates Yahoo Finance v8 chart lookups through the unified single-flight MarketDataGateway."""
    return MarketDataGateway.fetch_chart_query(
        symbol,
        query_string,
        ttl_seconds=180.0,
        timeout=timeout,
        force_refresh=force_refresh,
        use_live=True,
    )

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
        cached = _facade()._ETF_PRICE_CACHE.get(sym)
        if cached is not None:
            return float(cached), "CACHED_LIVE"

    yahoo_sym = cls._YAHOO_TICKER_ALIASES.get(sym, sym)
    chart = cls._fetch_yahoo_chart_json(yahoo_sym, "range=5d&interval=1d", timeout=3.5, force_refresh=force_refresh)
    if chart:
        meta_p = chart.get("meta", {}).get("regularMarketPrice")
        if meta_p and float(meta_p) > 0:
            val = round(float(meta_p), 2)
            _facade()._ETF_PRICE_CACHE.set(sym, val, ttl=_facade()._LIVE_PRICE_TTL_SECONDS)
            return val, "LIVE"

        closes = [c for c in chart.get("indicators", {}).get("quote", [{}])[0].get("close", []) if c is not None]
        if closes:
            val = round(float(closes[-1]), 2)
            _facade()._ETF_PRICE_CACHE.set(sym, val, ttl=_facade()._LIVE_PRICE_TTL_SECONDS)
            return val, "LIVE"

    return cls.DEFAULT_ETF_PRICES.get(sym, 100.0), "FALLBACK_DEFAULT"

def fetch_live_price(cls, symbol: str, use_live: bool = True, force_refresh: bool = False) -> float:
    """Returns real-time regularMarketPrice (30s TTL unless force_refresh=True), or offline default."""
    px, _ = cls.fetch_live_price_with_provenance(symbol, use_live=use_live, force_refresh=force_refresh)
    return px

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

def get_ndx_daily_bars(cls, use_live: bool = True, force_refresh: bool = False) -> List[Tuple[str, float]]:
    """Fetches daily ^NDX closing history since 1985-10-01 (60s TTL unless force_refresh=True)."""
    if not use_live:
        if not _facade()._NDX_OFFLINE_CACHE:
            _facade()._NDX_OFFLINE_CACHE = cls.generate_deterministic_ndx_history()
        return list(_facade()._NDX_OFFLINE_CACHE)

    now = time.time()
    if not force_refresh:
        with _facade()._ENGINE_LOCK:
            if _facade()._NDX_LIVE_CACHE["bars"] and (now - _facade()._NDX_LIVE_CACHE["timestamp"]) < _facade()._LIVE_BARS_TTL_SECONDS:
                return list(_facade()._NDX_LIVE_CACHE["bars"])

    ny_tz = _facade()._get_ny_tz()
    attempts = [
        (f"period1=496972800&period2={int(now)}&interval=1d", 7.0, 300),
        ("range=max&interval=1d", 7.0, 300),
        ("range=2y&interval=1d", 6.0, 252),
    ]
    for query_str, tmo, min_bars in attempts:
        chart = cls._fetch_yahoo_chart_json(
            "^NDX",
            query_str,
            timeout=tmo,
            force_refresh=force_refresh,
        )
        if not chart:
            continue
        ts_list = chart.get("timestamp", [])
        closes = chart.get("indicators", {}).get("quote", [{}])[0].get("close", [])
        bars = [
            (
                _facade().datetime.datetime.fromtimestamp(int(t), datetime.timezone.utc)
                .astimezone(ny_tz)
                .strftime("%Y-%m-%d"),
                round(float(c), 2),
            )
            for t, c in zip(ts_list, closes)
            if t is not None and c is not None and float(c) > 0
        ]
        if len(bars) >= min_bars:
            with _facade()._ENGINE_LOCK:
                _facade()._NDX_LIVE_CACHE["timestamp"] = now
                _facade()._NDX_LIVE_CACHE["bars"] = bars
                _facade()._NDX_LIVE_CACHE["is_live_source"] = True
            return list(bars)

    if not _facade()._NDX_OFFLINE_CACHE:
        _facade()._NDX_OFFLINE_CACHE = cls.generate_deterministic_ndx_history()
    with _facade()._ENGINE_LOCK:
        _facade()._NDX_LIVE_CACHE["is_live_source"] = False
    return list(_facade()._NDX_OFFLINE_CACHE)

# ------------------------------------------------------------------
# Technical Indicators & Single-Source-of-Truth S1-S7 Signal Rules
# ------------------------------------------------------------------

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
    w20, w50, w200, w250 = min(20, n), min(50, n), min(200, n), min(250, n)

    sma_20 = sum(series[-w20:]) / float(w20)
    sma_50 = sum(series[-w50:]) / float(w50)
    sma_200 = sum(series[-w200:]) / float(w200)
    sma_250 = sum(series[-w250:]) / float(w250)
    ema_10_series = cls._compute_ema_series(series, 10)
    ema_10 = float(ema_10_series[-1]) if ema_10_series else curr
    rvol_10_series = cls._compute_rvol_series(series, 10)
    rvol_10 = float(rvol_10_series[-1]) if rvol_10_series else 0.0

    ext_50_pct = ((curr / sma_50) - 1.0) * 100.0 if sma_50 > 0 else 0.0
    ext_200_pct = ((curr / sma_200) - 1.0) * 100.0 if sma_200 > 0 else 0.0
    ext_250_pct = ((curr / sma_250) - 1.0) * 100.0 if sma_250 > 0 else 0.0

    roc_1 = ((curr / series[-min(2, n)]) - 1.0) * 100.0 if n >= 2 else 0.0
    roc_5 = ((curr / series[-min(6, n)]) - 1.0) * 100.0 if n >= 6 else 0.0
    roc_10 = ((curr / series[-min(11, n)]) - 1.0) * 100.0 if n >= 11 else 0.0
    roc_20 = ((curr / series[-min(21, n)]) - 1.0) * 100.0 if n >= 21 else 0.0
    roc_63 = ((curr / series[-min(64, n)]) - 1.0) * 100.0 if n >= 64 else 0.0
    roc_126 = ((curr / series[-min(127, n)]) - 1.0) * 100.0 if n >= 127 else 0.0
    roc_5_prev = ((series[-min(6, n)] / series[-min(11, n)]) - 1.0) * 100.0 if n >= 11 else roc_5
    d_roc_5 = roc_5 - roc_5_prev

    std_20 = math.sqrt(max(1e-9, sum((x - sma_20) ** 2 for x in series[-w20:]) / float(w20)))
    z_bb_20 = (curr - sma_20) / std_20

    if n >= 2:
        prev_series = series[:-1]
        w250_prev = min(250, len(prev_series))
        prev_sma_250 = sum(prev_series[-w250_prev:]) / float(w250_prev)
        prev_above_250 = bool(prev_series[-1] > prev_sma_250)
        w50_prev = min(50, len(prev_series))
        prev_sma_50 = sum(prev_series[-w50_prev:]) / float(w50_prev)
        prev_above_50 = bool(prev_series[-1] > prev_sma_50)
    else:
        prev_above_250 = True
        prev_above_50 = True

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
        "sma_200": round(sma_200, 2),
        "sma_250": round(sma_250, 2),
        "sma_50_slope_5d_pct": round(sma_50_slope_5d_pct, 2),
        "high_250d": round(high_250d, 2),
        "drawdown_250d_pct": round(drawdown_250d_pct, 2),
        "is_fast_death_cross": cross_info["is_fast_death_cross"],
        "trend_cross_state": cross_info["state"],
        "trend_cross_label_en": cross_info["label_en"],
        "trend_cross_label_zh": cross_info["label_zh"],
        "ext_50_pct": round(ext_50_pct, 2),
        "ext_200_pct": round(ext_200_pct, 2),
        "ext_250_pct": round(ext_250_pct, 2),
        "roc_1_pct": round(roc_1, 2),
        "roc_5_pct": round(roc_5, 2),
        "roc_10_pct": round(roc_10, 2),
        "roc_20_pct": round(roc_20, 2),
        "roc_63_pct": round(roc_63, 2),
        "roc_126_pct": round(roc_126, 2),
        "d_roc_5_pct": round(d_roc_5, 2),
        "z_bb_20": round(z_bb_20, 2),
        "rsi_5": cls._compute_wilder_rsi(series, 5),
        "rsi_10": cls._compute_wilder_rsi(series, 10),
        "rvol_10_pct": round(rvol_10, 2),
        "prev_above_250": prev_above_250,
        "prev_above_50": prev_above_50,
        "is_above_250d": bool(curr > sma_250),
        "is_above_200d": bool(curr > sma_200),
        "is_above_50d": bool(curr > sma_50),
        "is_above_20d": bool(curr > sma_20),
        "is_above_ema_10": bool(curr > ema_10),
    }
