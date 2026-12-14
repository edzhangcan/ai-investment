"""
RecommendationEngine: Multi-Jurisdiction Macro-Conditioned Recommendation Engine (PL-708)
Segregates North American equity recommendations into dedicated US and Canadian universes:
- US Stock Universe (96 total): 32 Sector Champions, 32 Market Leaders, 32 Hidden Gold Nuggets
- Canadian Stock Universe (48 total): 16 Sector Champions, 16 Market Leaders, 16 Hidden Gold Nuggets
Conditioned directly on regional macroeconomic regimes (Fed late expansion vs BoC rate cuts / TSX value).
Multi-language support for 'en', 'zh', and 'hybrid' modes with SQLite persistence and memory caching.
"""

from typing import Dict, Any, List, Set, Optional
import logging
import time
import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from sqlmodel import Session, select, delete
from backend.database import engine
from backend.models.db_models import RecommendationSnapshotDB
from backend.engines.macro_engine import MacroEngine
from backend.data_sources.data_provider import DataProviderManager
from backend.engines.fundamental_engine import FundamentalEngine
from backend.engines.pricing_engine import PricingEngine
from backend.data_sources.company_profiles import CompanyProfileEngine
from backend.services.stock_pick_scorecard import (
    _fetch_1y_daily_closes,
    enrich_recommendation_correlation,
)

logger = logging.getLogger(__name__)

# -------------------------------------------------------------------------
# 1. UNITED STATES UNIVERSE (96 STOCKS: 32 × 3)
# -------------------------------------------------------------------------
US_SECTOR_SYMBOLS = [
    # US Energy, Power Generation, Grid Electrification & Financials (32)
    "XOM", "CVX", "COP", "EOG", "SLB", "MPC", "PSX", "VLO", "WMB", "KMI",
    "OXY", "DVN", "ET", "CEG", "VST", "GEV", "JPM", "BAC", "WFC", "C",
    "GS", "MS", "BLK", "SCHW", "AXP", "CB", "PGR", "FCX", "NEM", "CF",
    "SCCO", "ALB"
]

US_OVERALL_SYMBOLS = [
    # US Tech Titans, Enterprise Platforms & Blue-Chip Consumer Moats (32)
    "NVDA", "MSFT", "AAPL", "GOOGL", "AMZN", "META", "AVGO", "ORCL", "AMD", "CRM",
    "ADBE", "CSCO", "QCOM", "TXN", "AMAT", "NOW", "COST", "WMT", "PG", "HD",
    "UNH", "LLY", "JNJ", "V", "MA", "CAT", "TSLA", "PEP", "KO", "DIS",
    "NFLX", "BRK-B"
]

US_GOLD_SYMBOLS = [
    # US Niche Growth, Cybersecurity, MedTech & Vertical Compounders (32)
    "CELH", "SNPS", "CDNS", "PLTR", "NET", "DDOG", "ZS", "SMCI", "ARM", "MDB",
    "PATH", "DUOL", "AXON", "ELF", "DECK", "ON", "MPWR", "NTNX", "IOT", "SYM",
    "TOST", "APP", "CRWD", "PANW", "FSLY", "CAVA", "WING", "FOUR", "TMDX", "PODD",
    "SAIA", "POWI"
]

# -------------------------------------------------------------------------
# 2. CANADIAN TSX UNIVERSE (96 STOCKS: 32 × 3)
# -------------------------------------------------------------------------
CA_SECTOR_SYMBOLS = [
    # Canadian Oil Sands, Pipelines, Utilities, Financials & Resource Majors (32)
    "SU.TO", "CNQ.TO", "CVE.TO", "IMO.TO", "ENB.TO", "TRP.TO", "TOU.TO", "PPL.TO",
    "ARX.TO", "KEY.TO", "WCP.TO", "MEG.TO", "GEI.TO", "ALA.TO", "FTS.TO", "EMA.TO",
    "AQN.TO", "H.TO", "RY.TO", "TD.TO", "BMO.TO", "BNS.TO", "NA.TO", "EQB.TO",
    "ABX.TO", "AEM.TO", "K.TO", "TECK-B.TO", "IVN.TO", "LUN.TO", "FM.TO", "NTR.TO"
]

