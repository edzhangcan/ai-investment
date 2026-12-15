"""_facade().PreMarketEngine sweeps domain logic (zero LLM deps)."""

import concurrent.futures
import datetime
import json
import logging
import math
import re
import sys
import time
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

from backend.core.market_time import (
    get_next_trading_day,
    get_ny_tz,
    is_opex_day,
    is_us_early_close_day,
    is_us_market_holiday,
)
from backend.data_sources.market_gateway import MarketDataGateway


def _facade():
    return sys.modules["backend.engines.pre_market_engine"]


def fetch_json_resilient(*args, **kwargs):
    return _facade().fetch_json_resilient(*args, **kwargs)


def _fetch_yahoo_chart(
    symbol: str,
    query_string: str,
    timeout: float = 5.0,
    force_refresh: bool = False,
) -> Optional[Dict[str, Any]]:
    return MarketDataGateway.fetch_chart_query(
        symbol,
        query_string,
        ttl_seconds=_facade()._MARKET_CACHE_TTL_SECONDS,
        timeout=timeout,
        force_refresh=force_refresh,
        use_live=True,
    )

def _fetch_index_snapshot(
    cls,
    symbol: str,
    name_en: str,
    name_zh: str,
    category: str,
    weight: float = 1.0,
    use_live: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    if not use_live:
        px, prev = cls._DETERMINISTIC_QUOTES.get(symbol, (100.0, 99.5))
        chg_pct = round(((px - prev) / prev) * 100.0, 2) if prev else 0.0
        return {
            "symbol": symbol,
            "name_en": name_en,
            "name_zh": name_zh,
            "category": category,
            "weight": weight,
            "price": round(px, 2),
            "prev_close": round(prev, 2),
            "change_pct": chg_pct,
            "change_pts": round(px - prev, 2),
            "is_live": False,
        }

    chart = cls._fetch_yahoo_chart(symbol, "interval=1d&range=5d", timeout=4.5, force_refresh=force_refresh)
    if chart:
        meta = chart.get("meta", {})
        closes = [float(c) for c in (chart.get("indicators", {}).get("quote", [{}])[0].get("close") or []) if c is not None]
        px = meta.get("regularMarketPrice")
        if px is None and closes:
            px = closes[-1]
        prev = meta.get("chartPreviousClose") or meta.get("previousClose")
        if len(closes) >= 2:
            # For 5d daily charts, if regularMarketPrice already matches last bar, previous bar is prior close
            if px is not None and abs(float(px) - closes[-1]) < max(0.01, abs(closes[-1]) * 0.0005):
                prev = closes[-2]
            else:
                prev = meta.get("previousClose") or closes[-1]
        if px is not None and float(px) > 0:
            px_f = float(px)
            prev_f = float(prev) if prev and float(prev) > 0 else px_f
            chg_pct = round(((px_f - prev_f) / prev_f) * 100.0, 2) if prev_f > 0 else 0.0
            return {
                "symbol": symbol,
                "name_en": name_en,
                "name_zh": name_zh,
                "category": category,
                "weight": weight,
                "price": round(px_f, 2),
                "prev_close": round(prev_f, 2),
                "change_pct": chg_pct,
                "change_pts": round(px_f - prev_f, 2),
                "is_live": True,
            }

    px, prev = cls._DETERMINISTIC_QUOTES.get(symbol, (100.0, 100.0))
    return {
        "symbol": symbol,
        "name_en": name_en,
        "name_zh": name_zh,
        "category": category,
        "weight": weight,
        "price": round(px, 2),
        "prev_close": round(prev, 2),
        "change_pct": round(((px - prev) / prev) * 100.0, 2) if prev else 0.0,
        "change_pts": round(px - prev, 2),
        "is_live": False,
    }

def _parse_intraday_bars(cls, chart: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not chart:
        return []
    ny_tz = _facade()._get_ny_tz()
    ts_list = chart.get("timestamp") or []
    q = (chart.get("indicators", {}).get("quote") or [{}])[0]
    opens = q.get("open") or []
    highs = q.get("high") or []
    lows = q.get("low") or []
    closes = q.get("close") or []
    vols = q.get("volume") or []

    bars: List[Dict[str, Any]] = []
    for idx, ts in enumerate(ts_list):
        if idx >= len(closes):
            break
        c = closes[idx]
        h = highs[idx] if idx < len(highs) else c
        l = lows[idx] if idx < len(lows) else c
        o = opens[idx] if idx < len(opens) else c
        v = vols[idx] if idx < len(vols) else 0
        if c is None or h is None or l is None:
            continue
        dt_et = datetime.datetime.fromtimestamp(int(ts), tz=datetime.timezone.utc).astimezone(ny_tz)
        bars.append({
            "ts": int(ts),
            "dt_et": dt_et,
            "open": float(o if o is not None else c),
            "high": float(h),
            "low": float(l),
            "close": float(c),
            "volume": float(v) if (v is not None and float(v) > 0.0) else 0.0,
        })
    return bars

def generate_deterministic_nq_15m_bars(cls, now_et: Optional[datetime.datetime] = None) -> List[Dict[str, Any]]:
    """Deterministic 5-day 15m NQ=F bar generator for offline/unit-test usage."""
    ny_tz = _facade()._get_ny_tz()
    ref = now_et or datetime.datetime(2026, 12, 2, 9, 18, tzinfo=ny_tz)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=ny_tz)
    bars: List[Dict[str, Any]] = []
    start_dt = ref - datetime.timedelta(days=5)
    steps = int((ref - start_dt).total_seconds() // 900)
    px = 21240.0
    for i in range(steps + 1):
        dt_i = start_dt + datetime.timedelta(minutes=15 * i)
        if dt_i.weekday() == 5 or (dt_i.weekday() == 6 and dt_i.hour < 18):
            continue
        drift = 0.45 + math.sin(i * 0.17) * 14.0 + math.cos(i * 0.41) * 6.0
        o = px
        c = max(18000.0, px + drift)
        h = max(o, c) + 8.5
        l = min(o, c) - 8.0
        bars.append({
            "ts": int(dt_i.timestamp()),
            "dt_et": dt_i,
            "open": round(o, 2),
            "high": round(h, 2),
            "low": round(l, 2),
            "close": round(c, 2),
            "volume": round(1200.0 + abs(drift) * 45.0, 1),
        })
        px = c
    return bars

def slice_nq_sessions_and_profile(
    cls,
    bars_15m: List[Dict[str, Any]],
    ref_now_et: Optional[datetime.datetime] = None,
) -> Dict[str, Any]:
    """
    Segments NQ=F 15m bars into Asia (18:00-03:00 ET), Europe (03:00-08:00 ET),
    and US Pre-Market (08:00-09:30 ET), detects overnight sweeps, and computes
    5D Volume Profile (VAH / POC / VAL) & 5D Anchored VWAP.
    """
    ny_tz = _facade()._get_ny_tz()
    if not bars_15m:
        return {
            "asia": {"high": None, "low": None, "open": None, "close": None, "change_pct": 0.0, "bar_count": 0},
            "europe": {"high": None, "low": None, "open": None, "close": None, "change_pct": 0.0, "bar_count": 0},
            "us_pre": {"high": None, "low": None, "open": None, "close": None, "change_pct": 0.0, "bar_count": 0},
            "sweep_status": "UNAVAILABLE",
            "sweep_label_en": "Intraday futures bars unavailable",
            "sweep_label_zh": "暂无纳指期货隔夜分时段数据",
            "volume_profile": {"vah": None, "poc": None, "val": None, "vwap_5d": None},
            "overnight_high": None,
            "overnight_low": None,
            "prior_cash_close": None,
            "current_nq": None,
            "overnight_change_pct": None,
        }

    latest_dt = ref_now_et or bars_15m[-1]["dt_et"]
    if latest_dt.tzinfo is None:
        latest_dt = latest_dt.replace(tzinfo=ny_tz)

    # Anchor overnight cycle to the most recent trading morning's 00:00 ET (or current day if >= 18:00 ET)
    if latest_dt.hour >= 18:
        cycle_origin = latest_dt.replace(hour=18, minute=0, second=0, microsecond=0)
        asia_start = cycle_origin
        asia_end = (cycle_origin + datetime.timedelta(days=1)).replace(hour=3, minute=0)
        eu_start = asia_end
        eu_end = eu_start.replace(hour=8, minute=0)
        us_start = eu_end
        us_end = us_start.replace(hour=9, minute=30)
    else:
        today_0 = latest_dt.replace(hour=0, minute=0, second=0, microsecond=0)
        # Step back to previous evening 18:00 ET (if Monday morning, step back over weekend to Friday/Sunday 18:00)
        prev_day = today_0 - datetime.timedelta(days=1)
        asia_start = prev_day.replace(hour=18, minute=0)
        asia_end = today_0.replace(hour=3, minute=0)
        eu_start = asia_end
        eu_end = today_0.replace(hour=8, minute=0)
        us_start = eu_end
        us_end = today_0.replace(hour=9, minute=30)

    asia_bars = [b for b in bars_15m if asia_start <= b["dt_et"] < asia_end]
    eu_bars = [b for b in bars_15m if eu_start <= b["dt_et"] < eu_end]
    us_bars = [b for b in bars_15m if us_start <= b["dt_et"] < us_end]

    # Prior cash close anchor: last bar at or before official cash close (16:00 ET / 13:00 ET early close)
    prior_bars = [b for b in bars_15m if b["dt_et"] < asia_start]
    if prior_bars:
        last_prior_day = prior_bars[-1]["dt_et"].date()
        close_hhmm = 1300 if is_us_early_close_day(last_prior_day) else 1600
        cash_bars = [
            b for b in prior_bars
            if b["dt_et"].date() == last_prior_day
            and (b["dt_et"].hour * 100 + b["dt_et"].minute) <= close_hhmm
        ]
        prior_cash_close = round((cash_bars[-1] if cash_bars else prior_bars[-1])["close"], 2)
    else:
        prior_cash_close = round(bars_15m[0]["open"], 2)

    def _summarize_session(s_bars: List[Dict[str, Any]], anchor_px: Optional[float]) -> Dict[str, Any]:
        if not s_bars:
            return {"high": None, "low": None, "open": None, "close": None, "change_pct": 0.0, "bar_count": 0}
        o = s_bars[0]["open"]
        c = s_bars[-1]["close"]
        h = max(b["high"] for b in s_bars)
        l = min(b["low"] for b in s_bars)
        ref = anchor_px if anchor_px and anchor_px > 0 else o
        chg = round(((c - ref) / ref) * 100.0, 2) if ref and ref > 0 else 0.0
        return {
            "high": round(h, 2),
            "low": round(l, 2),
            "open": round(o, 2),
            "close": round(c, 2),
            "change_pct": chg,
            "bar_count": len(s_bars),
        }

    asia = _summarize_session(asia_bars, prior_cash_close)
    eu_anchor = asia["close"] if asia["close"] else prior_cash_close
    europe = _summarize_session(eu_bars, eu_anchor)
    us_anchor = europe["close"] if europe["close"] else eu_anchor
    us_pre = _summarize_session(us_bars, us_anchor)

    overnight_all = asia_bars + eu_bars + us_bars
    overnight_high = round(max(b["high"] for b in overnight_all), 2) if overnight_all else None
    overnight_low = round(min(b["low"] for b in overnight_all), 2) if overnight_all else None
    current_nq = overnight_all[-1]["close"] if overnight_all else bars_15m[-1]["close"]
    overnight_change_pct = (
        round(((current_nq / prior_cash_close) - 1.0) * 100.0, 2)
        if (prior_cash_close is not None and prior_cash_close > 0.0)
        else None
    )

    # Sweep Detection (Asia vs Europe/US Pre-Market)
    if europe["bar_count"] == 0 and us_pre["bar_count"] == 0:
        sweep_status = "ASIA_IN_PROGRESS"
        sweep_en = "Asia session underway — Europe/Pre-Market liquidity sweep window opens at 03:00 ET."
        sweep_zh = "亚洲交易时段进行中 —— 欧盘与美盘盘前流动性扫荡窗口将于 03:00 ET 开启。"
    else:
        sweep_status = "INSIDE_ASIA_RANGE"
        sweep_en = "Range-bound inside Asia highs/lows — wait for 09:30–10:00 ET Clearing Range break."
        sweep_zh = "欧盘及美盘盘前仍处于亚洲高低点区间内震荡 —— 耐心等待 09:30–10:00 ET 清理区间突破。"

    if asia["high"] is not None and europe["high"] is not None:
        broke_high = europe["high"] > asia["high"] or (us_pre["high"] is not None and us_pre["high"] > asia["high"])
        broke_low = europe["low"] < asia["low"] or (us_pre["low"] is not None and us_pre["low"] < asia["low"])
        if broke_high and not broke_low:
            if current_nq >= asia["high"]:
                sweep_status = "SWEPT_ASIA_HIGH_AND_HELD"
                sweep_en = f"Europe/Pre-Market swept above Asia High ({asia['high']}) and held — constructive bid."
                sweep_zh = f"欧盘与盘前上破亚洲高点 ({asia['high']}) 并站稳 —— 隔夜多头承接较强。"
            else:
                sweep_status = "SWEPT_ASIA_HIGH_REJECTED"
                sweep_en = f"Europe probed Asia High ({asia['high']}) and rejected back below — bull trap caution."
                sweep_zh = f"欧盘刺破亚洲高点 ({asia['high']}) 后回落跌回区间 —— 警惕诱多假突破。"
        elif broke_low and not broke_high:
            if current_nq <= asia["low"]:
                sweep_status = "SWEPT_ASIA_LOW_AND_HELD"
                sweep_en = f"Europe/Pre-Market broke below Asia Low ({asia['low']}) and stayed weak — bearish pressure."
                sweep_zh = f"欧盘与盘前跌破亚洲低点 ({asia['low']}) 且未收回 —— 隔夜卖压延续。"
            else:
                sweep_status = "SWEPT_ASIA_LOW_RECLAIMED"
                sweep_en = f"Europe swept Asia Low ({asia['low']}) then reclaimed above — bear trap reversal signal."
                sweep_zh = f"欧盘下杀跌破亚洲低点 ({asia['low']}) 后快速收回 —— 出现空头陷阱反抽信号。"
        elif broke_high and broke_low:
            sweep_status = "OUTSIDE_EXPANSION"
            sweep_en = "Overnight wiped both Asia High and Asia Low — wide two-way volatility."
            sweep_zh = "隔夜同时扫荡亚洲高点与低点 —— 双向宽幅震荡格局。"

    # 5D Volume Profile (24 bins) & 5D Anchored VWAP
    vp_result = cls._compute_volume_profile(bars_15m, num_bins=24)

    return {
        "asia": asia,
        "europe": europe,
        "us_pre": us_pre,
        "sweep_status": sweep_status,
        "sweep_label_en": sweep_en,
        "sweep_label_zh": sweep_zh,
        "volume_profile": vp_result,
        "overnight_high": overnight_high,
        "overnight_low": overnight_low,
        "prior_cash_close": prior_cash_close,
        "current_nq": round(current_nq, 2),
        "overnight_change_pct": overnight_change_pct,
    }

def _compute_volume_profile(bars: List[Dict[str, Any]], num_bins: int = 24) -> Dict[str, Optional[float]]:
    if not bars:
        return {"vah": None, "poc": None, "val": None, "vwap_5d": None}
    vol_bars = [b for b in bars if float(b.get("volume") or 0.0) > 0.0]
    use_bars = vol_bars if vol_bars else bars
    has_real_vol = bool(vol_bars)
    min_p = min(b["low"] for b in use_bars)
    max_p = max(b["high"] for b in use_bars)
    if max_p <= min_p:
        px = round(use_bars[-1]["close"], 2)
        return {"vah": px, "poc": px, "val": px, "vwap_5d": px}

    step = (max_p - min_p) / num_bins
    bin_vols = [0.0] * num_bins
    pv_sum = 0.0
    vol_sum = 0.0
    for b in use_bars:
        tp = (b["high"] + b["low"] + b["close"]) / 3.0
        v = float(b.get("volume") or 0.0) if has_real_vol else 1.0
        pv_sum += tp * v
        vol_sum += v
        idx = min(num_bins - 1, max(0, int((tp - min_p) / step)))
        bin_vols[idx] += v

    poc_idx = max(range(num_bins), key=lambda i: bin_vols[i])
    poc_price = round(min_p + (poc_idx + 0.5) * step, 2)

    # Expand outward from POC until >= 70% of total volume is captured
    target_vol = vol_sum * 0.70
    covered = bin_vols[poc_idx]
    low_idx = poc_idx
    high_idx = poc_idx
    while covered < target_vol and (low_idx > 0 or high_idx < num_bins - 1):
        left_v = bin_vols[low_idx - 1] if low_idx > 0 else -1.0
        right_v = bin_vols[high_idx + 1] if high_idx < num_bins - 1 else -1.0
        if right_v >= left_v and high_idx < num_bins - 1:
            high_idx += 1
            covered += bin_vols[high_idx]
        elif low_idx > 0:
            low_idx -= 1
            covered += bin_vols[low_idx]
        else:
            break

    val_price = round(min_p + low_idx * step, 2)
    vah_price = round(min_p + (high_idx + 1) * step, 2)
    vwap = round(pv_sum / vol_sum, 2) if vol_sum > 0 else poc_price
    return {"vah": vah_price, "poc": poc_price, "val": val_price, "vwap_5d": vwap}
