"""
PortfolioEngine: Portfolio Position Sizing, 80/20 Barbell Kelly Sizing,
Efficient Frontier Covariance Optimizer, and Liability-Side Stress Tester.
Multi-language support for 'en', 'zh', and 'hybrid' modes.
"""

import logging
import math
import random
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, List, Optional
from backend.core.resilience import BoundedTTLCache, fetch_json_resilient

from backend.data_sources.data_provider import DataProviderManager
from backend.engines.recommendation_engine import RecommendationEngine
from backend.engines.pricing_engine import PricingEngine

logger = logging.getLogger(__name__)

# Standard Core Beta Anchor ETFs for 80% Core SAA (USD & CAD)
CORE_SAA_USD = [
    {"symbol": "SPY", "name": "SPDR S&P 500 ETF Trust", "target_pct": 30.0, "asset_class": "US Large Cap Beta", "currency": "USD", "market": "US"},
    {"symbol": "QQQ", "name": "Invesco QQQ Trust (Nasdaq-100)", "target_pct": 20.0, "asset_class": "Tech Growth Beta", "currency": "USD", "market": "US"},
    {"symbol": "SCHD", "name": "Schwab US Dividend Equity ETF", "target_pct": 10.0, "asset_class": "Quality Dividend Value", "currency": "USD", "market": "US"},
    {"symbol": "TLT", "name": "iShares 20+ Year Treasury Bond ETF", "target_pct": 10.0, "asset_class": "Long-Term Treasury Hedge", "currency": "USD", "market": "US"},
    {"symbol": "GLD", "name": "SPDR Gold Shares", "target_pct": 10.0, "asset_class": "Monetary Gold Anchor", "currency": "USD", "market": "US"}
]

CORE_SAA_CAD = [
    {"symbol": "VFV.TO", "name": "Vanguard S&P 500 Index ETF (CAD)", "target_pct": 25.0, "asset_class": "US Large Cap Beta (CAD)", "currency": "CAD", "market": "CA"},
    {"symbol": "XIC.TO", "name": "iShares Core S&P/TSX Capped Composite ETF", "target_pct": 15.0, "asset_class": "Canadian Broad Equity Beta", "currency": "CAD", "market": "CA"},
    {"symbol": "ZDV.TO", "name": "BMO Canadian Dividend ETF", "target_pct": 15.0, "asset_class": "Canadian Quality Dividend Value", "currency": "CAD", "market": "CA"},
    {"symbol": "ZFL.TO", "name": "BMO Long Federal Bond Index ETF", "target_pct": 15.0, "asset_class": "Long Federal Bond Hedge", "currency": "CAD", "market": "CA"},
    {"symbol": "CGL.TO", "name": "CI Gold Bullion Fund ETF (CAD Hedged)", "target_pct": 10.0, "asset_class": "Monetary Gold Anchor (CAD)", "currency": "CAD", "market": "CA"}
]

CORE_SAA_ETFS = CORE_SAA_USD

def get_core_saa_template(base_currency: str = "USD", macro_regime: str = "NEUTRAL") -> List[Dict[str, Any]]:
    """
    Returns 80% Core SAA ETF sleeve tilted by base currency and macro cycle regime.
    If regime is Tightening / Late-Cycle, shifts 5% from growth equity (QQQ / VFV.TO)
    into dividend / gold defensive anchors (SCHD/GLD or ZDV.TO/CGL.TO).
    """
    is_cad = str(base_currency).upper() == "CAD"
    base_template = [dict(x) for x in (CORE_SAA_CAD if is_cad else CORE_SAA_USD)]

    regime_upper = str(macro_regime).upper()
    is_tightening = any(k in regime_upper for k in ["TIGHTEN", "LATE-CYCLE", "LATE_CYCLE", "OVERHEAT", "CONTRACTION"])

    if is_tightening:
        if is_cad:
            for item in base_template:
                if item["symbol"] == "VFV.TO":
                    item["target_pct"] = round(item["target_pct"] - 5.0, 2)
                elif item["symbol"] in ["ZDV.TO", "CGL.TO"]:
                    item["target_pct"] = round(item["target_pct"] + 2.5, 2)
        else:
            for item in base_template:
                if item["symbol"] == "QQQ":
                    item["target_pct"] = round(item["target_pct"] - 5.0, 2)
                elif item["symbol"] in ["SCHD", "GLD"]:
                    item["target_pct"] = round(item["target_pct"] + 2.5, 2)

    return base_template

