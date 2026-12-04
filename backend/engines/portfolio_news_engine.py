"""
PortfolioNewsEngine: Tactical News & Portfolio Analysis Engine (PL-722)
Gathers daily/recent US & Canadian market news and Key Institutional Investor commentary,
ranks by relevance to user Holdings and Watchlist, and synthesizes daily/tomorrow
action advice, opportunities, and risks.
"""

from __future__ import annotations
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from sqlmodel import Session, select

from backend.models.db_models import UserWatchlistDB
from backend.models.schemas import (
    PortfolioNewsItemSchema,
    KeyInvestorPostSchema,
    TacticalAdviceItemSchema,
    DailyPortfolioBriefingSchema,
    TrackedPositionPulseSchema,
    PortfolioSummaryMetaSchema,
    PortfolioNewsAnalysisResponseSchema,
    DataProvenanceSchema,
)
from backend.data_sources.news_client import (
    NewsClient,
    calculate_news_age_days,
    calculate_business_days_age,
    MAX_NEWS_SCAN_DAYS,
    MAX_NEWS_RETENTION_DAYS,
    MAX_RECOMMENDATION_NEWS_DAYS,
    MAX_CATALYST_RISK_BUSINESS_DAYS,
    MAX_CATALYST_RISK_CALENDAR_DAYS,
)
from backend.data_sources.data_provider import data_provider_manager, FALLBACK_STOCK_DATA, DataProviderManager
from backend.engines.pricing_engine import PricingEngine
from backend.services.alert_engine import PriceAlertEngine
from backend.config import settings

from backend.core.resilience import BoundedTTLCache, create_ttl_cache
logger = logging.getLogger("PortfolioNewsEngine")
_PORTFOLIO_NEWS_CACHE: BoundedTTLCache[str, Dict[str, Any]] = create_ttl_cache(
    "portfolio_news_briefing", max_size=24, default_ttl=120.0
)

DEFAULT_DEMO_HOLDINGS = ["NVDA", "MSFT", "COST"]
DEFAULT_DEMO_WATCHLIST = ["RY.TO", "SHOP.TO", "CNQ.TO"]