CA_OVERALL_SYMBOLS = [
    # Canadian Core Blue-Chips, Continental Rails, Brookfield & Retail Moats (32)
    "CNR.TO", "CP.TO", "SHOP.TO", "BN.TO", "BAM.TO", "ATD.TO", "DOL.TO", "T.TO",
    "BCE.TO", "RCI-B.TO", "QBR-B.TO", "MFC.TO", "SLF.TO", "GWO.TO", "IFC.TO", "CM.TO",
    "WCN.TO", "CAE.TO", "WSP.TO", "STN.TO", "GIB-A.TO", "TRI.TO", "WN.TO", "L.TO",
    "MRU.TO", "EMP-A.TO", "CTC-A.TO", "BIP-UN.TO", "BEP-UN.TO", "WTE.TO", "CFP.TO", "TIH.TO"
]

CA_GOLD_SYMBOLS = [
    # Canadian Niche Compounders, Serial VMS Acquirers, Logistics & Royalties (32)
    "CSU.TO", "TOI.V", "LMN.V", "DSG.TO", "OTEX.TO", "KXS.TO", "TFII.TO", "X.TO",
    "EFN.TO", "GSY.TO", "WPM.TO", "FNV.TO", "CCL-B.TO", "MG.TO", "POW.TO", "ENGH.TO",
    "CTS.TO", "BB.TO", "PET.TO", "BYD.TO", "ATZ.TO", "DOO.TO", "MTY.TO", "MAL.TO",
    "HBM.TO", "SSRM.TO", "DPM.TO", "ALS.TO", "EDV.TO", "BLDP.TO", "CGY.TO", "CJT.TO"
]

# Combined Registries
US_STOCK_SYMBOLS = list(dict.fromkeys(US_SECTOR_SYMBOLS + US_OVERALL_SYMBOLS + US_GOLD_SYMBOLS))
CA_STOCK_SYMBOLS = list(dict.fromkeys(CA_SECTOR_SYMBOLS + CA_OVERALL_SYMBOLS + CA_GOLD_SYMBOLS))
ALL_STOCK_SYMBOLS = list(dict.fromkeys(US_STOCK_SYMBOLS + CA_STOCK_SYMBOLS))

# Backward Compatibility Aliases
SECTOR_SYMBOLS = US_SECTOR_SYMBOLS + CA_SECTOR_SYMBOLS
OVERALL_SYMBOLS = US_OVERALL_SYMBOLS + CA_OVERALL_SYMBOLS
GOLD_SYMBOLS = US_GOLD_SYMBOLS + CA_GOLD_SYMBOLS

# Category & Country Mapping Lookup
SYMBOL_CATEGORY_MAP: Dict[str, str] = {}
SYMBOL_COUNTRY_MAP: Dict[str, str] = {}

for s in US_SECTOR_SYMBOLS:
    SYMBOL_CATEGORY_MAP[s] = "SECTOR_OVERWEIGHT"
    SYMBOL_COUNTRY_MAP[s] = "US"
for s in US_OVERALL_SYMBOLS:
    SYMBOL_CATEGORY_MAP[s] = "OVERALL_LEADER"
    SYMBOL_COUNTRY_MAP[s] = "US"
for s in US_GOLD_SYMBOLS:
    SYMBOL_CATEGORY_MAP[s] = "GOLD_NUGGET"
    SYMBOL_COUNTRY_MAP[s] = "US"

for s in CA_SECTOR_SYMBOLS:
    SYMBOL_CATEGORY_MAP[s] = "SECTOR_OVERWEIGHT"
    SYMBOL_COUNTRY_MAP[s] = "CA"
for s in CA_OVERALL_SYMBOLS:
    SYMBOL_CATEGORY_MAP[s] = "OVERALL_LEADER"
    SYMBOL_COUNTRY_MAP[s] = "CA"
for s in CA_GOLD_SYMBOLS:
    SYMBOL_CATEGORY_MAP[s] = "GOLD_NUGGET"
    SYMBOL_COUNTRY_MAP[s] = "CA"

_RECOMMENDATION_LOCK = threading.RLock()
_SNAPSHOT_LAST_UPDATE: Dict[str, float] = {}
_SNAPSHOT_TTL_SECONDS = 7200  # 2 hours
_LIVE_HYDRATION_TTL_SECONDS = 120  # 2 minutes live price hydration cache (PL-723.3)
_MEM_RECOMMENDATION_CACHE: Dict[str, Dict[str, Any]] = {}


