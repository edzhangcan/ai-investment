"""_facade().PreMarketEngine ranges domain logic (zero LLM deps)."""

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
    get_market_structure_events,
    get_next_trading_day,
    get_ny_tz,
    is_opex_day,
    is_us_market_holiday,
)
from backend.data_sources.market_gateway import MarketDataGateway


def _facade():
    return sys.modules["backend.engines.pre_market_engine"]


def fetch_json_resilient(*args, **kwargs):
    return _facade().fetch_json_resilient(*args, **kwargs)


def compute_temperature(
    cls,
    futures_quotes: Dict[str, Dict[str, Any]],
    asia_indices: List[Dict[str, Any]],
    europe_indices: List[Dict[str, Any]],
    nq_sessions: Dict[str, Any],
    calendar_events: List[Dict[str, Any]],
    holdings_ranges: List[Dict[str, Any]],
    overnight_news: List[Dict[str, Any]],
    today_date: datetime.date,
    calendar_source: str = "FOREXFACTORY_LIVE",
) -> Dict[str, Any]:
    """
    5-Factor Deterministic Pre-Market Temperature (0-100):
    1. US Futures & Session Handoff (30%)
    2. Global Equity Breadth Asia+Europe (20%)
    3. Implied Volatility & Vol Stress (20%)
    4. Cross-Asset Liquidity Pulse (15%)
    5. Catalyst & Headline Risk Density (15%)
    """
    def _clamp(v: float, lo: float = 5.0, hi: float = 95.0) -> float:
        return round(max(lo, min(hi, v)), 1)

    is_offline_mode = (calendar_source == "DETERMINISTIC_OFFLINE")
    nq_q = futures_quotes.get("NQ=F", {})
    es_q = futures_quotes.get("ES=F", {})
    rty_q = futures_quotes.get("RTY=F", {})
    ov_nq_chg = nq_sessions.get("overnight_change_pct")
    nq_chg = float(ov_nq_chg) if ov_nq_chg is not None else float(nq_q.get("change_pct") or 0.0)
    es_chg = float(es_q.get("change_pct") or 0.0)
    rty_chg = float(rty_q.get("change_pct") or 0.0)
    fut_pairs = [(nq_q, 0.60, nq_chg), (es_q, 0.25, es_chg), (rty_q, 0.15, rty_chg)]
    live_fut = [(q, wt, chg) for q, wt, chg in fut_pairs if is_offline_mode or q.get("is_live", True)]
    if live_fut:
        w_fut_tot = sum(wt for _, wt, _ in live_fut)
        weighted_fut = sum(wt * chg for _, wt, chg in live_fut) / max(w_fut_tot, 1e-6)
    else:
        weighted_fut = 0.0

    sweep = nq_sessions.get("sweep_status", "INSIDE_ASIA_RANGE")
    sweep_bonus = 6.0 if sweep in ("SWEPT_ASIA_HIGH_AND_HELD", "SWEPT_ASIA_LOW_RECLAIMED") else (
        -6.0 if sweep in ("SWEPT_ASIA_LOW_AND_HELD", "SWEPT_ASIA_HIGH_REJECTED") else 0.0
    )
    f1_score = _clamp(50.0 + weighted_fut * 25.0 + sweep_bonus)

    def _region_avg(items: List[Dict[str, Any]]) -> Tuple[float, float]:
        if not items:
            return 0.0, 0.5
        pool = items if is_offline_mode else ([x for x in items if x.get("is_live", True)] or [])
        if not pool:
            return 0.0, 0.5
        w_sum = sum(float(x.get("weight", 1.0)) for x in pool)
        avg = sum(float(x.get("change_pct", 0.0)) * float(x.get("weight", 1.0)) for x in pool) / max(w_sum, 1.0)
        green = sum(1 for x in pool if float(x.get("change_pct", 0.0)) > 0) / len(pool)
        return avg, green

    asia_avg, asia_green = _region_avg(asia_indices)
    eu_avg, eu_green = _region_avg(europe_indices)
    global_avg = 0.50 * asia_avg + 0.50 * eu_avg
    global_breadth = 0.50 * asia_green + 0.50 * eu_green
    f2_score = _clamp(50.0 + global_avg * 22.0 + (global_breadth - 0.50) * 20.0)

    vxn_q = futures_quotes.get("^VXN", {})
    vxn_px = float(vxn_q.get("price") or 28.0)
    if not is_offline_mode and not vxn_q.get("is_live", True):
        vxn_px = max(28.0, vxn_px)
    vix_px = float(futures_quotes.get("^VIX", {}).get("price") or 0.0)
    vix3m_px = float(futures_quotes.get("^VIX3M", {}).get("price") or 0.0)
    vix_chg = float(futures_quotes.get("^VIX", {}).get("change_pct") or 0.0)
    vix_term_ratio = round(vix_px / vix3m_px, 3) if (vix_px > 0 and vix3m_px > 0) else None
    if vxn_px < 18.0:
        vxn_base = 78.0
    elif vxn_px < 24.0:
        vxn_base = 62.0
    elif vxn_px < 30.0:
        vxn_base = 45.0
    elif vxn_px < 36.0:
        vxn_base = 28.0
    else:
        vxn_base = 12.0
    vol_adj = max(-20.0, min(20.0, -vix_chg * 2.5))
    if vix_term_ratio is not None and vix_term_ratio >= 1.0:
        vol_adj -= 10.0  # VIX backwardation (acute near-term panic)
    f3_score = _clamp(vxn_base + vol_adj)

    tnx_px = float(futures_quotes.get("^TNX", {}).get("price") or 0.0)
    tnx_chg = float(futures_quotes.get("^TNX", {}).get("change_pct") or 0.0)
    dxy_px = float(futures_quotes.get("DX-Y.NYB", {}).get("price") or 0.0)
    dxy_chg = float(futures_quotes.get("DX-Y.NYB", {}).get("change_pct") or 0.0)
    jpy_chg = float(futures_quotes.get("JPY=X", {}).get("change_pct") or 0.0)
    hyg_chg = float(futures_quotes.get("HYG", {}).get("change_pct") or 0.0)
    btc_chg = float(futures_quotes.get("BTC-USD", {}).get("change_pct") or 0.0)
    f4 = 50.0
    if tnx_chg >= 1.5:
        f4 -= 12.0
    elif tnx_chg <= -1.5:
        f4 += 8.0
    if tnx_px >= 5.0:
        f4 -= 12.0
    elif tnx_px >= 4.75:
        f4 -= 8.0
    if dxy_chg >= 0.5:
        f4 -= 8.0
    elif dxy_chg <= -0.5:
        f4 += 6.0
    if dxy_px >= 105.0:
        f4 -= 6.0
    if jpy_chg <= -0.8:  # Yen strengthening sharply = carry trade unwind stress
        f4 -= 14.0
    if hyg_chg <= -0.45:  # High-yield credit risk-off confirmation
        f4 -= 8.0
    elif hyg_chg >= 0.45:
        f4 += 4.0
    if btc_chg >= 2.5:
        f4 += 7.0
    elif btc_chg <= -2.5:
        f4 -= 7.0
    f4_score = _clamp(f4)

    today_events = [e for e in calendar_events if e.get("is_today")]
    high_cnt = sum(1 for e in today_events if e.get("impact") == "High")
    med_cnt = sum(1 for e in today_events if e.get("impact") == "Medium")
    opex_flag, _ = is_opex_day(today_date)
    earnings_today = any(h.get("days_to_earnings") == 0 for h in holdings_ranges)

    f5_base = 35.0 if calendar_source == "UNAVAILABLE" else 65.0
    f5 = f5_base - min(45.0, high_cnt * 18.0) - (8.0 if med_cnt >= 3 else 0.0) - (8.0 if opex_flag else 0.0) - (10.0 if earnings_today else 0.0)
    pos_news = sum(1 for n in overnight_news if str(n.get("sentiment", "")).upper() in ("POSITIVE", "BULLISH"))
    neg_news = sum(1 for n in overnight_news if str(n.get("sentiment", "")).upper() in ("NEGATIVE", "BEARISH"))
    if pos_news > neg_news:
        f5 += 6.0
    elif neg_news > pos_news:
        f5 -= 8.0
    f5_score = _clamp(f5)

    total = round(0.30 * f1_score + 0.20 * f2_score + 0.20 * f3_score + 0.15 * f4_score + 0.15 * f5_score, 1)

    if total < 25.0:
        state, label_en, label_zh = "FREEZE", "Freeze / Risk-Off", "冰点避险"
    elif total < 45.0:
        state, label_en, label_zh = "COOL", "Cool / Cautious", "偏冷谨慎"
    elif total < 60.0:
        state, label_en, label_zh = "NEUTRAL", "Neutral / Balanced", "中性均衡"
    elif total < 80.0:
        state, label_en, label_zh = "WARM", "Warm / Constructive", "温和偏多"
    else:
        state, label_en, label_zh = "HOT", "Hot / Overheated (Do Not Chase)", "过热防追"

    factors = [
        {
            "key": "futures_handoff",
            "weight_pct": 30,
            "score": f1_score,
            "label_en": "US Futures & Session Handoff",
            "label_zh": "美股期指与跨时区交接",
            "summary_en": f"NQ {nq_chg:+.2f}% · ES {es_chg:+.2f}% · RTY {rty_chg:+.2f}% ({sweep.replace('_', ' ').title()})",
            "summary_zh": f"纳指期货 {nq_chg:+.2f}% · 标普 {es_chg:+.2f}% · 罗素 {rty_chg:+.2f}%",
        },
        {
            "key": "global_breadth",
            "weight_pct": 20,
            "score": f2_score,
            "label_en": "Asia & Europe Equity Breadth",
            "label_zh": "亚太与欧洲股市广度",
            "summary_en": f"Asia avg {asia_avg:+.2f}% · Europe avg {eu_avg:+.2f}% ({int(round(global_breadth * 100))}% green)",
            "summary_zh": f"亚太均值 {asia_avg:+.2f}% · 欧洲均值 {eu_avg:+.2f}%（{int(round(global_breadth * 100))}% 上涨）",
        },
        {
            "key": "volatility_regime",
            "weight_pct": 20,
            "score": f3_score,
            "label_en": "Implied Vol & Term Structure (^VXN / ^VIX)",
            "label_zh": "隐含波动率与期限结构 (^VXN / ^VIX)",
            "summary_en": (
                f"^VXN {vxn_px:.2f} · ^VIX Δ {vix_chg:+.2f}%"
                + (f" · VIX/VIX3M {vix_term_ratio:.2f}{' (BACKWARDATION)' if vix_term_ratio >= 1.0 else ''}" if vix_term_ratio is not None else "")
            ),
            "summary_zh": (
                f"纳指波动率 ^VXN {vxn_px:.2f} · VIX 变化 {vix_chg:+.2f}%"
                + (f" · VIX/VIX3M {vix_term_ratio:.2f}{'（倒挂恐慌）' if vix_term_ratio >= 1.0 else ''}" if vix_term_ratio is not None else "")
            ),
        },
        {
            "key": "cross_asset_pulse",
            "weight_pct": 15,
            "score": f4_score,
            "label_en": "Yields, Dollar, Credit & Liquidity",
            "label_zh": "美债利率、美元、信用债与流动性",
            "summary_en": (
                f"10Y {f'{tnx_px:.2f}% ' if tnx_px > 0 else ''}({tnx_chg:+.2f}%) · "
                f"DXY {f'{dxy_px:.1f} ' if dxy_px > 0 else ''}({dxy_chg:+.2f}%) · "
                f"HYG {hyg_chg:+.2f}% · BTC {btc_chg:+.2f}%"
            ),
            "summary_zh": (
                f"10Y美债 {f'{tnx_px:.2f}% ' if tnx_px > 0 else ''}({tnx_chg:+.2f}%) · "
                f"美元 {f'{dxy_px:.1f} ' if dxy_px > 0 else ''}({dxy_chg:+.2f}%) · "
                f"高收益债 HYG {hyg_chg:+.2f}% · BTC {btc_chg:+.2f}%"
            ),
        },
        {
            "key": "catalyst_risk",
            "weight_pct": 15,
            "score": f5_score,
            "label_en": "Scheduled Catalysts & Headlines",
            "label_zh": "已知宏观日程与隔夜事件",
            "summary_en": f"{high_cnt} High-impact / {med_cnt} Med-impact today" + (" · OPEX" if opex_flag else ""),
            "summary_zh": f"今日 {high_cnt} 项高风险 / {med_cnt} 项中风险数据" + (" · 期权到期日" if opex_flag else ""),
        },
    ]

    return {
        "score": total,
        "state": state,
        "label_en": label_en,
        "label_zh": label_zh,
        "factors": factors,
    }