class PortfolioNewsEngine:
    """Aggregates, scores, and synthesizes news and key investor commentary for active portfolios."""

    ACTION_TAG_EXPLANATIONS: Dict[str, str] = {
        "HOLD_CORE": "Price trades safely above the 200D SMA x 0.97 falsification floor with intact business fundamentals. Hold core position without over-trading and let free cash flow compound.",
        "DEFEND_FLOOR": "Critical Risk Guard: Price is within 3% of or has breached the 200D SMA x 0.97 falsification floor. Do not average down on the left side; prepare mechanical stop-loss exit if daily close breaks the floor.",
        "WATCH_PULLBACK": "Watchlist target is trading above its 95% Ideal Buy Ceiling or remains in a Left-Side (Freeze/Flat) trend. Wait patiently for a pullback into the buy zone with Right-Side momentum confirmation.",
        "SCALE_IN_READY": "Right-Side Entry Window Active: Price has pulled back to or below the 95% Buy Ceiling while confirming Right-Side (Warm/Hot) trend support. Eligible for a disciplined 2%–4% satellite entry.",
        "TRIM_EXTENDED": "Position shows +25% or greater unrealized gains above cost basis. Protect open profits by trailing your stop-loss floor upward or trimming excess weight if allocation exceeds your 4% satellite cap.",
    }

    @classmethod
    def analyze_portfolio_and_news(
        cls,
        session: Session,
        market: str = "ALL",
        force_refresh: bool = False
    ) -> Dict[str, Any]:
        """
        Main entry point for Portfolio News Analysis:
        1. Loads active HOLDING and WATCHLIST positions (or seeds demo bellwethers if empty).
        2. Concurrently fetches and ranks stock news and Key Investor commentary.
        3. Computes daily position pulse telemetry and day_signal.
        4. Synthesizes Today & Tomorrow Action Advice, Opportunities, and Risks.
        """
        market_norm = market.upper().strip() if market else "ALL"
        now_utc = datetime.now(timezone.utc)
        date_label = now_utc.strftime("%A, %B %d, %Y")

        # Step 1: Query Tracked Positions
        db_items = session.exec(
            select(UserWatchlistDB).where(UserWatchlistDB.bucket.in_(["HOLDING", "WATCHLIST"]))
        ).all()

        is_demo_portfolio = len(db_items) == 0
        working_items: List[UserWatchlistDB] = []

        if is_demo_portfolio:
            # Construct in-memory demo portfolio of core US & CA bellwethers
            for sym in DEFAULT_DEMO_HOLDINGS:
                working_items.append(
                    UserWatchlistDB(
                        id=None,
                        symbol=sym,
                        company_name=cls._resolve_company_name(sym),
                        bucket="HOLDING",
                        buy_in_price=cls._resolve_baseline_price(sym) * 0.92,
                        buy_in_date="2026-08-01",
                        shares_held=25.0,
                        portfolio_allocation_pct=3.5,
                    )
                )
            for sym in DEFAULT_DEMO_WATCHLIST:
                buy_target = round(cls._resolve_baseline_price(sym) * 0.95, 2)
                working_items.append(
                    UserWatchlistDB(
                        id=None,
                        symbol=sym,
                        company_name=cls._resolve_company_name(sym),
                        bucket="WATCHLIST",
                        target_buy_price=buy_target,
                        portfolio_allocation_pct=3.0,
                    )
                )
        else:
            working_items = list(db_items)

        # Build position lookup sets
        holding_symbols = [it.symbol.upper() for it in working_items if it.bucket == "HOLDING"]
        watchlist_symbols = [it.symbol.upper() for it in working_items if it.bucket == "WATCHLIST"]
        all_tracked_symbols = holding_symbols + watchlist_symbols

        # Fast-path 120s bounded briefing cache keyed by market + news cache epoch + exact position signature
        pos_sig = ",".join(
            f"{it.symbol.upper()}:{it.bucket}:{it.shares_held}:{it.buy_in_price}:{it.target_buy_price}"
            for it in working_items
        )
        briefing_cache_key = f"{market_norm}|{is_demo_portfolio}|{NewsClient.get_cache_epoch()}|{pos_sig}"
        if not force_refresh:
            cached_briefing = _PORTFOLIO_NEWS_CACHE.get(briefing_cache_key)
            if cached_briefing is not None:
                return dict(cached_briefing)

        # Step 2: Pre-warm uncached quotes concurrently before building position pulse telemetry
        uncached_syms = []
        with DataProviderManager._LOCK:
            for sym in dict.fromkeys(all_tracked_symbols):
                if sym not in DataProviderManager._CACHE:
                    uncached_syms.append(sym)
        if uncached_syms:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=min(8, len(uncached_syms))) as executor:
                list(executor.map(data_provider_manager.get_stock_quote, uncached_syms))

        tracked_positions: List[Dict[str, Any]] = []
        total_portfolio_value = 0.0

        for it in working_items:
            pulse = cls._build_position_pulse(it)
            if it.bucket == "HOLDING" and pulse.get("total_value"):
                total_portfolio_value += pulse["total_value"]
            tracked_positions.append(pulse)

        # Allocate dynamic portfolio allocation weights for holdings
        if total_portfolio_value > 0:
            for p in tracked_positions:
                if p["bucket"] == "HOLDING" and p.get("total_value"):
                    p["portfolio_allocation_pct"] = round((p["total_value"] / total_portfolio_value) * 100.0, 2)

        # Filter tracked positions for display if specific market requested
        display_positions = [
            p for p in tracked_positions
            if market_norm == "ALL" or p["market"] == market_norm
        ]

        # Step 3: Fetch Batch News & Macro News concurrently (3x faster cold path)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=3) as news_pool:
            f_batch = news_pool.submit(NewsClient.fetch_batch_stock_news, all_tracked_symbols, force_refresh)
            f_us = news_pool.submit(NewsClient.fetch_macro_news, force_refresh, "US")
            f_ca = news_pool.submit(NewsClient.fetch_macro_news, force_refresh, "CA")
            raw_news_dict = f_batch.result()
            macro_news_us = f_us.result()
            macro_news_ca = f_ca.result()

        # Score and rank news items
        scored_news: List[Dict[str, Any]] = []
        news_id_counter = 1

        # 3A: Add stock-specific news (only scan articles within past 1 month; strictly reject > 3 months)
        for sym, items in raw_news_dict.items():
            sym_market = "CA" if (sym.endswith(".TO") or sym.endswith(".V")) else "US"
            if market_norm != "ALL" and sym_market != market_norm:
                continue

            bucket = "HOLDING" if sym in holding_symbols else ("WATCHLIST" if sym in watchlist_symbols else "MARKET")
            matching_pos = next((p for p in tracked_positions if p["symbol"] == sym), None)

            for item in items:
                pub_at = item.get("published_at", "Recent")
                age_days = item.get("age_days") if item.get("age_days") is not None else calculate_news_age_days(pub_at, now_utc)
                if age_days > MAX_NEWS_RETENTION_DAYS:
                    # Hard Gate: Do not include info older than 3 months (90 days)
                    continue
                if age_days > MAX_NEWS_SCAN_DAYS:
                    # Scan Gate: Only scan news and articles recent within past 1 month (30 days)
                    continue

                sentiment = cls._classify_sentiment(item.get("title", "") + " " + item.get("summary", ""))
                relevance = cls._calculate_relevance(bucket, item.get("credibility_tier", ""), sentiment)
                impact_note = cls._build_impact_note(sym, bucket, matching_pos, item, sentiment)

                scored_news.append({
                    "id": f"news-{sym}-{news_id_counter}",
                    "symbol": sym,
                    "company_name": matching_pos["company_name"] if matching_pos else sym,
                    "market": sym_market,
                    "bucket": bucket,
                    "title": item.get("title", "Financial Disclosure"),
                    "summary": item.get("summary", ""),
                    "portfolio_impact_note": impact_note,
                    "source": item.get("source", "Financial Media"),
                    "url": item.get("url", "https://finance.yahoo.com"),
                    "published_at": pub_at,
                    "credibility_tier": item.get("credibility_tier", "Tier-2 Financial Media"),
                    "sentiment": sentiment,
                    "relevance_score": relevance,
                    "age_days": age_days,
                    "is_recent": (age_days <= MAX_NEWS_SCAN_DAYS),
                })
                news_id_counter += 1

        # 3B: Add macro benchmark policy news (only scan articles within past 1 month; reject > 3 months)
        if market_norm in ["ALL", "US"]:
            for item in macro_news_us:
                pub_at = item.get("published_at", "Recent")
                age_days = item.get("age_days") if item.get("age_days") is not None else calculate_news_age_days(pub_at, now_utc)
                if age_days > MAX_NEWS_RETENTION_DAYS or age_days > MAX_NEWS_SCAN_DAYS:
                    continue
                scored_news.append({
                    "id": f"news-macro-us-{news_id_counter}",
                    "symbol": "SPY / US",
                    "company_name": "US Macroeconomic Benchmark",
                    "market": "US",
                    "bucket": "MARKET",
                    "title": item.get("title", ""),
                    "summary": item.get("summary", ""),
                    "portfolio_impact_note": "Federal Reserve monetary policy and inflation dynamics set the baseline discount rate (WACC) for all US equity valuations.",
                    "source": item.get("source", "Federal Reserve / BLS"),
                    "url": item.get("url", "https://www.federalreserve.gov"),
                    "published_at": pub_at,
                    "credibility_tier": item.get("credibility_tier", "Tier-1 Official Central Bank"),
                    "sentiment": cls._classify_sentiment(item.get("title", "")),
                    "relevance_score": 55.0,
                    "age_days": age_days,
                    "is_recent": (age_days <= MAX_NEWS_SCAN_DAYS),
                })
                news_id_counter += 1

        if market_norm in ["ALL", "CA"]:
            for item in macro_news_ca:
                pub_at = item.get("published_at", "Recent")
                age_days = item.get("age_days") if item.get("age_days") is not None else calculate_news_age_days(pub_at, now_utc)
                if age_days > MAX_NEWS_RETENTION_DAYS or age_days > MAX_NEWS_SCAN_DAYS:
                    continue
                scored_news.append({
                    "id": f"news-macro-ca-{news_id_counter}",
                    "symbol": "TSX / CA",
                    "company_name": "Canadian Macro Benchmark",
                    "market": "CA",
                    "bucket": "MARKET",
                    "title": item.get("title", ""),
                    "summary": item.get("summary", ""),
                    "portfolio_impact_note": "Bank of Canada monetary easing cycle creates multiple re-rating tailwinds and lower borrowing costs for Canadian dividend compounders.",
                    "source": item.get("source", "Bank of Canada / StatCan"),
                    "url": item.get("url", "https://www.bankofcanada.ca"),
                    "published_at": pub_at,
                    "credibility_tier": item.get("credibility_tier", "Tier-1 Official Central Bank"),
                    "sentiment": cls._classify_sentiment(item.get("title", "")),
                    "relevance_score": 55.0,
                    "age_days": age_days,
                    "is_recent": (age_days <= MAX_NEWS_SCAN_DAYS),
                })
                news_id_counter += 1

        # Sort news feed descending by relevance score
        scored_news.sort(key=lambda x: x["relevance_score"], reverse=True)

        # Update position pulse with news count & latest headline
        for p in display_positions:
            rel_items = [n for n in scored_news if n["symbol"] == p["symbol"]]
            p["related_news_count"] = len(rel_items)
            p["latest_headline"] = rel_items[0]["title"] if rel_items else None
            p["latest_news_url"] = rel_items[0]["url"] if rel_items else f"https://finance.yahoo.com/quote/{p['symbol']}/news"
            p["latest_news_source"] = rel_items[0]["source"] if rel_items else "Yahoo Finance"

        # Step 4: Fetch Key Investor Commentary (only scan within past 1 month; reject > 3 months)
        raw_investor_posts = NewsClient.fetch_key_investor_commentary(all_tracked_symbols, market=market_norm)
        processed_investor_posts: List[Dict[str, Any]] = []

        for p in raw_investor_posts:
            pub_at = p.get("published_at", "Recent")
            age_days = p.get("age_days") if p.get("age_days") is not None else calculate_news_age_days(pub_at, now_utc)
            if age_days > MAX_NEWS_RETENTION_DAYS or age_days > MAX_NEWS_SCAN_DAYS:
                continue

            rel_syms = p.get("related_symbols", [])
            matched_bucket = "MARKET"
            if any(s in holding_symbols for s in rel_syms):
                matched_bucket = "HOLDING"
            elif any(s in watchlist_symbols for s in rel_syms):
                matched_bucket = "WATCHLIST"

            processed_investor_posts.append({
                "id": p.get("id", "inv-post"),
                "investor_name": p.get("investor_name", "Superinvestor"),
                "institution": p.get("institution", "Institutional Fund"),
                "market": p.get("market", "US"),
                "title": p.get("title", ""),
                "commentary": p.get("commentary", ""),
                "key_takeaway": p.get("key_takeaway", ""),
                "related_symbols": rel_syms,
                "matched_bucket": matched_bucket,
                "stance": p.get("stance", "HIGH_CONVICTION"),
                "published_at": pub_at,
                "source_url": p.get("source_url", "https://www.sec.gov"),
                "age_days": age_days,
                "is_recent": (age_days <= MAX_NEWS_SCAN_DAYS),
            })

        # Step 5: Synthesize Daily & Tomorrow Tactical Briefing
        briefing = cls._synthesize_daily_briefing(
            date_label=date_label,
            market=market_norm,
            tracked_positions=display_positions,
            news_feed=scored_news,
            investor_posts=processed_investor_posts,
        )

        active_catalyst_count = sum(1 for n in scored_news if n["sentiment"] in ["BULLISH", "RISK_ALERT"])

        summary_meta = {
            "holdings_count": len(holding_symbols),
            "watchlist_count": len(watchlist_symbols),
            "total_portfolio_value": round(total_portfolio_value, 2),
            "active_catalyst_count": active_catalyst_count,
            "is_demo_portfolio": is_demo_portfolio,
            "holding_symbols": holding_symbols,
            "watchlist_symbols": watchlist_symbols,
        }

        provenance = {
            "source_mode": "CACHED" if not force_refresh else "LIVE",
            "provider": "NewsClient + SEC/SEDAR + PricingEngine",
            "fetched_at": now_utc.isoformat(),
            "staleness_seconds": 0,
            "warning_banner": "Demo bellwether positions shown. Mark any equity as Holding or Watchlist to personalize." if is_demo_portfolio else None,
        }

        payload = {
            "portfolio_summary": summary_meta,
            "briefing": briefing,
            "news_feed": scored_news[:25],
            "investor_posts": processed_investor_posts,
            "tracked_positions": display_positions,
            "provenance": provenance,
        }
        post_fetch_cache_key = f"{market_norm}|{is_demo_portfolio}|{NewsClient.get_cache_epoch()}|{pos_sig}"
        _PORTFOLIO_NEWS_CACHE.set(post_fetch_cache_key, payload, ttl=120.0)
        return dict(payload)

    @classmethod
    def _build_position_pulse(cls, item: UserWatchlistDB) -> Dict[str, Any]:
        """Enriches a tracked position with live quote, price distances, and day_signal."""
        norm_sym = item.symbol.upper().strip()
        is_ca = norm_sym.endswith(".TO") or norm_sym.endswith(".V")
        market = "CA" if is_ca else "US"
        currency = "CAD" if is_ca else "USD"

        # Lookup quote from cache
        quote = None
        with DataProviderManager._LOCK:
            if norm_sym in DataProviderManager._CACHE:
                quote = DataProviderManager._CACHE[norm_sym]
        if not quote:
            try:
                quote = data_provider_manager.get_stock_quote(norm_sym)
            except Exception:
                quote = None
        if not quote and norm_sym in FALLBACK_STOCK_DATA:
            quote = FALLBACK_STOCK_DATA[norm_sym]
        if not quote:
            quote = {}

        curr_p = float(quote.get("current_price") or item.buy_in_price or cls._resolve_baseline_price(norm_sym))
        sma50 = float(quote.get("fifty_day_sma") or (curr_p * 0.98))
        sma200 = float(quote.get("two_hundred_day_sma") or (curr_p * 0.95))
        buy_p = float(item.buy_in_price) if item.buy_in_price else None

        adaptive_falsification = PriceAlertEngine.compute_adaptive_falsification_floor(
            current_price=curr_p,
            sma_50=sma50,
            sma_200=sma200,
            buy_in_price=buy_p,
            atr_14=float(quote.get("atr_14") or 0.0),
            rsi_14=float(quote.get("rsi_14") or 0.0),
            vol_ratio=float(quote.get("vol_ratio_5d_20d") or 1.0)
        )
        falsification_floor = adaptive_falsification["falsification_floor"]

        trend_eval = PriceAlertEngine.evaluate_symbol_trend_temperature(quote) if quote else {}
        batting_zone = trend_eval.get("hitting_zone", "RIGHT_SIDE")
        trend_state = trend_eval.get("state", "WARM")

        unrealized_pnl = None
        total_value = None
        dist_to_target = None
        dist_to_floor = None

        if item.bucket == "HOLDING":
            buy_p = float(item.buy_in_price or curr_p)
            shares = float(item.shares_held or 10.0)
            total_value = round(shares * curr_p, 2)
            if buy_p > 0:
                unrealized_pnl = round(((curr_p - buy_p) / buy_p) * 100.0, 2)
            if falsification_floor and curr_p > 0:
                dist_to_floor = round(((curr_p - falsification_floor) / falsification_floor) * 100.0, 2)
        elif item.bucket == "WATCHLIST":
            target_p = float(item.target_buy_price or (curr_p * 0.95))
            if target_p > 0:
                dist_to_target = round(((curr_p - target_p) / target_p) * 100.0, 2)

        # Day signal logic
        day_signal = "HOLD_CORE"
        if item.bucket == "HOLDING":
            if falsification_floor and curr_p <= falsification_floor * 1.03:
                day_signal = "DEFEND_FLOOR"
            elif unrealized_pnl is not None and unrealized_pnl >= 25.0:
                day_signal = "TRIM_EXTENDED"
            else:
                day_signal = "HOLD_CORE"
        elif item.bucket == "WATCHLIST":
            target_p = float(item.target_buy_price or (curr_p * 0.95))
            if curr_p <= target_p and batting_zone == "RIGHT_SIDE":
                day_signal = "SCALE_IN_READY"
            else:
                day_signal = "WATCH_PULLBACK"

        day_signal_explanation = cls.ACTION_TAG_EXPLANATIONS.get(day_signal, "")

        return {
            "symbol": norm_sym,
            "company_name": item.company_name or cls._resolve_company_name(norm_sym),
            "market": market,
            "currency": currency,
            "bucket": item.bucket,
            "current_price": round(curr_p, 2),
            "buy_in_price": round(item.buy_in_price, 2) if item.buy_in_price else None,
            "target_buy_price": round(item.target_buy_price, 2) if item.target_buy_price else None,
            "falsification_floor": falsification_floor,
            "unrealized_pnl_pct": unrealized_pnl,
            "distance_to_target_pct": dist_to_target,
            "distance_to_floor_pct": dist_to_floor,
            "portfolio_allocation_pct": item.portfolio_allocation_pct or 0.0,
            "batting_zone": batting_zone,
            "trend_state": trend_state,
            "related_news_count": 0,
            "latest_headline": None,
            "latest_news_url": f"https://finance.yahoo.com/quote/{norm_sym}/news",
            "latest_news_source": "Yahoo Finance",
            "day_signal": day_signal,
            "day_signal_explanation": day_signal_explanation,
            "total_value": total_value,
        }

    @classmethod
    def _is_eligible_for_recommendation(cls, item_dict: Dict[str, Any]) -> bool:
        """Returns True only if the news or commentary item is within the 1-month recommendation cutoff."""
        age = item_dict.get("age_days")
        if age is None:
            age = calculate_news_age_days(item_dict.get("published_at", "Recent"))
        return age <= MAX_RECOMMENDATION_NEWS_DAYS

    @classmethod
    def _synthesize_daily_briefing(
        cls,
        date_label: str,
        market: str,
        tracked_positions: List[Dict[str, Any]],
        news_feed: List[Dict[str, Any]],
        investor_posts: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Produces tactical Action Advice, Opportunities, and Risks in English."""
        action_advice: List[Dict[str, Any]] = []
        opportunities: List[Dict[str, Any]] = []
        risks: List[Dict[str, Any]] = []

        # Strict Recommendation Gate: Never base recommendations on news/commentary older than 1 month (30 days)
        eligible_news = [n for n in news_feed if cls._is_eligible_for_recommendation(n)]
        eligible_investors = [inv for inv in investor_posts if cls._is_eligible_for_recommendation(inv)]

        # PL-732: 5-business-day recency window & held-portfolio tracking sets for Opportunities / Risks
        holding_syms = {p["symbol"] for p in tracked_positions if p.get("bucket") == "HOLDING"}
        watchlist_syms = {p["symbol"] for p in tracked_positions if p.get("bucket") == "WATCHLIST"}
        portfolio_syms = holding_syms | watchlist_syms

        def _is_within_5_business_days(item: Dict[str, Any]) -> bool:
            cal_age = item.get("age_days")
            pub_at = item.get("published_at")
            if cal_age is None and pub_at:
                cal_age = calculate_news_age_days(str(pub_at))
            if cal_age is not None and cal_age > MAX_CATALYST_RISK_CALENDAR_DAYS:
                return False
            if pub_at:
                return calculate_business_days_age(str(pub_at)) <= MAX_CATALYST_RISK_BUSINESS_DAYS
            return (cal_age or 0) <= MAX_CATALYST_RISK_BUSINESS_DAYS

        def _with_position_telemetry(advice: Dict[str, Any], pos: Dict[str, Any]) -> Dict[str, Any]:
            advice.update({
                "company_name": pos.get("company_name") or pos.get("symbol"),
                "currency": pos.get("currency", "USD"),
                "current_price": pos.get("current_price"),
                "buy_in_price": pos.get("buy_in_price"),
                "unrealized_pnl_pct": pos.get("unrealized_pnl_pct"),
                "portfolio_allocation_pct": pos.get("portfolio_allocation_pct"),
                "falsification_floor": pos.get("falsification_floor"),
                "target_buy_price": pos.get("target_buy_price"),
                "distance_to_target_pct": pos.get("distance_to_target_pct"),
                "batting_zone": pos.get("batting_zone"),
                "trend_state": pos.get("trend_state"),
                "related_news_count": pos.get("related_news_count", 0),
            })
            return advice

        # 1. Action Advice from Tracked Positions (Consolidated Pulse + Tactical Direction)
        for pos in tracked_positions:
            sym = pos["symbol"]
            bucket = pos["bucket"]
            curr_p = pos["current_price"]
            floor = pos.get("falsification_floor")
            target = pos.get("target_buy_price")
            pnl = pos.get("unrealized_pnl_pct")
            day_sig = pos.get("day_signal", "HOLD_CORE")
            sig_expl = cls.ACTION_TAG_EXPLANATIONS.get(day_sig, "")

            # Resolve best matching recent news (<= 1 month) or investor disclosure source for this ticker
            rel_news = next((n for n in eligible_news if n["symbol"] == sym), None)
            rel_inv = next((inv for inv in eligible_investors if sym in inv.get("related_symbols", [])), None)
            if rel_news:
                act_source_url = rel_news["url"]
                act_source_name = rel_news["source"]
            elif rel_inv:
                act_source_url = rel_inv["source_url"]
                act_source_name = f"{rel_inv['investor_name']} ({rel_inv['institution']})"
            else:
                act_source_url = f"https://finance.yahoo.com/quote/{sym}/news"
                act_source_name = f"{sym} Financial Disclosures"

            pnl_str = f"{pnl:+.1f}%" if pnl is not None else "0.0%"
            if bucket == "HOLDING":
                if floor and curr_p <= floor * 1.03:
                    action_advice.append(_with_position_telemetry({
                        "symbol": sym,
                        "bucket": "HOLDING",
                        "market": pos["market"],
                        "category": "ACTION",
                        "urgency": "HIGH",
                        "headline": f"{sym}: Defend Falsification Floor (${floor:.2f})",
                        "rationale": f"Price is within 3% of or below the adaptive floor (${floor:.2f}). Current price is ${curr_p:.2f} ({pnl_str} P&L).",
                        "tactical_instruction": "Per Discipline rules, do not average down on the left side. Prepare mechanical stop-loss exit if the daily close decisively breaks below the floor.",
                        "time_horizon": "Today & Tomorrow",
                        "reference_price": curr_p,
                        "threshold_price": floor,
                        "source_url": act_source_url,
                        "source_name": act_source_name,
                        "action_tag": day_sig,
                        "action_tag_explanation": sig_expl,
                    }, pos))
                elif pnl is not None and pnl >= 25.0:
                    action_advice.append(_with_position_telemetry({
                        "symbol": sym,
                        "bucket": "HOLDING",
                        "market": pos["market"],
                        "category": "ACTION",
                        "urgency": "MEDIUM",
                        "headline": f"{sym}: Protect Open Gains ({pnl:+.1f}%)",
                        "rationale": f"Position shows significant unrealized appreciation at ${curr_p:.2f} against your ${pos.get('buy_in_price', curr_p):.2f} cost basis.",
                        "tactical_instruction": "Maintain core holding. Raise your trailing stop-loss floor or trim excess weight if allocation exceeds your 4% finite-bet cap.",
                        "time_horizon": "Today & Tomorrow",
                        "reference_price": curr_p,
                        "threshold_price": floor,
                        "source_url": act_source_url,
                        "source_name": act_source_name,
                        "action_tag": day_sig,
                        "action_tag_explanation": sig_expl,
                    }, pos))
                else:
                    action_advice.append(_with_position_telemetry({
                        "symbol": sym,
                        "bucket": "HOLDING",
                        "market": pos["market"],
                        "category": "ACTION",
                        "urgency": "LOW",
                        "headline": f"{sym}: Hold Core Position ({pos['trend_state']} Trend)",
                        "rationale": f"Trading comfortably at ${curr_p:.2f} above the ${floor or 0:.2f} falsification floor. Trend temperature is {pos['trend_state']}.",
                        "tactical_instruction": f"Hold active position (weight: {pos['portfolio_allocation_pct']:.1f}%). No scale-in required; let business compounding continue undisturbed.",
                        "time_horizon": "Today & Tomorrow",
                        "reference_price": curr_p,
                        "threshold_price": floor,
                        "source_url": act_source_url,
                        "source_name": act_source_name,
                        "action_tag": day_sig,
                        "action_tag_explanation": sig_expl,
                    }, pos))
            elif bucket == "WATCHLIST":
                if target and curr_p <= target and pos["batting_zone"] == "RIGHT_SIDE":
                    action_advice.append(_with_position_telemetry({
                        "symbol": sym,
                        "bucket": "WATCHLIST",
                        "market": pos["market"],
                        "category": "ACTION",
                        "urgency": "HIGH",
                        "headline": f"{sym}: Right-Side Entry Triggered (<= ${target:.2f})",
                        "rationale": f"Price (${curr_p:.2f}) has pulled back into the 95% buy zone ceiling (${target:.2f}) with right-side momentum ({pos['trend_state']} trend).",
                        "tactical_instruction": "Opportunity Window Open: Initiate a disciplined 2.0%-4.0% satellite entry after completing the Pre-Trade Soul Check.",
                        "time_horizon": "Today & Tomorrow",
                        "reference_price": curr_p,
                        "threshold_price": target,
                        "source_url": act_source_url,
                        "source_name": act_source_name,
                        "action_tag": day_sig,
                        "action_tag_explanation": sig_expl,
                    }, pos))
                else:
                    dist_str = f"{pos.get('distance_to_target_pct', 0):+.1f}%"
                    action_advice.append(_with_position_telemetry({
                        "symbol": sym,
                        "bucket": "WATCHLIST",
                        "market": pos["market"],
                        "category": "ACTION",
                        "urgency": "LOW",
                        "headline": f"{sym}: Patiently Track Toward ${target or 0:.2f} Target",
                        "rationale": f"Current price ${curr_p:.2f} is {dist_str} away from the target buy threshold. Batting zone is {pos['batting_zone']}.",
                        "tactical_instruction": "Do not chase prices on green days. Wait patiently for mean reversion into the target buy bracket with volume stabilization.",
                        "time_horizon": "Today & Tomorrow",
                        "reference_price": curr_p,
                        "threshold_price": target,
                        "source_url": act_source_url,
                        "source_name": act_source_name,
                        "action_tag": day_sig,
                        "action_tag_explanation": sig_expl,
                    }, pos))

        # Keep most urgent actions and holdings prioritized at the top of Hero Action Advice (up to 12 cards)
        urgency_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        bucket_rank = {"HOLDING": 0, "WATCHLIST": 1, "PORTFOLIO": 2}
        action_advice.sort(key=lambda a: (urgency_rank.get(a.get("urgency", "LOW"), 2), bucket_rank.get(a.get("bucket", "WATCHLIST"), 1)))
        action_advice = action_advice[:12]

        # Strict 5-Business-Day Catalyst & Risk Window, Tied to Held/Tracked Portfolio
        fresh_news = [n for n in eligible_news if _is_within_5_business_days(n)]
        fresh_investors = [inv for inv in eligible_investors if _is_within_5_business_days(inv)]

        def _news_portfolio_priority(n: Dict[str, Any]) -> tuple[int, int]:
            b = n.get("bucket", "MARKET")
            if n.get("symbol") in holding_syms or b == "HOLDING":
                p_tier = 0
            elif n.get("symbol") in watchlist_syms or b == "WATCHLIST":
                p_tier = 1
            else:
                p_tier = 2
            return (p_tier, n.get("age_days", 0))

        # 2. Opportunities Radar (Strictly <= 5 business days & prioritized by Held/Watchlist Portfolio tie)
        bullish_news_all = sorted(
            [n for n in fresh_news if n["sentiment"] == "BULLISH"],
            key=_news_portfolio_priority,
        )
        bullish_portfolio = [
            n for n in bullish_news_all
            if n.get("symbol") in portfolio_syms or n.get("bucket") in ["HOLDING", "WATCHLIST"]
        ]
        bullish_news = bullish_portfolio[:3] if len(bullish_portfolio) >= 2 else bullish_news_all[:3]
        for n in bullish_news:
            is_held = n.get("symbol") in holding_syms or n.get("bucket") == "HOLDING"
            tie_label = "Held Position" if is_held else ("Watchlist Target" if n.get("bucket") == "WATCHLIST" else "Portfolio Benchmark")
            age_label = f"{n.get('age_days', 0)}d ago"
            opportunities.append({
                "symbol": n["symbol"],
                "bucket": n["bucket"] if n["bucket"] in ["HOLDING", "WATCHLIST"] else "PORTFOLIO",
                "market": n["market"],
                "category": "OPPORTUNITY",
                "urgency": "HIGH" if is_held else "MEDIUM",
                "headline": f"[{tie_label}] {n['symbol']}: {n['title'][:60]}...",
                "rationale": f"({age_label}) {n['summary'][:130]}" + ("..." if len(n["summary"]) > 130 else ""),
                "tactical_instruction": n["portfolio_impact_note"],
                "time_horizon": f"Past 5 Business Days ({age_label})",
                "reference_price": None,
                "threshold_price": None,
                "source_url": n["url"],
                "source_name": n["source"],
            })

        # Augment opportunities with fresh key investor commentary matched to held/tracked holdings (<= 5 biz days)
        bullish_inv_candidates = [inv for inv in fresh_investors if inv["stance"] in ["BULLISH", "HIGH_CONVICTION"]]
        bullish_inv_candidates.sort(
            key=lambda inv: (
                0 if any(s in holding_syms for s in inv.get("related_symbols", [])) else (
                    1 if any(s in watchlist_syms for s in inv.get("related_symbols", [])) else 2
                ),
                inv.get("age_days", 0),
            )
        )
        for inv in bullish_inv_candidates[:2]:
            matched_held = [s for s in inv.get("related_symbols", []) if s in portfolio_syms]
            matched_preview = ", ".join(matched_held[:3] or inv["related_symbols"][:3]) or "NORTH_AMERICA"
            age_label = f"{inv.get('age_days', 0)}d ago"
            opportunities.append({
                "symbol": matched_preview,
                "bucket": "HOLDING" if any(s in holding_syms for s in inv.get("related_symbols", [])) else "PORTFOLIO",
                "market": inv["market"] if inv["market"] in ["US", "CA"] else "US",
                "category": "OPPORTUNITY",
                "urgency": "LOW",
                "headline": f"{inv['investor_name']} ({inv['institution']}): {inv['title'][:52]}...",
                "rationale": f"({age_label}) {inv['key_takeaway']}",
                "tactical_instruction": (
                    f"Portfolio Tie ({', '.join(matched_held)}): {inv['commentary'][:135]}..."
                    if matched_held
                    else f"Institutional Conviction: {inv['commentary'][:145]}..."
                ),
                "time_horizon": f"Past 5 Business Days ({age_label})",
                "reference_price": None,
                "threshold_price": None,
                "source_url": inv["source_url"],
                "source_name": f"{inv['investor_name']} ({inv['institution']})",
            })

        # 3. Risks & Falsification Watchouts (Strictly <= 5 business days & prioritized by Held/Watchlist Portfolio tie)
        bearish_news_all = sorted(
            [n for n in fresh_news if n["sentiment"] in ["BEARISH", "RISK_ALERT"]],
            key=_news_portfolio_priority,
        )
        bearish_portfolio = [
            n for n in bearish_news_all
            if n.get("symbol") in portfolio_syms or n.get("bucket") in ["HOLDING", "WATCHLIST"]
        ]
        bearish_news = bearish_portfolio[:3] if len(bearish_portfolio) >= 1 else bearish_news_all[:3]
        for n in bearish_news:
            is_held = n.get("symbol") in holding_syms or n.get("bucket") == "HOLDING"
            tie_label = "Held Position" if is_held else ("Watchlist Target" if n.get("bucket") == "WATCHLIST" else "Macro / WACC Tie")
            age_label = f"{n.get('age_days', 0)}d ago"
            held_preview = ", ".join(sorted(holding_syms)[:3])
            risk_instruction = (
                "Evaluate corporate disclosure against your holding's falsification floor. Do not average down if thesis breaks."
                if is_held
                else (
                    f"Affects held positions ({held_preview}) via discount-rate/sector headwinds. Preserve cash buffer."
                    if held_preview
                    else "Evaluate disclosure against your margin of safety before committing capital."
                )
            )
            risks.append({
                "symbol": n["symbol"],
                "bucket": n["bucket"] if n["bucket"] in ["HOLDING", "WATCHLIST"] else "PORTFOLIO",
                "market": n["market"],
                "category": "RISK",
                "urgency": "HIGH" if is_held else "MEDIUM",
                "headline": f"[{tie_label}] {n['symbol']}: {n['title'][:60]}...",
                "rationale": f"({age_label}) {n['summary'][:130]}" + ("..." if len(n["summary"]) > 130 else ""),
                "tactical_instruction": risk_instruction,
                "time_horizon": f"Past 5 Business Days ({age_label})",
                "reference_price": None,
                "threshold_price": None,
                "source_url": n["url"],
                "source_name": n["source"],
            })

        cautious_inv_candidates = [inv for inv in fresh_investors if inv["stance"] in ["DEFENSIVE", "CAUTIOUS"]]
        cautious_inv_candidates.sort(
            key=lambda inv: (
                0 if any(s in holding_syms for s in inv.get("related_symbols", [])) else (
                    1 if any(s in watchlist_syms for s in inv.get("related_symbols", [])) else 2
                ),
                inv.get("age_days", 0),
            )
        )
        for inv in cautious_inv_candidates[:2]:
            matched_held = [s for s in inv.get("related_symbols", []) if s in portfolio_syms]
            matched_preview = ", ".join(matched_held[:3] or inv["related_symbols"][:3]) or "MACRO"
            age_label = f"{inv.get('age_days', 0)}d ago"
            risks.append({
                "symbol": matched_preview,
                "bucket": "HOLDING" if any(s in holding_syms for s in inv.get("related_symbols", [])) else "PORTFOLIO",
                "market": inv["market"] if inv["market"] in ["US", "CA"] else "US",
                "category": "RISK",
                "urgency": "MEDIUM",
                "headline": f"{inv['investor_name']}: {inv['title'][:58]}...",
                "rationale": f"({age_label}) {inv['key_takeaway']}",
                "tactical_instruction": (
                    f"Portfolio Tie ({', '.join(matched_held)}): Audit net debt and falsification floors; avoid leveraged speculation."
                    if matched_held
                    else "Preserve liquidity buffer. Avoid taking speculative equity bets with high net debt or stretched multiples."
                ),
                "time_horizon": f"Past 5 Business Days ({age_label})",
                "reference_price": None,
                "threshold_price": None,
                "source_url": inv["source_url"],
                "source_name": f"{inv['investor_name']} ({inv['institution']})",
            })

        # Build executive summary narrative
        holdings_count = sum(1 for p in tracked_positions if p["bucket"] == "HOLDING")
        watchlist_count = sum(1 for p in tracked_positions if p["bucket"] == "WATCHLIST")
        exec_summary = (
            f"Tactical portfolio overview for {date_label}: Tracking {holdings_count} active holdings and {watchlist_count} watchlist targets across North American markets. "
            f"Overall market conditions reflect selective earnings-driven dispersion. Maintain defensive floors on held assets ({len([a for a in action_advice if a['urgency'] == 'HIGH'])} positions warranting elevated vigilance) "
            f"while exercising patience for right-side buy triggers on watchlisted compounders."
        )

        return {
            "date_label": date_label,
            "market_regime_context": f"North American Equity Session ({market} Scope)",
            "executive_summary": exec_summary,
            "action_advice": action_advice,
            "opportunities": opportunities,
            "risks": risks,
        }

    @staticmethod
    def _classify_sentiment(text: str) -> str:
        t = (text or "").lower()
        downside_terms = ["drop", "miss", "cut", "headwind", "risk", "probe", "decline", "fall", "warning", "slump", "loss", "restrictive", "sticky"]
        upside_terms = ["expand", "record", "accelerate", "beat", "growth", "strong", "raise", "surge", "gain", "profit", "dividend", "buyback", "easing"]

        d_count = sum(1 for term in downside_terms if term in t)
        u_count = sum(1 for term in upside_terms if term in t)

        if d_count > u_count:
            return "BEARISH" if d_count <= 2 else "RISK_ALERT"
        if u_count > d_count:
            return "BULLISH"
        return "NEUTRAL"

    @staticmethod
    def _calculate_relevance(bucket: str, credibility: str, sentiment: str) -> float:
        score = 50.0
        if bucket == "HOLDING":
            score += 40.0
        elif bucket == "WATCHLIST":
            score += 25.0
        else:
            score += 5.0

        if "Tier-1" in credibility:
            score += 10.0
        if sentiment in ["BULLISH", "RISK_ALERT"]:
            score += 5.0
        return min(100.0, score)

    @staticmethod
    def _build_impact_note(symbol: str, bucket: str, pos: Optional[Dict[str, Any]], item: Dict[str, Any], sentiment: str) -> str:
        curr_p = pos.get("current_price") if pos else None
        floor = pos.get("falsification_floor") if pos else None
        target = pos.get("target_buy_price") if pos else None
        pnl = pos.get("unrealized_pnl_pct") if pos else None

        if bucket == "HOLDING":
            floor_str = f"${floor:.2f}" if floor else "200D SMA support"
            pnl_str = f"{pnl:+.1f}%" if pnl is not None else "neutral"
            return f"Active Holding ({symbol}): Assess headline against your {floor_str} defensive floor and current {pnl_str} unrealized return."
        elif bucket == "WATCHLIST":
            target_str = f"${target:.2f}" if target else "95% buy ceiling"
            return f"Watchlist Target ({symbol}): Factor news development into your {target_str} target purchase price and right-side momentum status."
        else:
            return f"Market Benchmark ({symbol}): Catalyst influences sector valuation multiples and broader North American investor sentiment."

    @staticmethod
    def _resolve_company_name(symbol: str) -> str:
        names = {
            "NVDA": "NVIDIA Corporation",
            "MSFT": "Microsoft Corporation",
            "COST": "Costco Wholesale",
            "AAPL": "Apple Inc.",
            "BRK-B": "Berkshire Hathaway",
            "RY.TO": "Royal Bank of Canada",
            "TD.TO": "Toronto-Dominion Bank",
            "SHOP.TO": "Shopify Inc.",
            "CNQ.TO": "Canadian Natural Resources",
            "ENB.TO": "Enbridge Inc.",
            "BMO.TO": "Bank of Montreal",
        }
        return names.get(symbol.upper(), f"{symbol.upper()} Corp")

    @staticmethod
    def _resolve_baseline_price(symbol: str) -> float:
        prices = {
            "NVDA": 128.50,
            "MSFT": 448.20,
            "COST": 885.00,
            "AAPL": 224.30,
            "BRK-B": 452.10,
            "RY.TO": 158.40,
            "TD.TO": 78.50,
            "SHOP.TO": 105.20,
            "CNQ.TO": 48.60,
            "ENB.TO": 51.80,
            "BMO.TO": 122.30,
        }
        return prices.get(symbol.upper(), 100.0)