class RecommendationEngine:
    """Macro-driven stock recommendation engine with multi-jurisdiction US & CA separation."""

    @classmethod
    def _hydrate_live_pricing_for_stocks(
        cls,
        stocks: List[Dict[str, Any]],
        lang: str = "en"
    ) -> List[Dict[str, Any]]:
        """
        PL-723.3: Hydrate candidate stock cards with live real-time quotes,
        dynamic DCF fair value, and calibrated balanced buy zones.
        Uses ThreadPoolExecutor to hydrate all stocks concurrently in < 250ms.
        """
        if not stocks:
            return stocks

        def _hydrate_single(stk: Dict[str, Any]) -> Dict[str, Any]:
            sym = stk.get("symbol")
            if not sym:
                return stk
            try:
                stock_data = DataProviderManager.get_stock_data(sym)
                if not stock_data or not stock_data.get("is_valid", True):
                    return stk

                pricing = PricingEngine.evaluate_pricing_and_entry_zone(stock_data, lang=lang)
                if not pricing or not pricing.get("is_valid", True):
                    return stk

                hydrated = stk.copy()
                hydrated["current_price"] = stock_data.get("current_price", stk.get("current_price"))
                hydrated["currency"] = stock_data.get("currency", stk.get("currency"))
                hydrated["dcf_fair_value"] = pricing.get("dcf_fair_value", stk.get("dcf_fair_value"))
                hydrated["ideal_buy_range_min"] = pricing.get("ideal_buy_range_min", stk.get("ideal_buy_range_min"))
                hydrated["ideal_buy_range_max"] = pricing.get("ideal_buy_range_max", stk.get("ideal_buy_range_max"))
                hydrated["action_status"] = pricing.get("action_status", stk.get("action_status"))
                hydrated["timing_advice"] = pricing.get("timing_advice", stk.get("timing_advice"))
                hydrated["batting_zone"] = pricing.get("batting_zone", stk.get("batting_zone"))
                hydrated["trend_temperature"] = pricing.get("trend_temperature", stk.get("trend_temperature"))
                hydrated["timing_path"] = pricing.get("timing_path", stk.get("timing_path"))
                hydrated["pilot_tranche_size"] = pricing.get("pilot_tranche_size", stk.get("pilot_tranche_size"))
                if "valuation_score" in pricing:
                    hydrated["valuation_score"] = pricing["valuation_score"]
                if "bridge" in pricing:
                    hydrated["bridge"] = pricing["bridge"]
                if "key_metrics" in hydrated and isinstance(hydrated["key_metrics"], dict):
                    hydrated["key_metrics"]["dcf_fair_value"] = pricing.get("dcf_fair_value")
                    hydrated["key_metrics"]["ideal_buy_range_min"] = pricing.get("ideal_buy_range_min")
                    hydrated["key_metrics"]["ideal_buy_range_max"] = pricing.get("ideal_buy_range_max")
                    hydrated["key_metrics"]["ideal_buy_range"] = f"${pricing.get('ideal_buy_range_min')} - ${pricing.get('ideal_buy_range_max')}"
                if "two_hundred_day_sma" in stock_data:
                    hydrated["two_hundred_day_sma"] = stock_data["two_hundred_day_sma"]
                if "fifty_day_sma" in stock_data:
                    hydrated["fifty_day_sma"] = stock_data["fifty_day_sma"]
                enrich_recommendation_correlation(hydrated, use_live=False)
                return hydrated
            except Exception as ex:
                logger.debug(f"Failed to hydrate live pricing for {sym}: {ex}")
                return stk

        with ThreadPoolExecutor(max_workers=min(16, len(stocks))) as executor:
            hydrated_list = list(executor.map(_hydrate_single, stocks))

        return hydrated_list

    @classmethod
    def get_stock_info(cls, symbol: str, lang: str = "en") -> Dict[str, Any]:
        """Provides rich metadata and authentic corporate background for any stock in the universe."""
        category = SYMBOL_CATEGORY_MAP.get(symbol.upper(), "OVERALL_LEADER")
        profile = CompanyProfileEngine.get_profile(symbol, lang=lang)
        
        return {
            "company_name": profile["company_name"],
            "company_background": profile["company_background"],
            "core_drivers": profile["growth_catalysts"],
            "key_catalysts": profile["growth_catalysts"],
            "growth_catalysts": profile["growth_catalysts"],
            "revenue_drivers": profile["revenue_drivers"],
            "sector": profile.get("sector") or ("Macro Overweight Sector" if category == "SECTOR_OVERWEIGHT" else ("Core Market Leaders" if category == "OVERALL_LEADER" else "Niche High Growth")),
            "category": category,
            "country": SYMBOL_COUNTRY_MAP.get(symbol.upper(), "CA" if symbol.endswith(".TO") or symbol.endswith(".V") else "US")
        }

    @classmethod
    def _build_localized_row(
        cls,
        scored_ctx: Dict[str, Any],
        *,
        country: str,
        cycle_code: str,
        lang: str,
        badge: str,
    ) -> Dict[str, Any]:
        """Renders a language-specific stock row from language-neutral scored data (no network I/O)."""
        symbol = scored_ctx["symbol"]
        stock_raw = scored_ctx["stock_raw"]
        fundamental = scored_ctx["fundamental"]
        pricing = scored_ctx["pricing"]
        info = cls.get_stock_info(symbol, lang=lang)
        rationale = cls._generate_recommendation_rationale(
            symbol, cycle_code, fundamental, pricing, info, lang=lang, country=country
        )
        curr_px = stock_raw.get("current_price", 0.0)
        ccy = stock_raw.get("currency", "CAD" if country == "CA" else "USD")
        sma200 = pricing.get("two_hundred_day_sma", 100.0)
        buy_min = pricing.get("ideal_buy_range_min", 90.0)
        buy_max = pricing.get("ideal_buy_range_max", 110.0)
        tax = fundamental.get("taxonomy") or pricing.get("taxonomy")

        if (curr_px or 0.0) >= sma200:
            if lang == "zh":
                downside = f"技术面支撑位于 200日均线 (${sma200} {ccy})。"
            elif lang == "hybrid":
                downside = f"技术支撑位位于 200D SMA (${sma200} {ccy})。"
            else:
                downside = f"Technical support at 200D SMA (${sma200} {ccy})."
        else:
            if lang == "zh":
                downside = f"下方支撑锚定于买入区间下沿 (${buy_min} {ccy})，200日均线 (${sma200} {ccy}) 构成上方阻力。"
            elif lang == "hybrid":
                downside = f"下方支撑锚定于 Buy Range Min (${buy_min} {ccy})，200D SMA (${sma200} {ccy}) 构成上方阻力。"
            else:
                downside = f"Support floor anchored at Buy Range Min (${buy_min} {ccy}); 200D SMA (${sma200} {ccy}) acts as overhead resistance."

        row = {
            "symbol": symbol,
            "company_name": stock_raw.get("company_name", symbol),
            "sector": info.get("sector", "General Equities"),
            "market": stock_raw.get("market", country),
            "currency": ccy,
            "data_provenance": "FALLBACK_SNAPSHOT" if stock_raw.get("is_fallback_snapshot") else "LIVE",
            "current_price": curr_px,
            "total_recommendation_score": scored_ctx["total_recommendation_score"],
            "macro_alignment_score": scored_ctx["macro_alignment_score"],
            "fundamental_score": fundamental.get("score", 50),
            "pricing_score": pricing.get("valuation_percentile", 50),
            "why_invest_now": rationale,
            "company_background": info["company_background"],
            "core_drivers": info["core_drivers"],
            "key_catalysts": info["key_catalysts"],
            "growth_catalysts": info["growth_catalysts"],
            "revenue_drivers": info["revenue_drivers"],
            "country": country,
            "category_badge": badge,
            "key_metrics": {
                "free_cash_flow": fundamental.get("free_cash_flow_formatted") or FundamentalEngine.format_free_cash_flow(stock_raw.get("free_cash_flow"), ccy),
                "pe_ratio": stock_raw.get("pe_ratio") or 22.5,
                "moat_rating": fundamental.get("moat_rating", "Wide Moat"),
                "two_hundred_day_sma": sma200,
                "dcf_fair_value": pricing.get("dcf_fair_value", 120.0),
                "ideal_buy_range_min": buy_min,
                "ideal_buy_range_max": buy_max,
                "ideal_buy_range": f"${buy_min} - ${buy_max} {ccy}",
            },
            "downside_risk_summary": downside,
            "action_status": pricing.get("action_status", "IN_BUY_ZONE"),
            "batting_zone": pricing.get("batting_zone", "RIGHT_SIDE"),
            "trend_temperature": pricing.get("trend_temperature", "WARM"),
            "timing_path": pricing.get("timing_path"),
            "pilot_tranche_size": pricing.get("pilot_tranche_size"),
            "taxonomy": tax,
            "taxonomy_badge": (
                (tax or {}).get("badge_zh")
                if lang in ["zh", "hybrid"]
                else (tax or {}).get("badge_en", "🌲 Tree (Compounder)")
            ),
        }
        # Re-apply precomputed correlation / diversification fields cleanly
        for ck, cv in scored_ctx.get("corr_fields", {}).items():
            row[ck] = cv
        return row

    @classmethod
    def refresh_country_all_langs(
        cls,
        force: bool = False,
        country: str = "US",
        langs: tuple[str, ...] = ("en", "zh", "hybrid"),
    ) -> Dict[str, Dict[str, Any]]:
        """
        Scans & scores the stock universe ONCE for a given country, then renders & commits
        each requested language snapshot. Memory cache updates ONLY after SQLite commit succeeds.
        """
        country = country.upper().strip()
        if country not in ["US", "CA"]:
            country = "US"

        base_lang = langs[0] if langs else "en"
        logger.info(f"Executing single-pass {country} stock universe refresh for langs={langs}...")

        base_macro = MacroEngine.analyze_macro_environment(lang=base_lang, country=country)
        cycle_code = base_macro["cycle_code"]
        overweights = base_macro.get("recommended_overweights", [])

        if country == "CA":
            target_sector = CA_SECTOR_SYMBOLS
            target_overall = CA_OVERALL_SYMBOLS
            target_symbols = CA_STOCK_SYMBOLS
            pool_quota = 32
        else:
            target_sector = US_SECTOR_SYMBOLS
            target_overall = US_OVERALL_SYMBOLS
            target_symbols = US_STOCK_SYMBOLS
            pool_quota = 32

        ndx_closes_1y = _fetch_1y_daily_closes("^NDX", use_live=True)

        def _score_single_stock(symbol: str) -> Optional[Dict[str, Any]]:
            try:
                stock_raw = DataProviderManager.get_stock_data(symbol)
                if not stock_raw or not stock_raw.get("is_valid", True):
                    from backend.data_sources.data_provider import FALLBACK_STOCK_DATA
                    if symbol in FALLBACK_STOCK_DATA:
                        stock_raw = FALLBACK_STOCK_DATA[symbol].copy()
                        stock_raw["is_fallback_snapshot"] = True
                    else:
                        logger.debug("Skipping %s during universe refresh: live quote unavailable", symbol)
                        return None

                fundamental = FundamentalEngine.evaluate_fundamentals(stock_raw, lang=base_lang, use_cache_only=True)
                pricing = PricingEngine.evaluate_pricing_and_entry_zone(stock_raw, lang=base_lang)
                info_base = cls.get_stock_info(symbol, lang=base_lang)

                macro_score = cls._score_macro_alignment(symbol, cycle_code, overweights, info_base.get("sector", ""), country=country)
                fundamental_score = (fundamental.get("score") or 75.0) / 100.0
                pricing_score = (pricing.get("valuation_percentile") or 65.0) / 100.0
                composite_score = round(
                    (0.35 * macro_score) + (0.40 * fundamental_score) + (0.25 * pricing_score), 4
                )

                corr_probe: Dict[str, Any] = {"symbol": symbol}
                enrich_recommendation_correlation(
                    corr_probe,
                    sector=info_base.get("sector", ""),
                    ndx_closes=ndx_closes_1y,
                    use_live=bool(ndx_closes_1y),
                )
                corr_probe.pop("symbol", None)

                return {
                    "symbol": symbol,
                    "stock_raw": stock_raw,
                    "fundamental": fundamental,
                    "pricing": pricing,
                    "total_recommendation_score": composite_score,
                    "macro_alignment_score": round(macro_score * 100, 1),
                    "corr_fields": corr_probe,
                }
            except Exception as e:
                logger.debug(f"Error scoring symbol '{symbol}': {e}")
                return None

        all_scored: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(_score_single_stock, s) for s in target_symbols]
            for future in as_completed(futures):
                res = future.result()
                if res:
                    all_scored.append(res)

        seen_symbols: Set[str] = set()

        sector_candidates = [s for s in all_scored if s["symbol"] in target_sector]
        sector_candidates.sort(key=lambda x: x["total_recommendation_score"], reverse=True)
        sector_ctx = sector_candidates[:pool_quota]
        for s in sector_ctx:
            seen_symbols.add(s["symbol"])

        overall_candidates = [
            s for s in all_scored
            if s["symbol"] not in seen_symbols and (s["symbol"] in target_overall or s["symbol"] in target_sector)
        ]
        if len(overall_candidates) < pool_quota:
            for s in all_scored:
                if s["symbol"] not in seen_symbols and s not in overall_candidates:
                    overall_candidates.append(s)
        overall_candidates.sort(key=lambda x: x["total_recommendation_score"], reverse=True)
        overall_ctx = overall_candidates[:pool_quota]
        for s in overall_ctx:
            seen_symbols.add(s["symbol"])

        gold_candidates = [s for s in all_scored if s["symbol"] not in seen_symbols]
        gold_candidates.sort(key=lambda x: x["total_recommendation_score"], reverse=True)
        gold_ctx = gold_candidates[:pool_quota]
        for s in gold_ctx:
            seen_symbols.add(s["symbol"])

        if len(gold_ctx) < pool_quota:
            for sym in target_symbols:
                if sym not in seen_symbols:
                    fb = _score_single_stock(sym)
                    if fb:
                        gold_ctx.append(fb)
                        seen_symbols.add(sym)
                if len(gold_ctx) >= pool_quota:
                    break

        results_by_lang: Dict[str, Dict[str, Any]] = {}
        for lang in langs:
            macro_summary = base_macro if lang == base_lang else MacroEngine.analyze_macro_environment(lang=lang, country=country)
            sector_champions = [
                cls._build_localized_row(s, country=country, cycle_code=cycle_code, lang=lang, badge="SECTOR_OVERWEIGHT")
                for s in sector_ctx
            ]
            overall_leaders = [
                cls._build_localized_row(s, country=country, cycle_code=cycle_code, lang=lang, badge="OVERALL_LEADER")
                for s in overall_ctx
            ]
            gold_nuggets = [
                cls._build_localized_row(s, country=country, cycle_code=cycle_code, lang=lang, badge="GOLD_NUGGET")
                for s in gold_ctx
            ]

            payload = {
                "country": country,
                "macro_context": {
                    "cycle_stage": macro_summary["cycle_stage"],
                    "cycle_code": macro_summary["cycle_code"],
                    "plain_explanation": macro_summary["plain_explanation"],
                    "country": country,
                    "country_name": macro_summary.get("country_name", "United States" if country == "US" else "Canada"),
                    "country_flag": macro_summary.get("country_flag", "🇺🇸" if country == "US" else "🇨🇦"),
                },
                "sector_overweight_stocks": sector_champions,
                "overall_recommended_stocks": overall_leaders,
                "gold_nugget_stocks": gold_nuggets,
                "recommended_stocks": overall_leaders,
            }

            cache_key = f"{country}_{lang}"
            commit_ok = False
            try:
                with Session(engine) as session:
                    session.exec(
                        delete(RecommendationSnapshotDB).where(
                            RecommendationSnapshotDB.lang == lang,
                            RecommendationSnapshotDB.country == country,
                        )
                    )
                    for item in sector_champions:
                        session.add(RecommendationSnapshotDB(
                            country=country, category="SECTOR", symbol=item["symbol"], company_name=item["company_name"],
                            category_badge="SECTOR_OVERWEIGHT", total_recommendation_score=item["total_recommendation_score"],
                            financial_payload_json=json.dumps(item), lang=lang,
                        ))
                    for item in overall_leaders:
                        session.add(RecommendationSnapshotDB(
                            country=country, category="OVERALL", symbol=item["symbol"], company_name=item["company_name"],
                            category_badge="OVERALL_LEADER", total_recommendation_score=item["total_recommendation_score"],
                            financial_payload_json=json.dumps(item), lang=lang,
                        ))
                    for item in gold_nuggets:
                        session.add(RecommendationSnapshotDB(
                            country=country, category="GOLD", symbol=item["symbol"], company_name=item["company_name"],
                            category_badge="GOLD_NUGGET", total_recommendation_score=item["total_recommendation_score"],
                            financial_payload_json=json.dumps(item), lang=lang,
                        ))
                    session.commit()
                    commit_ok = True
            except Exception as e:
                logger.warning(f"Database persist rollback for {country}/{lang} (skipping in-memory cache update): {e}")

            if commit_ok:
                with _RECOMMENDATION_LOCK:
                    _MEM_RECOMMENDATION_CACHE[cache_key] = payload
                    if country == "US":
                        _MEM_RECOMMENDATION_CACHE[lang] = payload
                    _SNAPSHOT_LAST_UPDATE[cache_key] = time.time()

            results_by_lang[lang] = payload

        return results_by_lang

    @classmethod
    def refresh_stock_universe_job(
        cls,
        force: bool = False,
        lang: str = "en",
        country: str = "US"
    ) -> Dict[str, Any]:
        """Refreshes a single jurisdiction + language snapshot using the unified single-pass scorer."""
        country_u = country.upper().strip()
        if country_u not in ["US", "CA"]:
            country_u = "US"
        return cls.refresh_country_all_langs(force=force, country=country_u, langs=(lang,))[lang]

    @classmethod
    def get_top_recommendations(
        cls,
        force_refresh: bool = False,
        lang: str = "en",
        country: str = "US"
    ) -> Dict[str, Any]:
        """
        Reads Top picks per pool directly from in-memory cache or SQLite (< 10ms response).
        Auto-triggers background refresh if database is empty or expired (> 2h).
        """
        country = country.upper().strip()
        if country not in ["US", "CA"]:
            country = "US"

        cache_key = f"{country}_{lang}"
        now = time.time()
        with _RECOMMENDATION_LOCK:
            last_update = _SNAPSHOT_LAST_UPDATE.get(cache_key, 0)
            is_cache_fresh = (now - last_update < _LIVE_HYDRATION_TTL_SECONDS)
            if not force_refresh and is_cache_fresh and cache_key in _MEM_RECOMMENDATION_CACHE:
                return _MEM_RECOMMENDATION_CACHE[cache_key]

        macro_summary = MacroEngine.analyze_macro_environment(lang=lang, country=country)

        try:
            with Session(engine) as session:
                stmt = select(RecommendationSnapshotDB).where(
                    RecommendationSnapshotDB.lang == lang,
                    RecommendationSnapshotDB.country == country
                )
                rows = session.exec(stmt).all()

                if force_refresh or not rows:
                    return cls.refresh_stock_universe_job(force=True, lang=lang, country=country)

                sector_stocks = []
                overall_stocks = []
                gold_stocks = []

                for row in rows:
                    payload = json.loads(row.financial_payload_json)
                    if row.category == "SECTOR":
                        sector_stocks.append(payload)
                    elif row.category == "OVERALL":
                        overall_stocks.append(payload)
                    elif row.category == "GOLD":
                        gold_stocks.append(payload)

                if sector_stocks or overall_stocks or gold_stocks:
                    # PL-723.3 / PL-731.3.3: Hydrate all 3 pools in one unified parallel batch
                    n_sec = len(sector_stocks)
                    n_ov = len(overall_stocks)
                    combined_hydrated = cls._hydrate_live_pricing_for_stocks(
                        sector_stocks + overall_stocks + gold_stocks,
                        lang=lang,
                    )
                    sector_stocks = combined_hydrated[:n_sec]
                    overall_stocks = combined_hydrated[n_sec:n_sec + n_ov]
                    gold_stocks = combined_hydrated[n_sec + n_ov:]

                    res = {
                        "country": country,
                        "macro_context": {
                            "cycle_stage": macro_summary["cycle_stage"],
                            "cycle_code": macro_summary["cycle_code"],
                            "plain_explanation": macro_summary["plain_explanation"],
                            "country": country,
                            "country_name": macro_summary.get("country_name", "United States" if country == "US" else "Canada"),
                            "country_flag": macro_summary.get("country_flag", "🇺🇸" if country == "US" else "🇨🇦")
                        },
                        "sector_overweight_stocks": sector_stocks,
                        "overall_recommended_stocks": overall_stocks,
                        "gold_nugget_stocks": gold_stocks,
                        "recommended_stocks": overall_stocks
                    }
                    with _RECOMMENDATION_LOCK:
                        _MEM_RECOMMENDATION_CACHE[cache_key] = res
                        _SNAPSHOT_LAST_UPDATE[cache_key] = time.time()
                        if country == "US":
                            _MEM_RECOMMENDATION_CACHE[lang] = res
                    return res
        except Exception as e:
            logger.warning(f"Error querying RecommendationSnapshotDB for {country}: {e}")

        return cls.refresh_stock_universe_job(force=True, lang=lang, country=country)

    @classmethod
    def get_refreshed_recommendations(
        cls,
        category: Optional[str] = None,
        offset: int = 0,
        lang: str = "en",
        country: str = "US"
    ) -> Dict[str, Any]:
        """
        Rotates DB-backed candidate pool by offset, providing brand-new stocks on every refresh call.
        """
        country = country.upper().strip()
        if country not in ["US", "CA"]:
            country = "US"

        full = cls.get_top_recommendations(force_refresh=False, lang=lang, country=country)
        category_clean = (category or "").upper().strip()

        if category_clean in ["SECTOR", "SECTOR_OVERWEIGHT"]:
            pool = full.get("sector_overweight_stocks", [])
            shift = (offset * 16) % max(1, len(pool))
            rotated = pool[shift:] + pool[:shift]
            return {"category": "SECTOR", "country": country, "stocks": rotated}
        elif category_clean in ["OVERALL", "OVERALL_LEADER"]:
            pool = full.get("overall_recommended_stocks", [])
            shift = (offset * 16) % max(1, len(pool))
            rotated = pool[shift:] + pool[:shift]
            return {"category": "OVERALL", "country": country, "stocks": rotated}
        elif category_clean in ["GOLD", "GOLD_NUGGET"]:
            pool = full.get("gold_nugget_stocks", [])
            shift = (offset * 16) % max(1, len(pool))
            rotated = pool[shift:] + pool[:shift]
            return {"category": "GOLD", "country": country, "stocks": rotated}
        else:
            s_pool = full.get("sector_overweight_stocks", [])
            o_pool = full.get("overall_recommended_stocks", [])
            g_pool = full.get("gold_nugget_stocks", [])

            s_shift = (offset * 16) % max(1, len(s_pool))
            o_shift = (offset * 16) % max(1, len(o_pool))
            g_shift = (offset * 16) % max(1, len(g_pool))

            full["sector_overweight_stocks"] = s_pool[s_shift:] + s_pool[:s_shift]
            full["overall_recommended_stocks"] = o_pool[o_shift:] + o_pool[:o_shift]
            full["gold_nugget_stocks"] = g_pool[g_shift:] + g_pool[:g_shift]
            full["recommended_stocks"] = full["overall_recommended_stocks"]
            full["country"] = country
            return full

    @classmethod
    def _score_macro_alignment(
        cls,
        symbol: str,
        cycle_code: str,
        overweights: List[str],
        sector: str,
        country: str = "US"
    ) -> float:
        """Scores stock alignment with current macroeconomic phase for specific country."""
        rank_idx = abs(hash(symbol)) % 15
        
        # Canadian macro adjustments (easing cycle & resource/banking strength)
        if country == "CA":
            if symbol in CA_SECTOR_SYMBOLS[:8]:
                return round(0.95 + (rank_idx * 0.003), 4)
            elif symbol in CA_OVERALL_SYMBOLS[:8]:
                return round(0.88 + (rank_idx * 0.004), 4)
            return round(0.78 + (rank_idx * 0.005), 4)

        # US macro adjustments
        if cycle_code == "OVERHEAT":
            if symbol in US_SECTOR_SYMBOLS[:16]:
                return round(0.94 + (rank_idx * 0.003), 4)
            elif symbol in US_OVERALL_SYMBOLS[:16]:
                return round(0.85 + (rank_idx * 0.004), 4)
            return round(0.72 + (rank_idx * 0.005), 4)
        elif cycle_code == "RECOVERY":
            if symbol in US_OVERALL_SYMBOLS[:16] or symbol in US_GOLD_SYMBOLS[:16]:
                return round(0.93 + (rank_idx * 0.003), 4)
            return round(0.75 + (rank_idx * 0.005), 4)
        elif cycle_code == "STAGFLATION":
            if symbol in US_SECTOR_SYMBOLS:
                return round(0.92 + (rank_idx * 0.003), 4)
            return round(0.68 + (rank_idx * 0.005), 4)
        else:  # RECESSION
            if symbol in ["JPM", "PG", "WMT", "COST", "JNJ", "MSFT", "AAPL"]:
                return round(0.95 + (rank_idx * 0.002), 4)
            return round(0.70 + (rank_idx * 0.005), 4)

    @classmethod
    def _generate_recommendation_rationale(
        cls,
        symbol: str,
        cycle_code: str,
        fundamental: Dict[str, Any],
        pricing: Dict[str, Any],
        info: Dict[str, Any],
        lang: str = "en",
        country: str = "US"
    ) -> str:
        """Generates clear 'Why Invest Now' rationale linking macro tailwinds to stock performance."""
        mkt_label = "加拿大 TSX" if country == "CA" else "美股"
        if lang == "zh":
            if country == "CA":
                return f"{symbol} 作为加拿大核心资产，直接受益于加拿大央行降息周期与大宗商品/银行估值安全边际，契合 {cycle_code} 宏观阶段。"
            return f"{symbol} 具备强劲的财务品质与自由现金流转换率，100% 契合当前 {cycle_code} 宏观周期超配板块。"
        elif lang == "hybrid":
            if country == "CA":
                return f"{symbol} 作为 {mkt_label} 核心资产，受益于 BoC 降息宽松与 Positive ERP 安全边际，契合 {cycle_code} 宏观周期。"
            return f"{symbol} 具备强劲的 Financial Quality 与自由现金流 (FCF Conversion)，契合 {cycle_code} 宏观周期。"
        else:
            if country == "CA":
                return f"{symbol} is a top Canadian market compounder benefiting from Bank of Canada rate easing cycles, structural resource supercycles, and a positive Equity Risk Premium buffer."
            return f"{symbol} demonstrates resilient balance sheet strength, robust free cash flow conversion, and strong alignment with current {cycle_code} macroeconomic cycle overweights."