def predict_asset_range(
    cls,
    symbol: str,
    is_leveraged_index: bool = False,
    vxn_price: Optional[float] = None,
    holding_meta: Optional[Dict[str, Any]] = None,
    use_live: bool = True,
    force_refresh: bool = False,
    now_override: Optional[datetime.datetime] = None,
    index_leverage: float = 3.0,
) -> Dict[str, Any]:
    """
    Computes After-Hours / 23/5 Overnight / Pre-Market deltas, 1-sigma Implied + ATR-14 DPMR intraday range,
    Volume Profile (VAH/POC/VAL), 5D Anchored VWAP, Gap_Sigma, and Holding Guardrails.
    """
    sym = symbol.upper().strip()
    ny_tz = _facade()._get_ny_tz()
    now_et = now_override or datetime.datetime.now(ny_tz)
    if now_et.tzinfo is None:
        now_et = now_et.replace(tzinfo=ny_tz)
    else:
        now_et = now_et.astimezone(ny_tz)

    prior_close = 0.0
    after_hours_px: Optional[float] = None
    overnight_23_5_px: Optional[float] = None
    pre_market_px: Optional[float] = None
    pm_high: Optional[float] = None
    pm_low: Optional[float] = None
    prior_day_high: Optional[float] = None
    prior_day_low: Optional[float] = None
    atr_14 = 0.0
    rvol_20 = 24.0
    sma_50 = 0.0
    sma_200 = 0.0
    currency = "CAD" if sym.endswith(".TO") else "USD"
    company_name = (holding_meta or {}).get("company_name") or sym
    vp = {"vah": None, "poc": None, "val": None, "vwap_5d": None}
    next_earnings_date: Optional[str] = None
    days_to_earnings: Optional[int] = None
    is_live = False

    if use_live:
        prepost_chart = cls._fetch_yahoo_chart(
            sym, "interval=5m&range=2d&includePrePost=true", timeout=5.0, force_refresh=force_refresh
        )
        daily_chart = cls._fetch_yahoo_chart(
            sym, "interval=1d&range=1y", timeout=5.0, force_refresh=force_refresh
        )
        if daily_chart:
            meta = daily_chart.get("meta", {})
            currency = meta.get("currency") or currency
            company_name = meta.get("shortName") or meta.get("longName") or company_name
            q = (daily_chart.get("indicators", {}).get("quote") or [{}])[0]
            aligned = [
                (float(h), float(l), float(c))
                for h, l, c in zip(q.get("high") or [], q.get("low") or [], q.get("close") or [])
                if h is not None and l is not None and c is not None and float(c) > 0
            ]
            highs = [t[0] for t in aligned]
            lows = [t[1] for t in aligned]
            closes = [t[2] for t in aligned]
            if closes:
                is_live = True
                reg_px = meta.get("regularMarketPrice")
                # Most recent completed regular close
                prior_close = float(closes[-1])
                if len(closes) >= 2 and reg_px and abs(float(reg_px) - closes[-1]) < 0.0005 * closes[-1]:
                    # Keep latest close as prior regular close when market is closed / pre-market
                    prior_close = float(closes[-1])
                if highs and lows:
                    prior_day_high = round(float(highs[-1]), 2)
                    prior_day_low = round(float(lows[-1]), 2)
                if len(closes) >= 16:
                    trs = []
                    for i in range(1, len(closes)):
                        tr = max(
                            highs[i] - lows[i],
                            abs(highs[i] - closes[i - 1]),
                            abs(lows[i] - closes[i - 1]),
                        )
                        trs.append(tr)
                    if len(trs) >= 14:
                        atr = sum(trs[:14]) / 14.0
                        for tr in trs[14:]:
                            atr = (atr * 13.0 + tr) / 14.0
                        atr_14 = round(atr, 2)
                if len(closes) >= 21:
                    rets = [math.log(closes[i] / closes[i - 1]) for i in range(-20, 0) if closes[i - 1] > 0]
                    if rets:
                        mean_r = sum(rets) / len(rets)
                        var = sum((r - mean_r) ** 2 for r in rets) / max(1, len(rets) - 1)
                        rvol_20 = round(math.sqrt(var) * math.sqrt(252.0) * 100.0, 2)
                if len(closes) >= 50:
                    sma_50 = round(sum(closes[-50:]) / 50.0, 2)
                if len(closes) >= 200:
                    sma_200 = round(sum(closes[-200:]) / 200.0, 2)

        if prepost_chart:
            bars_5m = cls._parse_intraday_bars(prepost_chart)
            if bars_5m:
                is_live = True
                last_bar_date = bars_5m[-1]["dt_et"].date()
                today_et_date = now_et.date()
                now_hhmm = now_et.hour * 100 + now_et.minute
                is_post_close_rollover = bool(
                    now_et.weekday() < 5
                    and not is_us_market_holiday(today_et_date)
                    and now_hhmm >= 1600
                )
                today_reg_bars = [
                    b for b in bars_5m
                    if b["dt_et"].date() == today_et_date
                    and (b["dt_et"].hour > 9 or (b["dt_et"].hour == 9 and b["dt_et"].minute >= 30))
                    and b["dt_et"].hour < 16
                ]

                if is_post_close_rollover and today_reg_bars:
                    # After 16:00 ET on a trading day, roll anchor forward to TODAY's official cash close
                    # and track today's live 16:00-20:00 after-hours / 21:00+ overnight tape (not morning pre-market).
                    prior_close = round(today_reg_bars[-1]["close"], 2)
                    last_reg_date = today_et_date
                    ah_bars = [
                        b for b in bars_5m
                        if b["dt_et"].date() == today_et_date and 16 <= b["dt_et"].hour < 20
                    ]
                    if ah_bars:
                        after_hours_px = round(ah_bars[-1]["close"], 2)
                    overnight_bars = [
                        b for b in bars_5m
                        if b["dt_et"].date() == today_et_date and b["dt_et"].hour >= 21
                    ]
                    if overnight_bars:
                        overnight_23_5_px = round(overnight_bars[-1]["close"], 2)
                    if overnight_bars:
                        pm_high = round(max(b["high"] for b in overnight_bars), 2)
                        pm_low = round(min(b["low"] for b in overnight_bars), 2)
                    elif ah_bars:
                        pm_high = round(max(b["high"] for b in ah_bars), 2)
                        pm_low = round(min(b["low"] for b in ah_bars), 2)
                else:
                    # Regular close prior to overnight window: last bar with 09:30 <= t < 16:00 on previous trading day
                    reg_bars = [
                        b for b in bars_5m
                        if (b["dt_et"].hour > 9 or (b["dt_et"].hour == 9 and b["dt_et"].minute >= 30))
                        and b["dt_et"].hour < 16
                        and b["dt_et"].date() < today_et_date
                    ]
                    if reg_bars:
                        prior_close = round(reg_bars[-1]["close"], 2)
                        last_reg_date = reg_bars[-1]["dt_et"].date()
                    else:
                        last_reg_date = last_bar_date - datetime.timedelta(days=1)

                    ah_bars = [
                        b for b in bars_5m
                        if b["dt_et"].date() == last_reg_date and 16 <= b["dt_et"].hour < 20
                    ]
                    if ah_bars:
                        after_hours_px = round(ah_bars[-1]["close"], 2)

                    overnight_bars = [
                        b for b in bars_5m
                        if (b["dt_et"].date() == last_reg_date and b["dt_et"].hour >= 21)
                        or (b["dt_et"].date() == today_et_date and b["dt_et"].hour < 4)
                    ]
                    if overnight_bars:
                        overnight_23_5_px = round(overnight_bars[-1]["close"], 2)

                    pm_bars = [
                        b for b in bars_5m
                        if b["dt_et"].date() == today_et_date
                        and (
                            (4 <= b["dt_et"].hour < 9)
                            or (b["dt_et"].hour == 9 and b["dt_et"].minute < 30)
                        )
                    ]
                    if pm_bars:
                        pre_market_px = round(pm_bars[-1]["close"], 2)
                        pm_high = round(max(b["high"] for b in pm_bars), 2)
                        pm_low = round(min(b["low"] for b in pm_bars), 2)
                    elif overnight_bars:
                        pm_high = round(max(b["high"] for b in overnight_bars), 2)
                        pm_low = round(min(b["low"] for b in overnight_bars), 2)
                    elif ah_bars:
                        pm_high = round(max(b["high"] for b in ah_bars), 2)
                        pm_low = round(min(b["low"] for b in ah_bars), 2)

                vp = cls._compute_volume_profile(bars_5m, num_bins=20)

        if not is_leveraged_index:
            next_earnings_date = cls._fetch_next_earnings_date(sym, use_live=True)
            if next_earnings_date:
                try:
                    ed_date = datetime.date.fromisoformat(next_earnings_date)
                    days_to_earnings = (ed_date - now_et.date()).days
                except Exception:
                    days_to_earnings = None

    # Offline / missing-price safe baseline
    if prior_close <= 0:
        default_px, default_prev = cls._DETERMINISTIC_QUOTES.get(
            sym, (float((holding_meta or {}).get("buy_in_price") or 100.0), float((holding_meta or {}).get("buy_in_price") or 99.0))
        )
        prior_close = round(default_prev, 2)
        pre_market_px = round(default_px, 2)
        after_hours_px = round((default_px + default_prev) / 2.0, 2)
        eff_lev_fb = max(1.0, float(index_leverage or 3.0))
        atr_14 = round(prior_close * (0.015 * eff_lev_fb if is_leveraged_index else 0.024), 2)
        rvol_20 = round(21.0 * eff_lev_fb, 1) if is_leveraged_index else 28.0
        sma_50 = round(prior_close * 0.96, 2)
        sma_200 = round(prior_close * 0.89, 2)
        prior_day_high = round(prior_close * 1.015, 2)
        prior_day_low = round(prior_close * 0.985, 2)
        pm_high = round(pre_market_px * 1.006, 2)
        pm_low = round(pre_market_px * 0.994, 2)
        vp = {
            "vah": round(prior_close * 1.012, 2),
            "poc": round(prior_close * 1.001, 2),
            "val": round(prior_close * 0.989, 2),
            "vwap_5d": round(prior_close * 0.998, 2),
        }

    if pre_market_px is not None:
        ref_price = round(pre_market_px, 2)
        ref_price_session = "PRE_MARKET"
    elif overnight_23_5_px is not None:
        ref_price = round(overnight_23_5_px, 2)
        ref_price_session = "OVERNIGHT_23_5"
    elif after_hours_px is not None:
        ref_price = round(after_hours_px, 2)
        ref_price_session = "AFTER_HOURS"
    else:
        ref_price = round(prior_close, 2)
        ref_price_session = "PRIOR_CLOSE"

    ah_change_pct = round(((after_hours_px - prior_close) / prior_close) * 100.0, 2) if (after_hours_px and prior_close > 0) else 0.0
    overnight_anchor = after_hours_px if (after_hours_px and after_hours_px > 0) else prior_close
    overnight_23_5_change_pct = (
        round(((overnight_23_5_px - overnight_anchor) / overnight_anchor) * 100.0, 2)
        if (overnight_23_5_px and overnight_anchor > 0)
        else 0.0
    )
    pm_anchor = (
        overnight_23_5_px if (overnight_23_5_px and overnight_23_5_px > 0)
        else (after_hours_px if (after_hours_px and after_hours_px > 0) else prior_close)
    )
    pm_change_pct = round(((pre_market_px - pm_anchor) / pm_anchor) * 100.0, 2) if (pre_market_px and pm_anchor > 0) else 0.0
    overnight_gap_pct = round(((ref_price - prior_close) / prior_close) * 100.0, 2) if prior_close > 0 else 0.0

    # 1-sigma Remaining Regular-Session Move % (~65% of 24h daily variance falls inside 09:30-16:00 ET)
    intraday_scale = math.sqrt(0.65)
    atr_pct = ((atr_14 / prior_close) * 100.0 * intraday_scale) if (atr_14 > 0 and prior_close > 0) else (3.6 if is_leveraged_index else 1.9)
    if is_leveraged_index:
        eff_lev = max(1.0, float(index_leverage or 3.0))
        if vxn_price and vxn_price > 0:
            vxn_lev_intraday = eff_lev * (vxn_price / math.sqrt(252.0)) * intraday_scale
            em_1sigma_pct = 0.60 * vxn_lev_intraday + 0.40 * atr_pct
        else:
            em_1sigma_pct = atr_pct
    else:
        rvol_intraday = (rvol_20 / math.sqrt(252.0)) * intraday_scale
        em_1sigma_pct = 0.50 * rvol_intraday + 0.50 * atr_pct

    em_1sigma_pct = round(max(0.6, min(15.0, em_1sigma_pct)), 2)

    expected_low = round(ref_price * (1.0 - em_1sigma_pct / 100.0), 2)
    expected_high = round(ref_price * (1.0 + em_1sigma_pct / 100.0), 2)
    stress_low = round(ref_price * (1.0 - 1.5 * em_1sigma_pct / 100.0), 2)
    stretch_high = round(ref_price * (1.0 + 1.5 * em_1sigma_pct / 100.0), 2)
    gap_sigma = round(abs(overnight_gap_pct) / max(em_1sigma_pct, 0.25), 2)

    # Holding Guardrail Overlay
    falsification_floor: Optional[float] = None
    target_sell_price: Optional[float] = None
    buy_in_price: Optional[float] = None
    shares_held: Optional[float] = None
    unrealized_pnl_pct: Optional[float] = None

    if holding_meta:
        buy_in_price = float(holding_meta.get("buy_in_price") or 0.0) or None
        shares_held = float(holding_meta.get("shares_held") or 0.0) or None
        target_sell_price = float(holding_meta.get("target_sell_price") or 0.0) or None
        if buy_in_price and buy_in_price > 0:
            unrealized_pnl_pct = round(((ref_price - buy_in_price) / buy_in_price) * 100.0, 2)
        try:
            from backend.services.alert_engine import PriceAlertEngine
            floor_info = PriceAlertEngine.compute_adaptive_falsification_floor(
                current_price=ref_price,
                sma_50=sma_50,
                sma_200=sma_200,
                buy_in_price=buy_in_price,
                atr_14=atr_14,
            )
            falsification_floor = round(float(floor_info.get("falsification_floor") or 0.0), 2) or None
        except Exception:
            if sma_200 > 0:
                falsification_floor = round(sma_200 * 0.97, 2)

    # Strict Status Flag Precedence
    status_flag = "NORMAL_RANGE"
    status_label_en = "Normal Expected Range"
    status_label_zh = "正常波动区间"
    if falsification_floor and (ref_price <= falsification_floor * 1.015 or expected_low < falsification_floor):
        status_flag = "FLOOR_THREAT"
        status_label_en = "Near Falsification Floor"
        status_label_zh = "逼近证伪底线"
    elif days_to_earnings is not None and 0 <= days_to_earnings <= 2:
        status_flag = "EARNINGS_HOT_ZONE"
        status_label_en = f"Earnings Hot Zone ({days_to_earnings}d)"
        status_label_zh = f"财报窗口预警 ({days_to_earnings}天)"
    elif overnight_gap_pct > 0 and gap_sigma >= 0.70:
        status_flag = "CHASE_TRAP"
        status_label_en = f"Chase Trap (+{gap_sigma:.2f}σ Gap)"
        status_label_zh = f"防追高警告 (+{gap_sigma:.2f}σ 跳空)"
    elif overnight_gap_pct < 0 and gap_sigma >= 0.70:
        status_flag = "GAP_DOWN_SHOCK"
        status_label_en = f"Gap-Down Shock (-{gap_sigma:.2f}σ)"
        status_label_zh = f"低开冲击 (-{gap_sigma:.2f}σ)"
    elif days_to_earnings is not None and 3 <= days_to_earnings <= 10:
        status_flag = "EARNINGS_APPROACHING"
        status_label_en = f"Earnings Watch ({days_to_earnings}d)"
        status_label_zh = f"临近财报窗口 ({days_to_earnings}天)"
    elif target_sell_price and expected_high >= target_sell_price:
        status_flag = "PROFIT_TARGET_TEST"
        status_label_en = "Testing Profit Target"
        status_label_zh = "测试止盈目标"

    return {
        "symbol": sym,
        "company_name": company_name,
        "is_leveraged_index": is_leveraged_index,
        "currency": currency,
        "prior_close": round(prior_close, 2),
        "after_hours_price": after_hours_px,
        "after_hours_change_pct": ah_change_pct,
        "overnight_23_5_price": overnight_23_5_px,
        "overnight_23_5_change_pct": overnight_23_5_change_pct,
        "pre_market_price": pre_market_px,
        "pre_market_change_pct": pm_change_pct,
        "ref_price": ref_price,
        "ref_price_session": ref_price_session,
        "overnight_gap_pct": overnight_gap_pct,
        "gap_sigma": gap_sigma,
        "em_1sigma_pct": em_1sigma_pct,
        "stress_low": stress_low,
        "expected_low": expected_low,
        "expected_high": expected_high,
        "stretch_high": stretch_high,
        "atr_14": atr_14,
        "rvol_20_pct": rvol_20,
        "prior_day_high": prior_day_high,
        "prior_day_low": prior_day_low,
        "pre_market_high": pm_high,
        "pre_market_low": pm_low,
        "vah": vp["vah"],
        "poc": vp["poc"],
        "val": vp["val"],
        "vwap_2d": vp["vwap_5d"],
        "vwap_5d": vp["vwap_5d"],
        "earnings_iv_warning": bool(days_to_earnings is not None and 0 <= days_to_earnings <= 2),
        "sma_50": sma_50 or None,
        "sma_200": sma_200 or None,
        "buy_in_price": buy_in_price,
        "shares_held": shares_held,
        "unrealized_pnl_pct": unrealized_pnl_pct,
        "falsification_floor": falsification_floor,
        "target_sell_price": target_sell_price,
        "next_earnings_date": next_earnings_date,
        "days_to_earnings": days_to_earnings,
        "status_flag": status_flag,
        "status_label_en": status_label_en,
        "status_label_zh": status_label_zh,
        "is_live": is_live,
    }

