"""_facade().PreMarketEngine thesis domain logic (zero LLM deps)."""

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
    is_us_market_holiday,
)
from backend.data_sources.market_gateway import MarketDataGateway


def _facade():
    return sys.modules["backend.engines.pre_market_engine"]


def fetch_json_resilient(*args, **kwargs):
    return _facade().fetch_json_resilient(*args, **kwargs)


def build_bilingual_thesis(
    cls,
    market: str,
    temperature: Dict[str, Any],
    nq_sessions: Dict[str, Any],
    tqqq_range: Dict[str, Any],
    holdings_ranges: List[Dict[str, Any]],
    futures_quotes: Dict[str, Dict[str, Any]],
    calendar_events: List[Dict[str, Any]],
    stand_down: Dict[str, Any],
    overnight_news: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """100% deterministic, zero-LLM synthesis of Daily Thesis, Risks, and Opportunities."""
    score = float(temperature["score"])
    state = temperature["state"]
    vp = nq_sessions.get("volume_profile", {})
    poc = vp.get("poc")
    vah = vp.get("vah")
    val = vp.get("val")
    vwap = vp.get("vwap_5d")
    tqqq_sym = tqqq_range["symbol"]

    if stand_down["level"] == "STAND_DOWN":
        bias_en = "DEFENSIVE / STAND-DOWN BEFORE CATALYST"
        bias_zh = "防守观望 / 等待风险落地"
    elif state in ("WARM", "HOT") and tqqq_range["gap_sigma"] < 0.70:
        bias_en = "CONSTRUCTIVE LONG — BUY PULLBACKS TO VWAP / EXPECTED LOW"
        bias_zh = "温和偏多 —— 逢回踩 VWAP 或预期下沿关注承接"
    elif state == "HOT":
        bias_en = "EXTENDED GAP-UP — DO NOT CHASE OPENING BELL"
        bias_zh = "高开过热 —— 严禁在 09:30 开盘瞬间追高"
    elif state in ("FREEZE", "COOL"):
        bias_en = "CAUTIOUS / CAPITAL PRESERVATION — GUARD HOLDING FLOORS"
        bias_zh = "偏冷防守 —— 优先保护持仓证伪底线"
    else:
        bias_en = "BALANCED TWO-WAY — TRADE 09:30–10:00 CLEARING RANGE BREAK"
        bias_zh = "均衡震荡 —— 等待 09:30–10:00 ET 清理区间确立方向"

    asia_chg = nq_sessions.get("asia", {}).get("change_pct", 0.0)
    eu_chg = nq_sessions.get("europe", {}).get("change_pct", 0.0)
    ov_nq_chg = nq_sessions.get("overnight_change_pct")
    nq_chg = float(ov_nq_chg) if ov_nq_chg is not None else float(futures_quotes.get("NQ=F", {}).get("change_pct") or 0.0)
    vxn_px = float(futures_quotes.get("^VXN", {}).get("price") or 0.0)
    tnx_chg = float(futures_quotes.get("^TNX", {}).get("change_pct") or 0.0)

    narrative_en = (
        f"Overnight NQ=F moved {nq_chg:+.2f}% overall (Asia session {asia_chg:+.2f}%, Europe {eu_chg:+.2f}%). "
        f"{nq_sessions.get('sweep_label_en', '')} "
        f"Pre-Market Temperature sits at {score}/100 ({temperature['label_en']}), projecting "
        f"{tqqq_sym} normal 1σ range at {tqqq_range['expected_low']}–{tqqq_range['expected_high']} "
        f"(±{tqqq_range['em_1sigma_pct']}% around {tqqq_range['ref_price']})."
    )
    narrative_zh = (
        f"纳指期货隔夜累计变动 {nq_chg:+.2f}%（亚盘 {asia_chg:+.2f}%，欧盘 {eu_chg:+.2f}%）。"
        f"{nq_sessions.get('sweep_label_zh', '')} "
        f"当前盘前综合温度 {score}/100（{temperature['label_zh']}），预测 {tqqq_sym} 今日 1σ 常规运行区间为 "
        f"{tqqq_range['expected_low']}–{tqqq_range['expected_high']}（参考价 {tqqq_range['ref_price']} ±{tqqq_range['em_1sigma_pct']}%）。"
    )

    confirming_en = (
        f"Hold above NQ=F 5D POC ({poc}) / VWAP ({vwap}) and break above 09:30–10:00 ET Clearing Range High; "
        f"{tqqq_sym} Value Area [{tqqq_range.get('val')}, {tqqq_range.get('vah')}]."
    )
    confirming_zh = (
        f"确认条件：NQ=F 站稳 5日成交密集区 POC ({poc}) 与 VWAP ({vwap}) 上方，并放量突破 09:30–10:00 ET 清理区间高点；"
        f"{tqqq_sym} 价值区间 [{tqqq_range.get('val')}, {tqqq_range.get('vah')}]。"
    )

    invalidation_en = (
        f"Thesis invalidates if NQ=F loses Overnight Low ({nq_sessions.get('overnight_low')}) & VAL ({val}), "
        f"or {tqqq_sym} breaks below Expected Low ({tqqq_range['expected_low']})."
    )
    invalidation_zh = (
        f"证伪底线：若 NQ=F 跌破隔夜低点 ({nq_sessions.get('overnight_low')}) 与价值下沿 VAL ({val})，"
        f"或 {tqqq_sym} 有效跌破预期下沿 ({tqqq_range['expected_low']})，立即放弃进攻假设。"
    )

    clearing_en = "Wait for the 09:30–10:00 ET Clearing Range (first 30m institutional inventory reset) before sizing new risk."
    clearing_zh = "开盘后前 30 分钟（09:30–10:00 ET）为机构隔夜挂单清理期，建议待清理区间高低点确立后再执行新仓。"

    # Risks & Opportunities (Deterministic, Actionable)
    risks: List[Dict[str, Any]] = []
    opportunities: List[Dict[str, Any]] = []

    if tqqq_range["status_flag"] == "CHASE_TRAP":
        risks.append({
            "severity": "HIGH",
            "symbol": tqqq_sym,
            "title_en": f"{tqqq_sym} Pre-Market Chase Trap (+{tqqq_range['gap_sigma']}σ Gap)",
            "title_zh": f"{tqqq_sym} 盘前高开追高风险 (+{tqqq_range['gap_sigma']}σ)",
            "detail_en": f"Overnight gap (+{tqqq_range['overnight_gap_pct']}%) already consumed >70% of 1σ daily budget ({tqqq_range['em_1sigma_pct']}%). Wait for VWAP/POC pullback.",
            "detail_zh": f"隔夜跳空 (+{tqqq_range['overnight_gap_pct']}%) 已消耗当日 70% 以上预期波幅 ({tqqq_range['em_1sigma_pct']}%)，谨防开盘冲高回落。",
        })
    elif tqqq_range["status_flag"] == "GAP_DOWN_SHOCK":
        risks.append({
            "severity": "HIGH",
            "symbol": tqqq_sym,
            "title_en": f"{tqqq_sym} Gap-Down Stress (-{tqqq_range['gap_sigma']}σ)",
            "title_zh": f"{tqqq_sym} 隔夜低开冲击 (-{tqqq_range['gap_sigma']}σ)",
            "detail_en": f"Watch {tqqq_range['expected_low']} / stress {tqqq_range['stress_low']} for stabilization before touching.",
            "detail_zh": f"观察预期下沿 {tqqq_range['expected_low']} 及压力底线 {tqqq_range['stress_low']} 是否止跌。",
        })

    if tnx_chg >= 1.2 or vxn_px >= 26.0:
        risks.append({
            "severity": "MEDIUM",
            "symbol": "^TNX/^VXN",
            "title_en": f"Macro Rate / Vol Headwind (10Y {tnx_chg:+.2f}%, VXN {vxn_px:.1f})",
            "title_zh": f"美债利率与波动率逆风 (10Y {tnx_chg:+.2f}%, VXN {vxn_px:.1f})",
            "detail_en": "Rising yields or elevated Nasdaq IV compress leveraged tech multiple expansion.",
            "detail_zh": "利率走高或 VXN 偏高将压制纳指高弹性标的日内延续性。",
        })

    for ev in [e for e in calendar_events if e.get("is_today") and e.get("impact") == "High"]:
        risks.append({
            "severity": "HIGH" if ev.get("is_high_risk_event") else "MEDIUM",
            "symbol": ev["country"],
            "title_en": f"Scheduled {ev['country']} High-Impact Release @ {ev['time_et']} ET: {ev['title']}",
            "title_zh": f"今日美东 {ev['time_et']} 高风险数据 ({ev['country']}): {ev['title']}",
            "detail_en": f"Forecast: {ev.get('forecast') or '--'} | Previous: {ev.get('previous') or '--'} — avoid opening fresh positions right into release.",
            "detail_zh": f"预期值: {ev.get('forecast') or '--'} | 前值: {ev.get('previous') or '--'} —— 数据公布瞬间谨防剧烈插针。",
        })

    for h in holdings_ranges:
        if h["status_flag"] == "FLOOR_THREAT":
            risks.append({
                "severity": "HIGH",
                "symbol": h["symbol"],
                "title_en": f"Holding {h['symbol']} Testing Falsification Floor ({h['falsification_floor']})",
                "title_zh": f"持仓 {h['symbol']} 逼近证伪止损底线 ({h['falsification_floor']})",
                "detail_en": f"Pre-market {h['ref_price']} vs Expected Low {h['expected_low']}. Respect discipline exit if breached at close.",
                "detail_zh": f"盘前参考价 {h['ref_price']}，预测下沿 {h['expected_low']}；若有效跌破底线请严格执行纪律。",
            })
        elif h["status_flag"] == "EARNINGS_HOT_ZONE":
            risks.append({
                "severity": "HIGH",
                "symbol": h["symbol"],
                "title_en": f"Holding {h['symbol']} Earnings Hot Zone ({h['days_to_earnings']}d away)",
                "title_zh": f"持仓 {h['symbol']} 处于财报窗口期（距财报 {h['days_to_earnings']} 天）",
                "detail_en": f"Scheduled {h.get('next_earnings_date')} — expect elevated implied gap risk.",
                "detail_zh": f"财报日期 {h.get('next_earnings_date')} —— 注意财报前后剧烈跳空风险。",
            })
        elif h["status_flag"] == "PROFIT_TARGET_TEST":
            opportunities.append({
                "symbol": h["symbol"],
                "title_en": f"Holding {h['symbol']} Approaching Profit Target ({h['target_sell_price']})",
                "title_zh": f"持仓 {h['symbol']} 接近止盈目标价 ({h['target_sell_price']})",
                "detail_en": f"Predicted High {h['expected_high']} reaches target sell ceiling — prepare staged profit trim.",
                "detail_zh": f"日内预测上沿 {h['expected_high']} 已覆盖止盈目标，可提前规划分批兑现。",
            })

    if nq_sessions.get("sweep_status") in ("SWEPT_ASIA_LOW_RECLAIMED", "SWEPT_ASIA_HIGH_AND_HELD") and stand_down["level"] != "STAND_DOWN":
        opportunities.append({
            "symbol": tqqq_sym,
            "title_en": f"Overnight Liquidity Aligned ({nq_sessions['sweep_status'].replace('_', ' ').title()})",
            "title_zh": "隔夜流动性与欧盘接力共振",
            "detail_en": f"Watch {tqqq_sym} pullbacks toward {tqqq_range.get('poc') or tqqq_range['expected_low']} after 09:30–10:00 ET Clearing Range.",
            "detail_zh": f"待 09:30–10:00 清理区间确立后，关注 {tqqq_sym} 回踩 POC ({tqqq_range.get('poc')}) 或预期下沿机会。",
        })

    if score >= 55.0 and tqqq_range["gap_sigma"] < 0.65 and stand_down["level"] != "STAND_DOWN":
        opportunities.append({
            "symbol": tqqq_sym,
            "title_en": f"Clean Opening Range Budget ({tqqq_range['em_1sigma_pct']}% 1σ Room)",
            "title_zh": f"开盘波动预算充足（剩余 1σ 空间 {tqqq_range['em_1sigma_pct']}%）",
            "detail_en": f"Gap consumed only {tqqq_range['gap_sigma']}σ — full intraday runway to {tqqq_range['expected_high']} if Clearing Range breaks higher.",
            "detail_zh": f"隔夜仅消耗 {tqqq_range['gap_sigma']}σ 空间，若清理区间向上突破，上行目标可看至 {tqqq_range['expected_high']}。",
        })

    for n in overnight_news[:3]:
        sent = str(n.get("sentiment", "")).upper()
        if sent in ("NEGATIVE", "BEARISH") and len(risks) < 6:
            risks.append({
                "severity": "MEDIUM",
                "symbol": n.get("symbol", "MKT"),
                "title_en": n.get("title", "Overnight Headline Risk"),
                "title_zh": n.get("title", "隔夜负面新闻催化"),
                "detail_en": f"{n.get('source', 'News')} · {n.get('published_at', '')}",
                "detail_zh": f"{n.get('source', '新闻')} · {n.get('published_at', '')}",
            })
        elif sent in ("POSITIVE", "BULLISH") and len(opportunities) < 5:
            opportunities.append({
                "symbol": n.get("symbol", "MKT"),
                "title_en": n.get("title", "Overnight Positive Catalyst"),
                "title_zh": n.get("title", "隔夜利好催化"),
                "detail_en": f"{n.get('source', 'News')} · {n.get('published_at', '')}",
                "detail_zh": f"{n.get('source', '新闻')} · {n.get('published_at', '')}",
            })

    if not opportunities:
        opportunities.append({
            "symbol": tqqq_sym,
            "title_en": "Patience & Clearing Range Edge",
            "title_zh": "保持耐心 · 等待清理区间确立",
            "detail_en": f"Monitor {tqqq_sym} reaction at VAL ({tqqq_range.get('val')}) and VAH ({tqqq_range.get('vah')}) during 09:30–10:00 ET.",
            "detail_zh": f"重点观察 09:30–10:00 ET 期间 {tqqq_sym} 在 VAL ({tqqq_range.get('val')}) 与 VAH ({tqqq_range.get('vah')}) 的量价反应。",
        })

    return {
        "daily_thesis": {
            "bias_en": bias_en,
            "bias_zh": bias_zh,
            "overnight_narrative_en": narrative_en,
            "overnight_narrative_zh": narrative_zh,
            "confirming_levels_en": confirming_en,
            "confirming_levels_zh": confirming_zh,
            "invalidation_rule_en": invalidation_en,
            "invalidation_rule_zh": invalidation_zh,
            "clearing_range_note_en": clearing_en,
            "clearing_range_note_zh": clearing_zh,
        },
        "risks": risks[:6],
        "opportunities": opportunities[:5],
    }

def _load_holding_positions(cls, session: Any = None) -> List[Dict[str, Any]]:
    """Loads strictly `bucket == 'HOLDING'` rows from SQLite (excludes WATCHLIST & REGULAR)."""
    try:
        from sqlmodel import Session as SqlSession, select
        from backend.database import engine
        from backend.models.db_models import UserWatchlistDB

        def _query(s: SqlSession) -> List[Dict[str, Any]]:
            rows = s.exec(
                select(UserWatchlistDB).where(UserWatchlistDB.bucket == "HOLDING")
            ).all()
            return [
                {
                    "symbol": r.symbol.upper().strip(),
                    "company_name": r.company_name,
                    "buy_in_price": r.buy_in_price,
                    "shares_held": r.shares_held,
                    "target_sell_price": r.target_sell_price,
                }
                for r in rows
                if r.symbol
            ]

        if session is not None:
            return _query(session)
        with SqlSession(engine) as s:
            return _query(s)
    except Exception as exc:
        _facade().logger.debug("Could not load HOLDING positions: %s", exc)
        return []

def _fetch_overnight_news(cls, symbols: List[str], use_live: bool = True, force_refresh: bool = False) -> List[Dict[str, Any]]:
    if not use_live:
        return []
    try:
        from backend.data_sources.news_client import NewsClient, parse_published_date
        raw_map = NewsClient.fetch_batch_stock_news(symbols[:6], force_refresh=force_refresh)
        now_utc = datetime.datetime.now(datetime.timezone.utc)
        cutoff = now_utc - datetime.timedelta(hours=18)
        fresh: List[Dict[str, Any]] = []
        seen_titles = set()
        # NewsClient.fetch_batch_stock_news returns Dict[symbol, List[Dict]]
        pairs = raw_map.items() if isinstance(raw_map, dict) else [("QQQ", raw_map if isinstance(raw_map, list) else [])]
        for sym_key, sym_items in pairs:
            if not isinstance(sym_items, list):
                continue
            for item in sym_items:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title") or "").strip()
                if not title or title in seen_titles:
                    continue
                pub_dt = parse_published_date(str(item.get("published_at") or ""))
                if pub_dt and pub_dt >= cutoff:
                    seen_titles.add(title)
                    fresh.append({
                        "title": title,
                        "source": item.get("source", "Market News"),
                        "url": item.get("url", ""),
                        "published_at": item.get("published_at", ""),
                        "symbol": item.get("symbol") or sym_key or "QQQ",
                        "sentiment": item.get("sentiment", "NEUTRAL"),
                    })
        return fresh[:8]
    except Exception as exc:
        _facade().logger.debug("Overnight news fetch failed: %s", exc)
        return []

def generate_pre_market_briefing(
    cls,
    market: str = "US",
    lang: str = "en",
    use_live: bool = True,
    force_refresh: bool = False,
    session: Any = None,
    now_override: Optional[datetime.datetime] = None,
    strategy_profile: Optional[str] = None,
) -> Dict[str, Any]:
    """Main public entrypoint returning the complete deterministic Pre-Market Kanban payload."""
    mkt = "CA" if (market or "US").strip().upper() == "CA" else "US"
    from backend.engines.too_busy_engine import TooBusyEngine

    profile_cfg = TooBusyEngine.resolve_strategy_profile(strategy_profile)
    profile_id = profile_cfg["id"] if profile_cfg is not None else None
    if profile_cfg is not None:
        v_map = TooBusyEngine.get_vehicle_map("TOO_BUSY_LONG_ONLY", mkt, strategy_profile=profile_id)
        tqqq_sym = str(v_map["long_etf"])
        primary_leverage = float(v_map["leverage"])
    else:
        tqqq_sym = "TQQQ.TO" if mkt == "CA" else "TQQQ"
        primary_leverage = 3.0

    ny_tz = _facade()._get_ny_tz()
    now_et = now_override or datetime.datetime.now(ny_tz)
    if now_et.tzinfo is None:
        now_et = now_et.replace(tzinfo=ny_tz)

    holdings = cls._load_holding_positions(session=session)
    holding_syms = [h["symbol"] for h in holdings]

    # Check 90s bounded briefing cache keyed by market + active strategy profile + sorted holdings
    holding_sig = ",".join(
        f"{h['symbol']}:{h.get('buy_in_price')}:{h.get('target_sell_price')}" for h in holdings
    )
    cache_key = f"{mkt}|{profile_id or 'LEGACY_3X'}|{holding_sig}"
    if use_live and not force_refresh and now_override is None:
        cached = _facade()._BRIEFING_CACHE.get(cache_key)
        if cached is not None:
            payload = dict(cached)
            payload["lang"] = lang
            payload["session_clock"] = cls.get_market_session_phase(now_et)
            return payload

    asia_indices: List[Dict[str, Any]] = []
    europe_indices: List[Dict[str, Any]] = []
    cross_assets: List[Dict[str, Any]] = []
    futures_map: Dict[str, Dict[str, Any]] = {}
    nq_bars_15m: List[Dict[str, Any]] = []
    calendar_events: List[Dict[str, Any]] = []
    cal_status = "UNAVAILABLE"
    tqqq_range: Dict[str, Any] = {}
    holdings_ranges: List[Dict[str, Any]] = []
    overnight_news: List[Dict[str, Any]] = []

    if use_live:
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            asia_futs = [
                pool.submit(cls._fetch_index_snapshot, s, en, zh, "ASIA", w, True, force_refresh)
                for s, en, zh, w in _facade().ASIA_INDICES
            ]
            eu_futs = [
                pool.submit(cls._fetch_index_snapshot, s, en, zh, "EUROPE", w, True, force_refresh)
                for s, en, zh, w in _facade().EUROPE_INDICES
            ]
            ca_futs = [
                pool.submit(cls._fetch_index_snapshot, s, en, zh, cat, 1.0, True, force_refresh)
                for s, en, zh, cat in _facade().CROSS_ASSET_SPECS
            ]
            nq_chart_fut = pool.submit(
                cls._fetch_yahoo_chart, "NQ=F", "interval=15m&range=5d&includePrePost=true", 5.5, force_refresh
            )
            cal_fut = pool.submit(cls.fetch_economic_calendar, True, force_refresh)
            news_fut = pool.submit(cls._fetch_overnight_news, list(dict.fromkeys([tqqq_sym, "QQQ"] + holding_syms)), True, force_refresh)

            asia_indices = [f.result() for f in asia_futs]
            europe_indices = [f.result() for f in eu_futs]
            cross_assets = [f.result() for f in ca_futs]
            futures_map = {item["symbol"]: item for item in cross_assets}
            nq_chart = nq_chart_fut.result()
            nq_bars_15m = cls._parse_intraday_bars(nq_chart)
            calendar_events, cal_status = cal_fut.result()
            overnight_news = news_fut.result()

        vxn_item = futures_map.get("^VXN", {})
        vxn_px = float(vxn_item.get("price") or 28.0)
        if not vxn_item.get("is_live", False):
            vxn_px = max(28.0, vxn_px)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            tqqq_fut = pool.submit(
                cls.predict_asset_range, tqqq_sym, True, vxn_px, None, True, force_refresh, None, primary_leverage
            )
            hold_futs = [
                pool.submit(cls.predict_asset_range, h["symbol"], False, vxn_px, h, True, force_refresh)
                for h in holdings
                if h["symbol"] != tqqq_sym
            ]
            tqqq_range = tqqq_fut.result()
            holdings_ranges = [f.result() for f in hold_futs]
    else:
        asia_indices = [cls._fetch_index_snapshot(s, en, zh, "ASIA", w, False) for s, en, zh, w in _facade().ASIA_INDICES]
        europe_indices = [cls._fetch_index_snapshot(s, en, zh, "EUROPE", w, False) for s, en, zh, w in _facade().EUROPE_INDICES]
        cross_assets = [cls._fetch_index_snapshot(s, en, zh, cat, 1.0, False) for s, en, zh, cat in _facade().CROSS_ASSET_SPECS]
        futures_map = {item["symbol"]: item for item in cross_assets}
        nq_bars_15m = cls.generate_deterministic_nq_15m_bars(now_et)
        calendar_events, cal_status = cls.fetch_economic_calendar(False)
        vxn_px = float(futures_map.get("^VXN", {}).get("price") or 20.8)
        tqqq_range = cls.predict_asset_range(tqqq_sym, True, vxn_px, None, False, False, None, primary_leverage)
        holdings_ranges = [
            cls.predict_asset_range(h["symbol"], False, vxn_px, h, False)
            for h in holdings
            if h["symbol"] != tqqq_sym
        ]

    nq_sessions = cls.slice_nq_sessions_and_profile(nq_bars_15m, ref_now_et=now_et)
    temperature = cls.compute_temperature(
        futures_quotes=futures_map,
        asia_indices=asia_indices,
        europe_indices=europe_indices,
        nq_sessions=nq_sessions,
        calendar_events=calendar_events,
        holdings_ranges=holdings_ranges,
        overnight_news=overnight_news,
        today_date=now_et.date(),
        calendar_source=cal_status,
    )
    stand_down = cls.evaluate_stand_down(
        futures_quotes=futures_map,
        tqqq_range=tqqq_range,
        calendar_events=calendar_events,
        holdings_ranges=holdings_ranges,
        today_date=now_et.date(),
        leverage=primary_leverage,
        calendar_source=cal_status,
        nq_sessions=nq_sessions,
    )
    thesis_bundle = cls.build_bilingual_thesis(
        market=mkt,
        temperature=temperature,
        nq_sessions=nq_sessions,
        tqqq_range=tqqq_range,
        holdings_ranges=holdings_ranges,
        futures_quotes=futures_map,
        calendar_events=calendar_events,
        stand_down=stand_down,
        overnight_news=overnight_news,
    )

    # Provenance telemetry
    all_quotes = asia_indices + europe_indices + cross_assets
    live_count = sum(1 for q in all_quotes if q.get("is_live"))
    failed_symbols = [q["symbol"] for q in all_quotes if not q.get("is_live")]
    if not use_live:
        data_source = "FALLBACK_DETERMINISTIC"
    elif live_count == len(all_quotes):
        data_source = "YAHOO_FINANCE_LIVE"
    elif live_count > 0:
        data_source = "PARTIAL_LIVE"
    else:
        data_source = "FALLBACK_DETERMINISTIC"

    # Current EOD Kanban Regime + Gold Trend Gate link (best-effort fast read)
    eod_regime_hint: Optional[Dict[str, Any]] = None
    gold_trend_status: Optional[Dict[str, Any]] = None
    try:
        reg = TooBusyEngine.evaluate_live_regime(
            strategy_profile=profile_id,
            strategy_mode="TOO_BUSY_LONG_ONLY",
            profit_lock_mode="OFF",
            market=mkt,
            lang=lang,
            use_live=use_live,
            force_refresh=False,
        )
        gold_trend_status = reg.get("gold_sleeve") or TooBusyEngine.fetch_gold_trend_state(
            market=mkt, use_live=use_live, force_refresh=False
        )
        eod_regime_hint = {
            "strategy_profile": reg.get("strategy_profile"),
            "profit_lock_mode": reg.get("profit_lock_mode", "OFF"),
            "vol_throttle_mode": reg.get("vol_throttle_mode", "OFF"),
            "primary_etf": (reg.get("vehicles") or {}).get("long_etf", tqqq_sym),
            "gold_etf": (reg.get("vehicles") or {}).get("gold_etf"),
            "bond_etf": (reg.get("vehicles") or {}).get("bond_etf"),
            "cash_etf": (reg.get("vehicles") or {}).get("cash_etf"),
            "rebalance_locked": bool(reg.get("rebalance_locked")),
            "regime_code": reg.get("regime_code"),
            "regime_label_en": reg.get("regime_label_en"),
            "regime_label_zh": reg.get("regime_label_zh"),
            "target_long_pct": reg.get("target_long_pct", 0),
            "target_gold_pct": reg.get("target_gold_pct", 0),
            "target_bond_pct": reg.get("target_bond_pct", 0),
            "target_cash_pct": reg.get("target_cash_pct", 100),
        }
    except Exception:
        eod_regime_hint = None

    asset_ranges = [tqqq_range] + holdings_ranges
    result = {
        "market": mkt,
        "lang": lang,
        "strategy_profile": profile_id,
        "primary_etf": tqqq_sym,
        "primary_leverage": primary_leverage,
        "gold_trend_status": gold_trend_status,
        "data_source": data_source,
        "calendar_source": cal_status,
        "calendar_verified": cal_status in ("FOREXFACTORY_LIVE", "DETERMINISTIC_OFFLINE"),
        "failed_symbols": failed_symbols,
        "generated_at_et": now_et.strftime("%Y-%m-%d %H:%M:%S ET"),
        "session_clock": cls.get_market_session_phase(now_et),
        "temperature": temperature,
        "stand_down": stand_down,
        "daily_thesis": thesis_bundle["daily_thesis"],
        "risks": thesis_bundle["risks"],
        "opportunities": thesis_bundle["opportunities"],
        "asset_ranges": asset_ranges,
        "holdings_count": len(holdings_ranges),
        "global_markets": {
            "asia": asia_indices,
            "europe": europe_indices,
            "cross_assets": cross_assets,
        },
        "nq_sessions": nq_sessions,
        "calendar_events": calendar_events,
        "overnight_news": overnight_news,
        "eod_regime_hint": eod_regime_hint,
    }

    if use_live and now_override is None:
        _facade()._BRIEFING_CACHE.set(cache_key, result, ttl=90.0)

    return result