# Risk Profile Allocation Parameters
RISK_PROFILES = {
    "CONSERVATIVE": {
        "label": {"en": "🛡️ Conservative", "zh": "🛡️ 保守型 (防守避险)", "hybrid": "🛡️ 保守型 (Conservative)"},
        "max_per_stock_pct": 3.0,
        "cash_buffer_pct": 40.0,
        "equity_allocation_pct": 60.0,
        "is_barbell": False
    },
    "BALANCED": {
        "label": {"en": "⚖️ Balanced", "zh": "⚖️ 稳健型 (攻守兼备)", "hybrid": "⚖️ 稳健型 (Balanced)"},
        "max_per_stock_pct": 5.0,
        "cash_buffer_pct": 20.0,
        "equity_allocation_pct": 80.0,
        "is_barbell": False
    },
    "AGGRESSIVE": {
        "label": {"en": "🚀 Aggressive", "zh": "🚀 激进型 (积极进攻)", "hybrid": "🚀 激进型 (Aggressive)"},
        "max_per_stock_pct": 8.0,
        "cash_buffer_pct": 10.0,
        "equity_allocation_pct": 90.0,
        "is_barbell": False
    },
    "BARBELL_80_20": {
        "label": {
            "en": "⚖️ Barbell 80/20 (2%–4% Finite Bet Cap)",
            "zh": "⚖️ 80/20 哑铃配置 (单票 2%–4% 有限下注)",
            "hybrid": "⚖️ 80/20 哑铃配置 (2%–4% Cap)"
        },
        "core_saa_alloc_pct": 80.0,
        "satellite_taa_alloc_pct": 20.0,
        "trial_per_stock_pct": 2.0,
        "max_per_stock_pct": 4.0,
        "cash_buffer_pct": 0.0,
        "equity_allocation_pct": 100.0,
        "is_barbell": True
    }
}