def evaluate_stand_down(
    cls,
    futures_quotes: Dict[str, Dict[str, Any]],
    tqqq_range: Dict[str, Any],
    calendar_events: List[Dict[str, Any]],
    holdings_ranges: List[Dict[str, Any]],
    today_date: datetime.date,
    leverage: float = 3.0,
    calendar_source: str = "FOREXFACTORY_LIVE",
    nq_sessions: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Implements Raghee's Abnormal-Volatility / Overlapping-Catalyst Stand-Down Guard."""
    ov_nq_chg = (nq_sessions or {}).get("overnight_change_pct")
    nq_gap = abs(float(ov_nq_chg) if ov_nq_chg is not None else float(futures_quotes.get("NQ=F", {}).get("change_pct") or 0.0))
    vxn_q = futures_quotes.get("^VXN", {})
    vxn = float(vxn_q.get("price") or 28.0)
    if calendar_source != "DETERMINISTIC_OFFLINE" and not vxn_q.get("is_live", True):
        vxn = max(28.0, vxn)
    vix_px = float(futures_quotes.get("^VIX", {}).get("price") or 0.0)
    vix3m_px = float(futures_quotes.get("^VIX3M", {}).get("price") or 0.0)
    vix_term_ratio = round(vix_px / vix3m_px, 3) if (vix_px > 0 and vix3m_px > 0) else None
    vix_chg = float(futures_quotes.get("^VIX", {}).get("change_pct") or 0.0)
    tnx_px = float(futures_quotes.get("^TNX", {}).get("price") or 0.0)
    dxy_px = float(futures_quotes.get("DX-Y.NYB", {}).get("price") or 0.0)
    hyg_chg = float(futures_quotes.get("HYG", {}).get("change_pct") or 0.0)
    primary_sym = str(tqqq_range.get("symbol") or "TQQQ")
    tqqq_gap_sigma = float(tqqq_range.get("gap_sigma") or 0.0)
    tqqq_abs_gap = abs(float(tqqq_range.get("overnight_gap_pct") or 0.0))
    eff_lev = float(leverage or 3.0)
    abs_sd_thresh = 3.0 if eff_lev >= 2.5 else (2.0 if eff_lev >= 1.5 else 1.2)
    abs_ec_thresh = 2.0 if eff_lev >= 2.5 else (1.35 if eff_lev >= 1.5 else 0.8)

    today_events = [e for e in calendar_events if e.get("is_today")]
    high_events = [e for e in today_events if e.get("impact") == "High"]
    major_event = any(e.get("is_high_risk_event") for e in high_events)
    opex_flag, triple_witch = is_opex_day(today_date)
    struct_today = get_market_structure_events(today_date, today_str=today_date.isoformat())
    is_ndx_reconstitution = any(e.get("event_code") == "NDX_ANNUAL_RECONSTITUTION" for e in struct_today)

    reasons_en: List[str] = []
    reasons_zh: List[str] = []
    level = "NORMAL"

    if len(high_events) >= 2 or major_event:
        level = "STAND_DOWN"
        titles = ", ".join(e["title"] for e in high_events[:3]) or "Major Macro Release"
        reasons_en.append(f"High-impact scheduled catalyst(s) today: {titles} — avoid blind entries before print.")
        reasons_zh.append(f"今日存在高冲击宏观数据发布 ({titles}) —— 数据落地前严禁盲目追单。")

    if is_ndx_reconstitution:
        if level == "NORMAL":
            level = "ELEVATED_CAUTION"
        reasons_en.append("Nasdaq-100 Annual Reconstitution & Q4 Quadruple Witching today — expect heavy MOC index rebalancing flows at 15:50–16:00 ET.")
        reasons_zh.append("今日为纳指100年度成分股调整 (MOC 调仓) 叠加四巫日 —— 尾盘 15:50–16:00 ET 谨防巨量被动调仓剧烈波动。")

    if nq_gap >= 1.50 or tqqq_gap_sigma >= 0.85 or tqqq_abs_gap >= abs_sd_thresh:
        level = "STAND_DOWN"
        reasons_en.append(
            f"Abnormal overnight expansion (NQ=F {nq_gap:.2f}%, {primary_sym} {tqqq_abs_gap:.2f}% / {tqqq_gap_sigma:.2f}σ gap) — wait for 09:30–10:00 Clearing Range."
        )
        reasons_zh.append(
            f"隔夜振幅异常扩大 (NQ=F {nq_gap:.2f}%, {primary_sym} 跳空 {tqqq_abs_gap:.2f}% / {tqqq_gap_sigma:.2f}σ) —— 必须等待 09:30–10:00 清理区间确认。"
        )

    if vxn >= 32.0 or vix_chg >= 10.0 or (vix_term_ratio is not None and vix_term_ratio >= 1.05):
        level = "STAND_DOWN"
        term_en = f", VIX/VIX3M {vix_term_ratio:.2f} backwardation" if (vix_term_ratio is not None and vix_term_ratio >= 1.0) else ""
        term_zh = f"，VIX/VIX3M {vix_term_ratio:.2f} 倒挂" if (vix_term_ratio is not None and vix_term_ratio >= 1.0) else ""
        reasons_en.append(f"Elevated implied volatility stress (^VXN {vxn:.1f}, ^VIX {vix_chg:+.1f}%{term_en}).")
        reasons_zh.append(f"隐含波动率处于高压警戒区 (^VXN {vxn:.1f}, ^VIX {vix_chg:+.1f}%{term_zh})。")

    macro_squeeze = bool((tnx_px >= 4.90 and dxy_px >= 105.0) or hyg_chg <= -0.75 or (vix_term_ratio is not None and vix_term_ratio >= 1.0))

    if level == "NORMAL":
        if len(high_events) == 1 or opex_flag or nq_gap >= 0.90 or tqqq_gap_sigma >= 0.65 or tqqq_abs_gap >= abs_ec_thresh or macro_squeeze:
            level = "ELEVATED_CAUTION"
            if len(high_events) == 1:
                e = high_events[0]
                reasons_en.append(f"Scheduled High-impact event at {e['time_et']} ET ({e['country']} {e['title']}).")
                reasons_zh.append(f"今日美东 {e['time_et']} 将发布高影响数据 ({e['country']} {e['title']})。")
            if opex_flag and not is_ndx_reconstitution:
                opex_lbl = "Quadruple-Witching & Index Quarterly Rebalance" if triple_witch else "Monthly OPEX"
                reasons_en.append(f"{opex_lbl} — expect pinned gamma & closing-hour MOC swings.")
                reasons_zh.append(f"今日为{'四巫日叠加季度指数调仓' if triple_witch else '月度期权到期日'} —— 留意早盘与尾盘 Gamma/MOC 波动。")
            if nq_gap >= 0.90 or tqqq_gap_sigma >= 0.65 or tqqq_abs_gap >= abs_ec_thresh:
                reasons_en.append(f"Large overnight gap ({tqqq_abs_gap:.2f}% / {tqqq_gap_sigma:.2f}σ) — watch VWAP / POC pullback before adding.")
                reasons_zh.append(f"盘前跳空幅度偏大 ({tqqq_abs_gap:.2f}% / {tqqq_gap_sigma:.2f}σ) —— 谨防开盘追高，优先观察 VWAP / POC 回踩。")
            if macro_squeeze:
                reasons_en.append(f"Macro liquidity stress (10Y {tnx_px:.2f}%, DXY {dxy_px:.1f}, HYG {hyg_chg:+.2f}%{f', VIX/VIX3M {vix_term_ratio:.2f}' if vix_term_ratio is not None else ''}) — tighten sizing.")
                reasons_zh.append(f"宏观流动性承压 (10Y美债 {tnx_px:.2f}%, 美元 {dxy_px:.1f}, HYG {hyg_chg:+.2f}%{f', VIX/VIX3M {vix_term_ratio:.2f}' if vix_term_ratio is not None else ''}) —— 收紧仓位防二次冲击。")

        if calendar_source == "UNAVAILABLE":
            level = "ELEVATED_CAUTION"
            reasons_en.append("Live USD/CAD economic calendar is unavailable — verify scheduled macro releases manually before sizing.")
            reasons_zh.append("实时 USD/CAD 财经日历暂不可用 — 开盘加减仓前请先人工核实今日宏观日程。")

        hot_holdings = [h for h in holdings_ranges if h.get("status_flag") in ("FLOOR_THREAT", "EARNINGS_HOT_ZONE")]
        if hot_holdings:
            level = "ELEVATED_CAUTION"
            syms = ", ".join(h["symbol"] for h in hot_holdings)
            reasons_en.append(f"Holdings requiring pre-bell defense check: {syms}.")
            reasons_zh.append(f"持仓标的出现底线/财报预警，开盘重点核查：{syms}。")

    if not reasons_en:
        reasons_en.append("Normal volatility & clean calendar terrain — execute setups respecting 09:30–10:00 Clearing Range.")
        reasons_zh.append("隔夜波动与日历环境正常 —— 遵循 09:30–10:00 ET 清理区间纪律按计划执行。")

    return {
        "level": level,
        "is_opex": opex_flag,
        "is_triple_witching": triple_witch,
        "reasons_en": reasons_en,
        "reasons_zh": reasons_zh,
    }