class PortfolioEngine:
    """Calculates risk-adjusted portfolio share counts, Kelly sizing, and Efficient Frontier analytics."""

    @classmethod
    def calculate_position_sizes(
        cls,
        cash_balance: float,
        risk_profile: str = "BALANCED",
        currency: str = "USD",
        base_currency: Optional[str] = None,
        macro_regime: str = "NEUTRAL",
        selected_symbols: Optional[List[str]] = None,
        lang: str = "en",
        macro_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Executes position sizing calculations for given capital, base currency, and risk profile.
        Supports standard portfolios and 80/20 Barbell allocation with macro-tilted USD & CAD ETF sleeves.
        """
        eff_currency = (base_currency or currency or "USD").upper()
        raw_profile = risk_profile.upper()
        if raw_profile in ["MIANJI_BARBELL_80_20", "BARBELL_80_20"]:
            profile_key = "BARBELL_80_20"
        elif raw_profile in RISK_PROFILES:
            profile_key = raw_profile
        else:
            profile_key = "BALANCED"

        profile_params = RISK_PROFILES[profile_key]
        is_barbell = profile_params.get("is_barbell", False)
        max_stock_pct = profile_params["max_per_stock_pct"]
        cash_buffer_pct = profile_params.get("cash_buffer_pct", 0.0)
        equity_alloc_pct = profile_params.get("equity_allocation_pct", 100.0)

        # Default to top recommended stocks if no custom symbols provided
        if not selected_symbols or len(selected_symbols) == 0:
            recs_data = RecommendationEngine.get_top_recommendations(lang=lang)
            sector_stocks = [s["symbol"] for s in recs_data.get("sector_overweight_stocks", [])[:4]]
            leader_stocks = [s["symbol"] for s in recs_data.get("overall_recommended_stocks", [])[:4]]
            gold_stocks = [s["symbol"] for s in recs_data.get("gold_nugget_stocks", [])[:4]]
            selected_symbols = sector_stocks + leader_stocks + gold_stocks

        unique_symbols = list(dict.fromkeys(selected_symbols))

        position_breakdown = []
        total_allocated_dollars = 0.0

        # PL-726.4.3: VIX Volatility Regime Position Sizing Haircut
        vix_val = float((macro_data or {}).get("vix_level") or 18.0)
        vix_roc_val = float((macro_data or {}).get("vix_5d_roc_pct") or 0.0)
        is_high_vix = bool(vix_val >= 22.0 or vix_roc_val >= 20.0)
        if is_high_vix:
            max_stock_pct = min(max_stock_pct, 2.5)

        if is_barbell:
            # 80/20 Barbell: 80% Core Beta Anchors + 20% Satellite (2%-4% cap each)
            core_saa_pct = profile_params.get("core_saa_alloc_pct", 80.0)
            satellite_pool_pct = (profile_params.get("satellite_taa_alloc_pct", 20.0) * 0.50) if is_high_vix else profile_params.get("satellite_taa_alloc_pct", 20.0)
            core_template = get_core_saa_template(base_currency=eff_currency, macro_regime=macro_regime)

            # 1. Core SAA Allocations (80%)
            for etf in core_template:
                etf_weight = etf["target_pct"]
                target_dollar = round(cash_balance * (etf_weight / 100.0), 2)
                stock_data = DataProviderManager.get_stock_data(etf["symbol"])
                price = stock_data.get("current_price", 100.0)
                shares = math.floor(target_dollar / price) if price > 0 else 0
                actual_dollar = round(shares * price, 2)
                actual_weight = round((actual_dollar / cash_balance) * 100.0, 2) if cash_balance > 0 else 0.0
                total_allocated_dollars += actual_dollar

                position_breakdown.append({
                    "symbol": etf["symbol"],
                    "company_name": f"{etf['name']} [Core SAA]",
                    "market": etf.get("market", "CA" if etf["symbol"].endswith(".TO") else "US"),
                    "currency": etf.get("currency", "CAD" if etf["symbol"].endswith(".TO") else "USD"),
                    "current_price": price,
                    "target_weight_pct": round(etf_weight, 2),
                    "actual_weight_pct": actual_weight,
                    "target_dollar_amount": target_dollar,
                    "actual_allocated_amount": actual_dollar,
                    "executable_shares": shares,
                    "is_ca": etf["symbol"].endswith(".TO") or etf.get("market") == "CA",
                    "allocation_tier": "CORE_SAA",
                    "action_status": "CORE_BETA",
                    "batting_zone": "RIGHT_SIDE",
                    "readiness_status": "BUY_READY",
                    "execution_advice": "DCA beta allocation" if lang == "en" else "定投核心指数底仓"
                })

            # 2. Satellite TAA Allocations (20% pool, max 4% finite bet cap per stock)
            num_satellite = len(unique_symbols)
            raw_sat_weight = min(max_stock_pct, satellite_pool_pct / max(1, num_satellite))
            sat_dollar_per_stock = cash_balance * (raw_sat_weight / 100.0)

            for symbol in unique_symbols:
                stock_data = DataProviderManager.get_stock_data(symbol)
                curr_price = stock_data.get("current_price", 100.0)
                comp_name = stock_data.get("company_name", symbol)
                mkt = stock_data.get("market", "US")
                curr = stock_data.get("currency", currency)

                share_count = math.floor(sat_dollar_per_stock / curr_price) if curr_price > 0 else 0
                actual_allocated = round(share_count * curr_price, 2)
                actual_weight = round((actual_allocated / cash_balance) * 100.0, 2) if cash_balance > 0 else 0.0
                total_allocated_dollars += actual_allocated

                pricing_eval = {}
                try:
                    pricing_eval = PricingEngine.evaluate_pricing_and_entry_zone(stock_data, lang=lang)
                except Exception:
                    pass

                action_st = pricing_eval.get("action_status", "PULLBACK_WATCH")
                b_zone = pricing_eval.get("batting_zone", "RIGHT_SIDE")
                buy_max_val = pricing_eval.get("ideal_buy_range_max")

                if action_st == "IN_BUY_ZONE" and b_zone == "RIGHT_SIDE":
                    readiness = "BUY_READY"
                    exec_note = "Immediate buy bracket execution." if lang == "en" else "处于右侧买入区间，可按计划分批买入。"
                elif action_st in ["LEFT_SIDE_WATCH", "左侧观察期"] or b_zone != "RIGHT_SIDE":
                    readiness = "LEFT_SIDE_AWAIT"
                    exec_note = f"Left-side momentum; await right-side turn. Target bracket ceiling: ${buy_max_val or curr_price}." if lang == "en" else f"左侧探底中，暂勿建仓。待右侧企稳，参考上限 ${buy_max_val or curr_price}。"
                else:
                    readiness = "WAIT_PULLBACK"
                    exec_note = f"Place limit order near buy ceiling ${buy_max_val or curr_price}." if lang == "en" else f"等待回调，建议在 ${buy_max_val or curr_price} 附近挂限价单。"

                position_breakdown.append({
                    "symbol": symbol,
                    "company_name": f"{comp_name} [Satellite TAA]",
                    "market": mkt,
                    "currency": curr,
                    "current_price": curr_price,
                    "target_weight_pct": round(raw_sat_weight, 2),
                    "actual_weight_pct": actual_weight,
                    "target_dollar_amount": round(sat_dollar_per_stock, 2),
                    "actual_allocated_amount": actual_allocated,
                    "executable_shares": share_count,
                    "is_ca": symbol.endswith(".TO"),
                    "allocation_tier": "SATELLITE_TAA",
                    "action_status": action_st,
                    "batting_zone": b_zone,
                    "readiness_status": readiness,
                    "execution_advice": exec_note,
                    "ideal_buy_range_min": pricing_eval.get("ideal_buy_range_min"),
                    "ideal_buy_range_max": buy_max_val
                })

            strategy_summary = (
                f"Barbell 80/20 Architecture: 80% Core SAA beta anchors (SPY/QQQ/SCHD/TLT/GLD) and 20% Satellite TAA with finite bet cap (max {max_stock_pct}% per stock, trial 2%)."
                if lang == "en" else
                (f"80/20 哑铃资产配置架构：80% 核心底仓 (SPY/QQQ/SCHD/TLT/GLD) 获取大盘Beta与对冲，20% 卫星仓位实行有限下注（单票上限 {max_stock_pct}%，试仓 2%）。"
                 if lang == "zh" else
                 f"80/20 哑铃资产配置 (Barbell SAA/TAA): 80% Core Beta + 20% Satellite (Max {max_stock_pct}% Cap).")
            )
        else:
            # Standard single-tier allocation
            raw_weight_per_stock = min(max_stock_pct, 100.0 / max(1, len(unique_symbols)))
            target_dollar_per_stock = cash_balance * (raw_weight_per_stock / 100.0)

            for symbol in unique_symbols:
                stock_data = DataProviderManager.get_stock_data(symbol)
                curr_price = stock_data.get("current_price", 100.0)
                comp_name = stock_data.get("company_name", symbol)
                mkt = stock_data.get("market", "US")
                curr = stock_data.get("currency", currency)

                share_count = math.floor(target_dollar_per_stock / curr_price) if curr_price > 0 else 0
                actual_allocated_dollars = round(share_count * curr_price, 2)
                actual_weight_pct = round((actual_allocated_dollars / cash_balance) * 100.0, 2) if cash_balance > 0 else 0.0

                total_allocated_dollars += actual_allocated_dollars

                pricing_eval = {}
                try:
                    pricing_eval = PricingEngine.evaluate_pricing_and_entry_zone(stock_data, lang=lang)
                except Exception:
                    pass

                action_st = pricing_eval.get("action_status", "PULLBACK_WATCH")
                b_zone = pricing_eval.get("batting_zone", "RIGHT_SIDE")
                buy_max_val = pricing_eval.get("ideal_buy_range_max")

                if action_st == "IN_BUY_ZONE" and b_zone == "RIGHT_SIDE":
                    readiness = "BUY_READY"
                    exec_note = "Immediate buy bracket execution." if lang == "en" else "处于右侧买入区间，可按计划分批买入。"
                elif action_st in ["LEFT_SIDE_WATCH", "左侧观察期"] or b_zone != "RIGHT_SIDE":
                    readiness = "LEFT_SIDE_AWAIT"
                    exec_note = f"Left-side momentum; await right-side turn. Target bracket ceiling: ${buy_max_val or curr_price}." if lang == "en" else f"左侧探底中，暂勿建仓。待右侧企稳，参考上限 ${buy_max_val or curr_price}。"
                else:
                    readiness = "WAIT_PULLBACK"
                    exec_note = f"Place limit order near buy ceiling ${buy_max_val or curr_price}." if lang == "en" else f"等待回调，建议在 ${buy_max_val or curr_price} 附近挂限价单。"

                position_breakdown.append({
                    "symbol": symbol,
                    "company_name": comp_name,
                    "market": mkt,
                    "currency": curr,
                    "current_price": curr_price,
                    "target_weight_pct": round(raw_weight_per_stock, 2),
                    "actual_weight_pct": actual_weight_pct,
                    "target_dollar_amount": round(target_dollar_per_stock, 2),
                    "actual_allocated_amount": actual_allocated_dollars,
                    "executable_shares": share_count,
                    "is_ca": symbol.endswith(".TO"),
                    "allocation_tier": "STANDARD",
                    "action_status": action_st,
                    "batting_zone": b_zone,
                    "readiness_status": readiness,
                    "execution_advice": exec_note,
                    "ideal_buy_range_min": pricing_eval.get("ideal_buy_range_min"),
                    "ideal_buy_range_max": buy_max_val
                })

            strategy_summary = (
                f"Calculated position sizing for {currency} ${cash_balance:,.2f} capital under {profile_key} risk profile ({equity_alloc_pct}% equity, {cash_buffer_pct}% cash buffer)."
                if lang == "en" else
                (f"已完成 {currency} ${cash_balance:,.2f} 资金在【{profile_params['label']['zh']}】模型下的仓位配比计算（股票仓位 {equity_alloc_pct}%，预留现金 {cash_buffer_pct}%）。"
                 if lang == "zh" else
                 f"已完成 {currency} ${cash_balance:,.2f} 在【{profile_params['label']['hybrid']}】模型下的仓位配比 (Position Sizing)。")
            )

        residual_unallocated_cash = round(cash_balance - total_allocated_dollars, 2)

        return {
            "cash_balance": cash_balance,
            "currency": currency,
            "base_currency": eff_currency,
            "active_macro_regime": macro_regime,
            "risk_profile": profile_key,
            "risk_profile_label": profile_params["label"].get(lang, profile_params["label"]["en"]),
            "equity_allocation_pct": equity_alloc_pct,
            "cash_buffer_pct": cash_buffer_pct,
            "max_per_stock_pct": max_stock_pct,
            "is_barbell": is_barbell,
            "total_allocated_dollars": round(total_allocated_dollars, 2),
            "residual_unallocated_cash": residual_unallocated_cash,
            "strategy_summary": strategy_summary,
            "position_breakdown": position_breakdown
        }

    @classmethod
    def calibrate_win_probability(cls, conviction_score: float, is_fallback_data: bool = False) -> float:
        """
        Calibrates raw conviction score into a Bayesian-shrunk win probability:
          p_raw = min(max(conviction_score / 100.0, 0.05), 0.95)
          p_shrunk = 0.50 + 0.35 * (p_raw - 0.50)
        If is_fallback_data, applies a 0.90 multiplier (10% haircut for heuristic simulation).
        """
        p_raw = min(max(float(conviction_score) / 100.0, 0.05), 0.95)
        p_shrunk = 0.50 + 0.35 * (p_raw - 0.50)
        if is_fallback_data:
            p_shrunk *= 0.90
        return round(max(0.01, min(0.99, p_shrunk)), 4)

    @classmethod
    def calculate_kelly_position(
        cls,
        win_prob: float = 0.55,
        upside_pct: float = 25.0,
        stop_loss_pct: float = 8.0,
        kelly_fraction: float = 0.25,
        max_cap_pct: float = 4.0,
        conviction_score: Optional[float] = None,
        same_sector_count: int = 0,
        is_fallback_data: bool = False,
        macro_data: Optional[Dict[str, Any]] = None,
        vix_level: Optional[float] = None,
        vix_5d_roc_pct: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Calculates Fractional Kelly position sizing with Bayesian win probability shrinkage,
        sector correlation penalty factor, and finite bet cap (2%-4%).
        Formula:
          b = upside_pct / max(0.5, abs(stop_loss_pct))
          f* = p - (1-p)/b
          f_quarter = kelly_fraction * f*
          penalty = 1.0 / (1.0 + 0.25 * same_sector_count) if same_sector_count > 0 else 1.0
          w_rec = min(max_cap_pct, max(0.0, 100 * f_quarter * penalty))
        """
        if conviction_score is not None:
            p = cls.calibrate_win_probability(conviction_score, is_fallback_data=is_fallback_data)
            calibrated_p = p
        else:
            p = max(0.01, min(0.99, float(win_prob)))
            calibrated_p = None

        q = 1.0 - p
        loss = max(0.5, abs(float(stop_loss_pct)))
        upside = max(0.01, float(upside_pct))

        b = upside / loss
        f_star = p - (q / b)
        f_fraction = f_star * kelly_fraction

        # PL-726.4.3: VIX Volatility Regime Position Sizing Haircut
        vix_eff = float((macro_data or {}).get("vix_level") or (vix_level if vix_level is not None else 18.0))
        vix_roc_eff = float((macro_data or {}).get("vix_5d_roc_pct") or (vix_5d_roc_pct if vix_5d_roc_pct is not None else 0.0))
        is_high_vix = bool(vix_eff >= 22.0 or vix_roc_eff >= 20.0)
        if is_high_vix:
            max_cap_pct = min(max_cap_pct, 2.5)
            f_fraction *= 0.50

        # Sector correlation penalty factor: 1.0 / (1.0 + 0.25 * same_sector_count)
        if same_sector_count > 0:
            penalty = round(1.0 / (1.0 + 0.25 * same_sector_count), 3)
        else:
            penalty = 1.0

        raw_weight = f_fraction * 100.0 * penalty
        recommended_weight = min(max_cap_pct, max(0.0, round(raw_weight, 2)))

        return {
            "win_prob": round(p, 4),
            "calibrated_win_prob": calibrated_p,
            "correlation_penalty_factor": penalty,
            "same_sector_count": same_sector_count,
            "upside_pct": round(upside, 2),
            "stop_loss_pct": round(loss, 2),
            "payoff_ratio_b": round(b, 2),
            "full_kelly_pct": round(f_star * 100.0, 2),
            "quarter_kelly_pct": round(f_fraction * 100.0, 2),
            "recommended_weight_pct": recommended_weight,
            "is_positive_edge": f_star > 0,
            "is_high_vix_regime": is_high_vix,
            "vix_level": vix_eff
        }

    @classmethod
    def calculate_kelly_and_finite_bet(
        cls,
        win_prob: float,
        upside_pct: float,
        stop_loss_pct: float,
        risk_profile: str = "BARBELL_80_20"
    ) -> Dict[str, Any]:
        """Alias for calculate_kelly_position supporting the backlog signature."""
        return cls.calculate_kelly_position(
            win_prob=win_prob,
            upside_pct=upside_pct,
            stop_loss_pct=stop_loss_pct,
            kelly_fraction=0.25,
            max_cap_pct=4.0
        )

    @classmethod
    def compute_efficient_frontier(
        cls,
        symbols: Optional[List[str]] = None,
        lookback_days: int = 756
    ) -> Dict[str, Any]:
        """
        Computes 3-year covariance matrix, 60-day rolling correlation,
        flags correlation decoupling (|rho_60d - rho_3y| >= 0.35),
        and simulates 400 random portfolio weights to trace the Efficient Frontier.
        """
        if not symbols or len(symbols) < 2:
            symbols = ["SPY", "QQQ", "GLD", "TLT", "NVDA", "MSFT"]

        unique_symbols = list(dict.fromkeys([s.upper() for s in symbols]))
        n_assets = len(unique_symbols)

        # Pure-Python resilient Yahoo v8 3y daily closes (zero pandas / numpy / yf.download dependency)
        def _fetch_closes(sym: str) -> Dict[str, float]:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=3y&interval=1d"
            data = fetch_json_resilient(url, host_key="yahoo_chart", timeout=4.5, retries=1)
            if not isinstance(data, dict):
                return {}
            res = (data.get("chart", {}).get("result") or [None])[0]
            if not res:
                return {}
            ts_list = res.get("timestamp") or []
            closes = (res.get("indicators", {}).get("quote") or [{}])[0].get("close") or []
            out: Dict[str, float] = {}
            for ts, c in zip(ts_list, closes):
                if c is not None and float(c) > 0:
                    day_key = str(int(ts) // 86400)
                    out[day_key] = float(c)
            return out

        returns_by_sym: Dict[str, List[float]] = {}
        try:
            with ThreadPoolExecutor(max_workers=min(8, n_assets)) as pool:
                series_maps = list(pool.map(_fetch_closes, unique_symbols))
            if all(len(m) >= 65 for m in series_maps):
                common_days = sorted(set.intersection(*(set(m.keys()) for m in series_maps)))
                if len(common_days) >= 61:
                    for sym, m in zip(unique_symbols, series_maps):
                        returns_by_sym[sym] = [
                            math.log(m[common_days[i]] / m[common_days[i - 1]])
                            for i in range(1, len(common_days))
                        ]
        except Exception as e:
            logger.info("Resilient Yahoo chart download skipped for efficient frontier: %s", e)

        # Deterministic offline fallback if live aligned history is unavailable
        if len(returns_by_sym) != n_assets:
            rng = random.Random(42)
            n_days = min(756, max(120, lookback_days))
            base_vol = 0.012
            returns_by_sym = {
                sym: [rng.gauss(0.0004, base_vol) for _ in range(n_days)]
                for sym in unique_symbols
            }
            if "SPY" in returns_by_sym and "QQQ" in returns_by_sym:
                returns_by_sym["QQQ"] = [
                    0.75 * s + 0.66 * q for s, q in zip(returns_by_sym["SPY"], returns_by_sym["QQQ"])
                ]
            if "SPY" in returns_by_sym and "TLT" in returns_by_sym:
                returns_by_sym["TLT"] = [
                    -0.30 * s + 0.95 * t for s, t in zip(returns_by_sym["SPY"], returns_by_sym["TLT"])
                ]
            first_sym = unique_symbols[0]
            returns_by_sym[first_sym][-60:] = [v * 1.5 for v in returns_by_sym[first_sym][-60:]]

        def _mean(xs: List[float]) -> float:
            return sum(xs) / len(xs) if xs else 0.0

        def _cov_and_corr(series_dict: Dict[str, List[float]], tail_n: Optional[int] = None):
            sliced = {s: (v[-tail_n:] if tail_n else v) for s, v in series_dict.items()}
            means = {s: _mean(v) for s, v in sliced.items()}
            n_obs = len(next(iter(sliced.values())))
            denom = max(1, n_obs - 1)
            cov_m: List[List[float]] = [[0.0] * n_assets for _ in range(n_assets)]
            corr_d: Dict[str, Dict[str, float]] = {s: {} for s in unique_symbols}
            stds: Dict[str, float] = {}
            for i, s1 in enumerate(unique_symbols):
                v1, m1 = sliced[s1], means[s1]
                var1 = sum((x - m1) ** 2 for x in v1) / denom
                cov_m[i][i] = var1
                stds[s1] = math.sqrt(max(0.0, var1))
                corr_d[s1][s1] = 1.0
            for i in range(n_assets):
                s1 = unique_symbols[i]
                v1, m1 = sliced[s1], means[s1]
                for j in range(i + 1, n_assets):
                    s2 = unique_symbols[j]
                    v2, m2 = sliced[s2], means[s2]
                    c12 = sum((a - m1) * (b - m2) for a, b in zip(v1, v2)) / denom
                    cov_m[i][j] = c12
                    cov_m[j][i] = c12
                    denom_std = stds[s1] * stds[s2]
                    rho = (c12 / denom_std) if denom_std > 1e-12 else 0.0
                    rho_r = round(max(-1.0, min(1.0, rho)), 2)
                    corr_d[s1][s2] = rho_r
                    corr_d[s2][s1] = rho_r
            return cov_m, corr_d, means

        cov_daily, corr_3y_dict, means_3y = _cov_and_corr(returns_by_sym)
        _, corr_60d_dict, _ = _cov_and_corr(returns_by_sym, tail_n=60)

        # 2. Correlation Decoupling Monitor (|rho_60d - rho_3y| >= 0.35)
        decoupling_alerts = []
        for i in range(n_assets):
            for j in range(i + 1, n_assets):
                s1, s2 = unique_symbols[i], unique_symbols[j]
                r_3y = float(corr_3y_dict[s1][s2])
                r_60d = float(corr_60d_dict[s1][s2])
                diff = abs(r_60d - r_3y)
                if diff >= 0.35:
                    decoupling_alerts.append({
                        "pair": [s1, s2],
                        "rho_3y": round(r_3y, 2),
                        "rho_60d": round(r_60d, 2),
                        "diff": round(diff, 2),
                        "alert_en": f"Decoupling: {s1} & {s2} 60D corr ({r_60d:.2f}) vs 3Y mean ({r_3y:.2f}) diverged by {diff:.2f}",
                        "alert_zh": f"相关性脱钩预警：{s1} 与 {s2} 近 60 日相关性 ({r_60d:.2f}) 偏离 3 年均值 ({r_3y:.2f}) 达 {diff:.2f}"
                    })

        # 3. Annualized Returns & Covariance Matrix
        annual_returns = [means_3y[s] * 252.0 for s in unique_symbols]
        cov_annual = [[cov_daily[i][j] * 252.0 for j in range(n_assets)] for i in range(n_assets)]
        rf_rate = 0.035

        # 4. Generate 400 Deterministic Monte Carlo Portfolio Points + Equal-Weight
        rng_mc = random.Random(101)
        all_weights: List[List[float]] = [[1.0 / n_assets] * n_assets]
        for _ in range(400):
            raw_w = [rng_mc.random() for _ in range(n_assets)]
            s_w = sum(raw_w) or 1.0
            all_weights.append([w / s_w for w in raw_w])

        frontier_points = []
        best_sharpe_idx = 0
        best_sharpe_val = -1e9
        min_vol_idx = 0
        min_vol_val = 1e9

        for idx, w_vec in enumerate(all_weights):
            p_ret = sum(w_vec[k] * annual_returns[k] for k in range(n_assets)) * 100.0
            p_var = 0.0
            for i in range(n_assets):
                wi = w_vec[i]
                row_cov = cov_annual[i]
                for j in range(n_assets):
                    p_var += wi * row_cov[j] * w_vec[j]
            p_vol = math.sqrt(max(1e-6, p_var)) * 100.0
            sr = (p_ret - (rf_rate * 100.0)) / max(0.1, p_vol)
            if sr > best_sharpe_val:
                best_sharpe_val = sr
                best_sharpe_idx = idx
            if p_vol < min_vol_val:
                min_vol_val = p_vol
                min_vol_idx = idx
            frontier_points.append({
                "return_pct": round(p_ret, 2),
                "volatility_pct": round(p_vol, 2),
                "sharpe_ratio": round(sr, 2),
                "weights": {unique_symbols[k]: round(w_vec[k] * 100.0, 1) for k in range(n_assets)}
            })

        max_sharpe_port = frontier_points[best_sharpe_idx]
        min_var_port = frontier_points[min_vol_idx]
        equal_weight_port = frontier_points[0]

        return {
            "symbols": unique_symbols,
            "correlation_matrix_3y": corr_3y_dict,
            "correlation_matrix_60d": corr_60d_dict,
            "correlation_decoupling_alerts": decoupling_alerts,
            "frontier_points": frontier_points[:120],  # Return representative subset for frontend rendering
            "max_sharpe_portfolio": max_sharpe_port,
            "min_variance_portfolio": min_var_port,
            "equal_weight_portfolio": equal_weight_port
        }

    @classmethod
    def evaluate_liability_stress_test(
        cls,
        total_capital: float,
        est_max_drawdown_pct: float,
        monthly_living_expense: float,
        annual_passive_income: float
    ) -> Dict[str, Any]:
        """
        Evaluates investor liability-side runway and cash flow coverage against portfolio drawdowns.
        Based on Three Accounts / Four-Money mental model.
        """
        capital = max(100.0, float(total_capital))
        drawdown_pct = max(0.0, min(99.0, float(est_max_drawdown_pct)))
        monthly_exp = max(1.0, float(monthly_living_expense))
        annual_exp = monthly_exp * 12.0
        passive_inc = max(0.0, float(annual_passive_income))

        max_drawdown_usd = round(capital * (drawdown_pct / 100.0), 2)
        drawdown_months = round(max_drawdown_usd / monthly_exp, 1)
        passive_coverage_pct = round((passive_inc / annual_exp) * 100.0, 1)
        remaining_capital = round(capital - max_drawdown_usd, 2)
        runway_months = round(remaining_capital / monthly_exp, 1)
        is_runway_secure = runway_months >= 24.0

        verdict_en = (
            f"Liability Stress Check: A -{drawdown_pct:.1f}% drawdown costs ${max_drawdown_usd:,.2f} "
            f"({drawdown_months:.1f} months of expenses). Passive income covers {passive_coverage_pct:.1f}% of annual living costs. "
            f"Post-drawdown runway is {runway_months:.1f} months ({'SECURE' if is_runway_secure else 'TIGHT'})."
        )
        verdict_zh = (
            f"负债端压力测试：极端回撤 -{drawdown_pct:.1f}% 对应资金损失 ${max_drawdown_usd:,.2f}（折合 {drawdown_months:.1f} 个月家庭支出）。"
            f"被动收入覆盖家庭年支出的 {passive_coverage_pct:.1f}%。极端回撤后剩余资金安全缓冲为 {runway_months:.1f} 个月"
            f"（{'安全' if is_runway_secure else '偏紧'}）。"
        )

        return {
            "total_capital": capital,
            "est_max_drawdown_pct": drawdown_pct,
            "max_drawdown_usd": max_drawdown_usd,
            "monthly_living_expense": monthly_exp,
            "drawdown_months_of_living_expenses": drawdown_months,
            "annual_passive_income": passive_inc,
            "passive_income_coverage_pct": passive_coverage_pct,
            "remaining_capital": remaining_capital,
            "runway_months": runway_months,
            "is_runway_secure": is_runway_secure,
            "verdict_en": verdict_en,
            "verdict_zh": verdict_zh
        }
