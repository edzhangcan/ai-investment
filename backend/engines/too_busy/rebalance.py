"""_facade().TooBusyEngine rebalance domain logic."""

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


def compute_portfolio_beta_telemetry(
    cls,
    holdings: Optional[List[Dict[str, Any]]] = None,
    target_long_pct: float = 0.0,
    target_leverage: float = 2.0,
    tactical_equity: float = 0.0,
    long_etf: str = "QQU.TO",
    use_live: bool = True,
) -> Optional[Dict[str, Any]]:
    """
    Display-only Nasdaq-100 correlation & beta overlap telemetry across user HOLDING stocks
    and the tactical leveraged ETF sleeve. Strictly informational — NEVER mutates QQU sizing.
    """
    if not holdings:
        return None

    ndx_bars = cls.get_ndx_daily_bars(use_live=use_live, force_refresh=False) if use_live else []
    ndx_dates = [b[0] for b in ndx_bars[-75:]]
    ndx_map = {b[0]: float(b[1]) for b in ndx_bars[-75:]}

    rows: List[Dict[str, Any]] = []
    total_holdings_val = 0.0
    weighted_beta_sum = 0.0

    # Heuristic fallback betas strictly for offline deterministic tests
    offline_betas = {"NVDA": (1.85, 0.78), "GOOGL": (0.85, 0.62), "META": (0.95, 0.64), "AAPL": (0.92, 0.72), "MSFT": (0.90, 0.75), "AMZN": (1.05, 0.70), "TSLA": (1.75, 0.60)}

    for h in holdings:
        sym = str(h.get("symbol") or "").upper().strip()
        if not sym:
            continue
        shares = float(h.get("shares_held") or 0.0)
        buy_px = float(h.get("buy_in_price") or 0.0)
        px = buy_px
        beta_60: Optional[float] = None
        corr_60: Optional[float] = None

        if use_live:
            try:
                s_map = cls.get_vol_daily_map(sym, use_live=True, force_refresh=False)
                if s_map:
                    last_d = max(s_map.keys())
                    px = float(s_map[last_d])
                    r_s, r_n = [], []
                    for i in range(1, len(ndx_dates)):
                        d0, d1 = ndx_dates[i - 1], ndx_dates[i]
                        if d0 in s_map and d1 in s_map and s_map[d0] > 0 and ndx_map.get(d0, 0) > 0:
                            r_s.append((s_map[d1] / s_map[d0]) - 1.0)
                            r_n.append((ndx_map[d1] / ndx_map[d0]) - 1.0)
                    if len(r_s) >= 20:
                        ms = sum(r_s) / len(r_s)
                        mn = sum(r_n) / len(r_n)
                        cov = sum((a - ms) * (b - mn) for a, b in zip(r_s, r_n)) / len(r_s)
                        vs = sum((a - ms) ** 2 for a in r_s) / len(r_s)
                        vn = sum((b - mn) ** 2 for b in r_n) / len(r_n)
                        if vs > 1e-12 and vn > 1e-12:
                            corr_60 = round(cov / math.sqrt(vs * vn), 2)
                            beta_60 = round(cov / vn, 2)
            except Exception:
                pass
        else:
            b_fb, c_fb = offline_betas.get(sym, (1.0, 0.60))
            beta_60, corr_60 = b_fb, c_fb
            if px <= 0:
                px = 100.0

        mkt_val = round(max(0.0, shares * px), 2) if (shares > 0 and px > 0) else 0.0
        eff_b = float(beta_60) if beta_60 is not None else 1.0
        if mkt_val > 0:
            total_holdings_val += mkt_val
            weighted_beta_sum += mkt_val * eff_b
        rows.append({
            "symbol": sym,
            "shares_held": round(shares, 4),
            "price": round(px, 2) if px > 0 else None,
            "market_value": mkt_val,
            "beta_60d_ndx": beta_60,
            "corr_60d_ndx": corr_60,
        })

    if not rows:
        return None

    holdings_beta = (
        round(weighted_beta_sum / total_holdings_val, 2)
        if total_holdings_val > 0
        else round(sum(float(r["beta_60d_ndx"] or 1.0) for r in rows) / len(rows), 2)
    )
    sleeve_beta = round((max(0.0, float(target_long_pct)) / 100.0) * float(target_leverage or 2.0), 2)
    tac_eq = max(0.0, float(tactical_equity))
    tot_combined = total_holdings_val + tac_eq
    combined_beta = (
        round((total_holdings_val * holdings_beta + tac_eq * sleeve_beta) / tot_combined, 2)
        if tot_combined > 0
        else sleeve_beta
    )

    high_overlap = bool(combined_beta >= 1.20 or (holdings_beta >= 1.15 and target_long_pct >= 40.0))
    if high_overlap:
        level = "ELEVATED_STACKING"
        note_en = (
            f"Display-Only Overlap Monitor (does NOT alter {long_etf} sizing): Your {len(rows)} stock holding(s) carry ~{holdings_beta:.2f}x ^NDX beta; "
            f"combined with {int(target_long_pct)}% {long_etf} ({sleeve_beta:.2f}x), total tracked ^NDX beta is ~{combined_beta:.2f}x."
        )
        note_zh = (
            f"持仓叠加风险透视（仅展示，不改变 {long_etf} 目标仓位）：您的 {len(rows)} 只正股持仓纳指 Beta 约 {holdings_beta:.2f}x；"
            f"叠加 {int(target_long_pct)}% {long_etf} ({sleeve_beta:.2f}x) 后，合并跟踪纳指敞口 Beta 约 {combined_beta:.2f}x。"
        )
    else:
        level = "BALANCED"
        note_en = (
            f"Display-Only Overlap Monitor (does NOT alter {long_etf} sizing): {len(rows)} stock holding(s) (~{holdings_beta:.2f}x ^NDX beta) "
            f"+ {int(target_long_pct)}% {long_etf} ({sleeve_beta:.2f}x) → combined tracked ^NDX beta ~{combined_beta:.2f}x."
        )
        note_zh = (
            f"持仓叠加风险透视（仅展示，不改变 {long_etf} 目标仓位）：{len(rows)} 只正股持仓（Beta {holdings_beta:.2f}x）"
            f"+ {int(target_long_pct)}% {long_etf} ({sleeve_beta:.2f}x) → 合并跟踪纳指 Beta 约 {combined_beta:.2f}x。"
        )

    return {
        "display_only": True,
        "modifies_qqu_sizing": False,
        "level": level,
        "holdings_count": len(rows),
        "holdings_total_value": round(total_holdings_val, 2),
        "holdings_weighted_beta_ndx": holdings_beta,
        "tactical_sleeve_beta_ndx": sleeve_beta,
        "combined_effective_beta_ndx": combined_beta,
        "holdings": rows,
        "note_en": note_en,
        "note_zh": note_zh,
    }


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
    peak_long_price: Optional[float] = None,
    days_since_last_entry: Optional[int] = None,
    min_hold_days: Optional[int] = None,
    strategy_profile: Optional[str] = None,
    current_gold_shares: int = 0,
    custom_gold_price: Optional[float] = None,
    current_secondary_shares: int = 0,
    custom_secondary_price: Optional[float] = None,
    current_bond_shares: int = 0,
    custom_bond_price: Optional[float] = None,
    cold_start_pilot_enabled: bool = True,
    stock_holdings: Optional[List[Dict[str, Any]]] = None,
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
    sec_sym = v.get("secondary_etf") or ("XIC.TO" if market.upper() == "CA" else "SPY")
    bond_sym = v.get("bond_etf") or ("ZTL.TO" if market.upper() == "CA" else "TLT")
    is_multi_asset = bool(profile_cfg and profile_cfg.get("is_multi_asset"))

    p_long = float(custom_long_price) if (custom_long_price and custom_long_price > 0) else float(regime["live_etf_prices"][long_sym])
    p_short = float(custom_short_price) if (custom_short_price and custom_short_price > 0) else float(regime["live_etf_prices"][short_sym])
    p_cash = float(custom_cash_etf_price) if (custom_cash_etf_price and custom_cash_etf_price > 0) else float(regime["live_etf_prices"][cash_sym])
    p_gold = (
        float(custom_gold_price)
        if (custom_gold_price and custom_gold_price > 0)
        else float(regime["live_etf_prices"].get(gold_sym) or cls.DEFAULT_ETF_PRICES.get(gold_sym, 244.0))
    )
    p_sec = (
        float(custom_secondary_price)
        if (custom_secondary_price and custom_secondary_price > 0)
        else float(regime["live_etf_prices"].get(sec_sym) or cls.DEFAULT_ETF_PRICES.get(sec_sym, 540.0))
    )
    p_bond = (
        float(custom_bond_price)
        if (custom_bond_price and custom_bond_price > 0)
        else float(regime["live_etf_prices"].get(bond_sym) or cls.DEFAULT_ETF_PRICES.get(bond_sym, 92.0))
    )

    n_long, n_short, n_cash = max(0, int(current_long_shares)), max(0, int(current_short_shares)), max(0, int(current_cash_etf_shares))
    n_gold = max(0, int(current_gold_shares))
    n_sec = max(0, int(current_secondary_shares))
    n_bond = max(0, int(current_bond_shares))
    raw_cash = max(0.0, float(cash_balance))

    val_long = n_long * p_long
    val_sec = n_sec * p_sec
    val_short = n_short * p_short if short_sym != cash_sym else 0.0
    val_gold = n_gold * p_gold
    val_bond = n_bond * p_bond
    val_cash_etf = n_cash * p_cash
    total_equity = round(raw_cash + val_long + val_sec + val_short + val_gold + val_bond + val_cash_etf, 2)
    has_capital = total_equity > 0.0

    curr_long_pct = round(((val_long + val_sec) / total_equity) * 100.0, 2) if has_capital else 0.0
    curr_sec_pct = round((val_sec / total_equity) * 100.0, 2) if has_capital else 0.0
    curr_short_pct = round((val_short / total_equity) * 100.0, 2) if has_capital else 0.0
    curr_gold_pct = round((val_gold / total_equity) * 100.0, 2) if has_capital else 0.0
    curr_bond_pct = round((val_bond / total_equity) * 100.0, 2) if has_capital else 0.0
    curr_cash_pct = max(0.0, round(100.0 - curr_long_pct - curr_short_pct - curr_gold_pct - curr_bond_pct, 2)) if has_capital else 100.0

    target_long_pct = float(override_target_long_pct) if override_target_long_pct is not None else float(regime["target_long_pct"])
    target_short_pct = float(override_target_short_pct) if override_target_short_pct is not None else float(regime["target_short_pct"])
    if regime["strategy_mode"] != "TOO_BUSY_DUAL":
        target_short_pct = 0.0
    if pl_mode != "OFF" and avg_long_entry_price is not None and float(avg_long_entry_price) > 0.0 and n_long > 0 and override_target_long_pct is None:
        pre_pl = float((regime.get("profit_lock") or {}).get("pre_lock_long_pct") or regime["target_long_pct"])
        entry_px = float(avg_long_entry_price)
        peak_px = max(entry_px, p_long, float(peak_long_price)) if (peak_long_price and float(peak_long_price) > 0) else max(entry_px, p_long)
        user_gain_pct = ((p_long / entry_px) - 1.0) * 100.0
        user_peak_gain_pct = ((peak_px / entry_px) - 1.0) * 100.0
        post_user_pl, updated_pl = cls._apply_profit_lock(
            pre_pl,
            profit_lock_mode=pl_mode,
            leverage=float(v.get("leverage", 3.0)),
            current_gain_pct=user_gain_pct,
            peak_gain_pct=user_peak_gain_pct,
            anchor_source="USER_AVG_ENTRY",
            long_etf=long_sym,
            cash_etf=cash_sym,
        )
        target_long_pct = post_user_pl
        regime["profit_lock"] = updated_pl

    # Cold-Start Pilot Tranching: prevents fresh 0% -> 50% lump-sum top-chasing in fragile/split regimes.
    # Strictly driven by market structure (200D SMA, Death Cross, 3M/6M momentum, macro stress, split consensus) —
    # NEVER adjusted by user's single-stock holdings.
    pre_pilot_target_long_pct = float(target_long_pct)
    feat_r = regime.get("features") or {}
    macro_adv = regime.get("macro_advisory") or {}
    consensus = regime.get("regime_consensus") or {}
    pilot_reasons: List[str] = []
    if feat_r.get("is_above_200d") is False:
        pilot_reasons.append("BELOW_200D_SMA")
    if feat_r.get("sma_50") is not None and feat_r.get("sma_250") is not None and float(feat_r["sma_50"]) <= float(feat_r["sma_250"]):
        pilot_reasons.append("DEATH_CROSS_50_BELOW_250")
    if macro_adv.get("macro_headwind_triggered"):
        pilot_reasons.append("MACRO_HEADWIND")
    if consensus.get("state") == "SPLIT_CAUTION":
        pilot_reasons.append("SPLIT_REGIME_CONSENSUS")
    if feat_r.get("roc_63_pct") is not None and feat_r.get("roc_126_pct") is not None and float(feat_r["roc_63_pct"]) < 0.0 and float(feat_r["roc_126_pct"]) < 0.0:
        pilot_reasons.append("NEGATIVE_3M_6M_MOMENTUM")

    is_cold_start_eligible = bool(
        cold_start_pilot_enabled
        and has_capital
        and not bool(regime.get("rebalance_locked"))
        and n_long == 0
        and curr_long_pct == 0.0
        and pre_pilot_target_long_pct >= 40.0
        and override_target_long_pct is None
        and not is_multi_asset
        and regime["strategy_mode"] != "CORE_1X"
        and len(pilot_reasons) > 0
    )
    cold_start_pilot_triggered = False
    if is_cold_start_eligible:
        pilot_cap = max(20.0, round((pre_pilot_target_long_pct * 0.5) / 10.0) * 10.0)
        if pilot_cap < pre_pilot_target_long_pct:
            target_long_pct = pilot_cap
            cold_start_pilot_triggered = True

    cold_start_pilot_info = {
        "enabled": bool(cold_start_pilot_enabled),
        "is_triggered": cold_start_pilot_triggered,
        "pre_pilot_long_pct": pre_pilot_target_long_pct,
        "post_pilot_long_pct": float(target_long_pct),
        "reasons": pilot_reasons,
        "note_en": (
            f"Cold-Start Pilot Tranche Active ({', '.join(pilot_reasons)}): Capped Day-1 fresh entry from "
            f"0% → {int(target_long_pct)}% {long_sym} (instead of {int(pre_pilot_target_long_pct)}% lump-sum) to avoid top-chasing in a fragile/split regime."
            if cold_start_pilot_triggered
            else "Cold-Start Pilot standby (applies only when entering fresh from 0% equity into a fragile/split regime)."
        ),
        "note_zh": (
            f"冷启动试探分批建仓已生效（触发因子：{', '.join(pilot_reasons)}）：空仓首日建仓已由一次性 "
            f"{int(pre_pilot_target_long_pct)}% 收紧为 {int(target_long_pct)}% {long_sym} 试探仓，规避分歧/均线弱势区高位一次性满打。"
            if cold_start_pilot_triggered
            else "冷启动分批保护待命（仅在空仓 0% 首次进入脆弱或跨模型分歧区间时自动将首笔仓位减半试探）。"
        ),
    }

    target_primary_long_pct = target_long_pct
    target_sec_pct = 0.0
    target_gold_pct = 0.0
    target_bond_pct = 0.0
    if is_multi_asset and override_target_long_pct is None:
        target_primary_long_pct = float(regime.get("target_primary_long_pct") or 0.0)
        target_sec_pct = float(regime.get("target_secondary_pct") or 0.0)
        target_gold_pct = float(regime.get("target_gold_pct") or 0.0)
        target_bond_pct = float(regime.get("target_bond_pct") or 0.0)
    elif profile_cfg is not None:
        g_sleeve = regime.get("gold_sleeve") or {}
        g_on = bool(g_sleeve.get("trend_on", True))
        g_cap = float(profile_cfg.get("gold_idle_cap_pct") or 0.0)
        idle_cash = max(0.0, 100.0 - target_long_pct - target_short_pct)
        target_gold_pct = round(min(idle_cash, g_cap) if (g_on and g_cap > 0.0) else 0.0, 2)
    target_cash_pct = max(0.0, round(100.0 - target_long_pct - target_short_pct - target_gold_pct - target_bond_pct, 2))

    hyst = max(0.0, min(50.0, float(hysteresis_pct)))
    eff_min_hold = int(min_hold_days) if min_hold_days is not None else int((profile_cfg or {}).get("min_hold_days") or 0)
    def_step = float((profile_cfg or {}).get("defensive_exit_step_pct") or 20.0)
    is_locked_outage = bool(regime.get("rebalance_locked"))
    has_long_holding = (n_long + n_sec) > 0
    is_safety_zero_exit = bool(has_capital and target_long_pct == 0.0 and curr_long_pct > 0.0 and has_long_holding)
    is_defensive_cut = bool(has_capital and (curr_long_pct - target_long_pct) >= def_step and has_long_holding)
    within_hyst_trigger = bool(
        abs(target_long_pct - curr_long_pct) >= hyst
        or (cold_start_pilot_triggered and abs(pre_pilot_target_long_pct - curr_long_pct) >= hyst)
        or abs(target_sec_pct - curr_sec_pct) >= hyst
        or abs(target_short_pct - curr_short_pct) >= hyst
        or abs(target_gold_pct - curr_gold_pct) >= hyst
        or abs(target_bond_pct - curr_bond_pct) >= hyst
    )
    # Add-only hold guard: throttles upward adds on existing holdings inside window;
    # never blocks fresh 0% -> long entries after a stop-out, and defensive exits (0% or >=20% cut) execute immediately
    in_hold_window = bool(eff_min_hold > 0 and days_since_last_entry is not None and int(days_since_last_entry) < eff_min_hold)
    is_defensive_action = bool(is_safety_zero_exit or is_defensive_cut)
    entry_hold_blocked = bool(
        has_capital
        and not is_locked_outage
        and has_long_holding
        and curr_long_pct > 0.0
        and within_hyst_trigger
        and in_hold_window
        and not is_defensive_action
        and target_long_pct >= curr_long_pct
    )
    exit_override_applied = bool(has_capital and not is_locked_outage and is_defensive_action and not within_hyst_trigger)
    rebalance_required = bool(
        has_capital and not is_locked_outage and not entry_hold_blocked and (within_hyst_trigger or is_defensive_action)
    )

    if not has_capital or is_locked_outage or not rebalance_required:
        target_long_shares, target_sec_shares, target_short_shares, target_gold_shares, target_bond_shares, target_cash_shares = n_long, n_sec, n_short, n_gold, n_bond, n_cash
    else:
        target_long_shares = int(math.floor((total_equity * (target_primary_long_pct / 100.0)) / p_long)) if (target_primary_long_pct > 0 and p_long > 0) else 0
        target_sec_shares = int(math.floor((total_equity * (target_sec_pct / 100.0)) / p_sec)) if (target_sec_pct > 0 and p_sec > 0) else 0
        target_short_shares = int(math.floor((total_equity * (target_short_pct / 100.0)) / p_short)) if (target_short_pct > 0 and short_sym != cash_sym) else 0
        target_gold_shares = int(math.floor((total_equity * (target_gold_pct / 100.0)) / p_gold)) if (target_gold_pct > 0 and p_gold > 0) else 0
        target_bond_shares = int(math.floor((total_equity * (target_bond_pct / 100.0)) / p_bond)) if (target_bond_pct > 0 and p_bond > 0) else 0
        rem_equity = max(
            0.0,
            total_equity
            - (target_long_shares * p_long)
            - (target_sec_shares * p_sec)
            - (target_short_shares * p_short)
            - (target_gold_shares * p_gold)
            - (target_bond_shares * p_bond),
        )
        target_cash_shares = int(math.floor(rem_equity / p_cash))

    sell_orders: List[Dict[str, Any]] = []
    buy_orders: List[Dict[str, Any]] = []

    if rebalance_required:
        order_specs = [
            (long_sym, target_long_shares - n_long, p_long, "GROWTH_ETF"),
            (sec_sym, target_sec_shares - n_sec, p_sec, "CORE_EQUITY_ETF"),
            (short_sym, (target_short_shares - n_short) if short_sym != cash_sym else 0, p_short, "INVERSE_ETF"),
            (gold_sym, target_gold_shares - n_gold, p_gold, "GOLD_HEDGE_ETF"),
            (bond_sym, target_bond_shares - n_bond, p_bond, "TREASURY_BOND_ETF"),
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
            "message_en": ev_guard.get("note_en", "High-risk catalyst active — cap/defer overnight leverage."),
            "message_zh": ev_guard.get("note_zh", "高风险事件/调仓催化生效 — 建议限制或暂缓隔夜杠杆仓位。"),
        })
    elif ev_guard.get("status") == "UNVERIFIED_CALENDAR":
        friction_warnings.append({
            "code": "CALENDAR_UNVERIFIED",
            "severity": "MEDIUM",
            "message_en": ev_guard.get("note_en", "Live economic calendar is unverified — double-check Fed speakers/macro schedule manually."),
            "message_zh": ev_guard.get("note_zh", "实时财经日历源暂离线 — 调仓前请人工核对明日宏观日程。"),
        })
    adv_evs = ev_guard.get("advisory_events") or []
    if adv_evs:
        adv_titles = ", ".join(str(e.get("title") or "") for e in adv_evs[:3] if e.get("title"))
        friction_warnings.append({
            "code": "BELLWETHER_EARNINGS_ADVISORY",
            "severity": "MEDIUM",
            "message_en": f"^NDX Bellwether Earnings Watch: {adv_titles} — monitor post-close/pre-market guidance.",
            "message_zh": f"纳指100权重财报观察：{adv_titles} — 请留意盘后/盘前指引波动。",
        })
    ov_watch = ev_guard.get("overnight_reversal_watch") or {}
    if ov_watch.get("is_triggered"):
        friction_warnings.append({
            "code": "OVERNIGHT_REVERSAL_WATCH",
            "severity": "MEDIUM",
            "message_en": ov_watch.get("note_en", "Overnight futures pulling back — wait for 15:50 ET live recalculation."),
            "message_zh": ov_watch.get("note_zh", "隔夜期指出现回吐 — 请等待明日 15:50 ET 实时重算。"),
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
    if cold_start_pilot_triggered:
        friction_warnings.append({
            "code": "COLD_START_PILOT_TRANCHE",
            "severity": "MEDIUM",
            "message_en": cold_start_pilot_info["note_en"],
            "message_zh": cold_start_pilot_info["note_zh"],
        })
    portfolio_beta_telemetry = cls.compute_portfolio_beta_telemetry(
        holdings=stock_holdings,
        target_long_pct=target_long_pct,
        target_leverage=float(v.get("leverage", 2.0)),
        tactical_equity=total_equity,
        long_etf=long_sym,
        use_live=use_live,
    )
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
        "exit_override_applied": exit_override_applied,
        "rebalance_locked": is_locked_outage,
        "min_hold_days": eff_min_hold,
        "days_since_last_entry": days_since_last_entry,
        "entry_hold_blocked": entry_hold_blocked,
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
            "secondary_etf": sec_sym if is_multi_asset else None,
            "secondary_shares": n_sec,
            "secondary_value": round(val_sec, 2),
            "secondary_pct": curr_sec_pct,
            "gold_etf": gold_sym,
            "gold_shares": n_gold,
            "gold_value": round(val_gold, 2),
            "gold_pct": curr_gold_pct,
            "bond_etf": bond_sym if is_multi_asset else None,
            "bond_shares": n_bond,
            "bond_value": round(val_bond, 2),
            "bond_pct": curr_bond_pct,
            "cash_etf": cash_sym,
            "cash_etf_shares": n_cash,
            "uninvested_cash": round(raw_cash, 2),
            "cash_total_pct": curr_cash_pct,
        },
        "target_allocation": {
            "target_long_pct": target_long_pct,
            "target_primary_long_pct": target_primary_long_pct,
            "target_secondary_pct": target_sec_pct,
            "target_short_pct": target_short_pct,
            "target_gold_pct": target_gold_pct,
            "target_bond_pct": target_bond_pct,
            "target_cash_pct": target_cash_pct,
            "target_long_shares": target_long_shares,
            "target_secondary_shares": target_sec_shares,
            "target_short_shares": target_short_shares,
            "target_gold_shares": target_gold_shares,
            "target_bond_shares": target_bond_shares,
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
        "cold_start_pilot": cold_start_pilot_info,
        "portfolio_beta_telemetry": portfolio_beta_telemetry,
        "friction_warnings": friction_warnings,
        "action_summary_en": (
            "REBALANCE LOCKED — Live ^NDX historical bars unavailable; order generation paused for capital safety."
            if is_locked_outage
            else (
                "Enter your cash balance or current share holdings above to generate whole-share EOD orders."
                if not has_capital
                else (
                    (
                        f"DEFENSIVE EXIT OVERRIDE: Execute {len(ordered_steps)} EOD order(s) at 15:50 EST to cut {long_sym} to {target_long_pct:.0f}%{gold_frag_en} and {cash_sym} to {target_cash_pct:.0f}% (hysteresis bypassed for risk defense)."
                        if exit_override_applied
                        else f"Execute {len(ordered_steps)} EOD order(s) at 15:50 EST to align {long_sym} to {target_long_pct:.0f}%{gold_frag_en} and {cash_sym} to {target_cash_pct:.0f}%."
                    )
                    if rebalance_required
                    else (
                        f"HOLD ({days_since_last_entry}/{eff_min_hold}d Asymmetric Hold): New entries paused during {eff_min_hold}-day hold window; defensive exits still execute immediately."
                        if entry_hold_blocked
                        else f"HOLD — Current allocation ({curr_long_pct:.1f}% {long_sym}) is within the {hyst:.0f}% hysteresis band of target ({target_long_pct:.0f}%)."
                    )
                )
            )
        ),
        "action_summary_zh": (
            "故障安全锁定 — ^NDX 实时历史行情暂不可用，已暂停生成交易挂单以防误操作。"
            if is_locked_outage
            else (
                "请在上方输入当前可用现金余额或持仓股数，即可计算今日尾盘整股调仓指令。"
                if not has_capital
                else (
                    (
                        f"防守平仓优先触发：请在 15:50 EST 立即执行 {len(ordered_steps)} 笔调仓单，将 {long_sym} 降至 {target_long_pct:.0f}%{gold_frag_zh}、{cash_sym} 至 {target_cash_pct:.0f}%（防御性减仓/清仓自动绕过迟滞阈值）。"
                        if exit_override_applied
                        else f"请在 15:50 EST 尾盘执行 {len(ordered_steps)} 笔整数股调仓指令：将 {long_sym} 调整至 {target_long_pct:.0f}%{gold_frag_zh}，{cash_sym} 国债现金调整至 {target_cash_pct:.0f}%。"
                    )
                    if rebalance_required
                    else (
                        f"非对称持仓锁定期 ({days_since_last_entry}/{eff_min_hold}天)：加仓暂缓执行，仅防守止损减仓保持即时通道。"
                        if entry_hold_blocked
                        else f"按兵不动 (HOLD) — 当前仓位 ({curr_long_pct:.1f}% {long_sym}) 与目标仓位 ({target_long_pct:.0f}%) 的偏差小于 {hyst:.0f}% 迟滞过滤阈值，无需交易。"
                    )
                )
            )
        ),
        "_regime": regime,
    }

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
    peak_long_price: Optional[float] = None,
    days_since_last_entry: Optional[int] = None,
    min_hold_days: Optional[int] = None,
    strategy_profile: Optional[str] = None,
    current_gold_shares: int = 0,
    current_secondary_shares: int = 0,
    current_bond_shares: int = 0,
    cold_start_pilot_enabled: bool = True,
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
        peak_long_price=peak_long_price,
        days_since_last_entry=days_since_last_entry,
        min_hold_days=min_hold_days,
        strategy_profile=strategy_profile,
        current_gold_shares=current_gold_shares,
        current_secondary_shares=current_secondary_shares,
        current_bond_shares=current_bond_shares,
        cold_start_pilot_enabled=cold_start_pilot_enabled,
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
        adv_en = f"Dual Attack detected a confirmed bear downtrend while RSI(10) >= 35 & RSI(5) >= 28. Rotate into {tgt_short_pct:.0f}% {short_sym} + {tgt_cash_pct:.0f}% {cash_sym} at 15:50 EST."
        adv_zh = f"双工激进引擎检测到确诊熊市下跌（且 RSI_10 >= 35 与 RSI_5 >= 28 均通过防暴弹底线），请在 15:50 EST 配置 {tgt_short_pct:.0f}% {short_sym} + {tgt_cash_pct:.0f}% {cash_sym}。"
    elif tgt_long_pct == 0.0:
        action_signal = "ROTATE_TO_CASH_SHIELD"
        ev_g = regime.get("event_guardrail") or {}
        if ev_g.get("status") == "EVENT_BRIDGE_DEFERRED":
            sig_en, sig_zh = (
                f"CATALYST SHIELD — DEFER ENTRY (0% {long_sym} / 100% {cash_sym})",
                f"高危事件暂缓建仓 (0% {long_sym} / 100% {cash_sym})",
            )
            adv_en = ev_g.get("note_en") or f"High-risk catalyst active while below 50D/250D SMAs. Stay 100% in {cash_sym} T-Bills at 15:50 EST."
            adv_zh = ev_g.get("note_zh") or f"均线下方叠加高风险事件/调仓催化，请在 15:50 EST 保持 100% {cash_sym} 国债现金避险。"
        else:
            sig_en, sig_zh = f"MOVE TO T-BILL SHIELD (0% {long_sym} / 100% {cash_sym})", f"切换国债避险护盾 (0% {long_sym} / 100% {cash_sym})"
            adv_en = f"^NDX broke below its 50D & 250D SMAs. Protect capital by rotating 100% into {cash_sym} T-Bills at 15:50 EST."
            adv_zh = f"纳指100跌破50日与250日生命线，请在 15:50 EST 尾盘清空 {long_sym} 并 100% 转入 {cash_sym} 国债现金避险生息。"
    elif tgt_long_pct < curr_long_pct or regime_code == "BULL_OVEREXTENDED_TRIM":
        action_signal = "TRIM_TAKE_PROFIT"
        ev_g = regime.get("event_guardrail") or {}
        if regime_code == "BULL_OVEREXTENDED_TRIM":
            sig_en, sig_zh = f"TRIM & LOCK PROFIT ({tgt_long_pct:.0f}% {long_sym} / {tgt_cash_pct:.0f}% {cash_sym})", f"减速止盈降仓 ({tgt_long_pct:.0f}% {long_sym} / {tgt_cash_pct:.0f}% {cash_sym})"
            adv_en = f"Trend velocity is overextended & decelerating ({regime['features']['ext_50_pct']:+.1f}% vs 50D SMA). Trim {long_sym} down to {tgt_long_pct:.0f}% at 15:50 EST."
            adv_zh = f"趋势超涨且5日动量减速（偏离50日线 {regime['features']['ext_50_pct']:+.1f}%），请在 15:50 EST 减仓 {long_sym} 至 {tgt_long_pct:.0f}% 锁利。"
        elif ev_g.get("is_triggered"):
            sig_en, sig_zh = f"EVENT CAP TRIM ({tgt_long_pct:.0f}% {long_sym} / {tgt_cash_pct:.0f}% {cash_sym})", f"高危事件限仓降权 ({tgt_long_pct:.0f}% {long_sym} / {tgt_cash_pct:.0f}% {cash_sym})"
            adv_en = ev_g.get("note_en") or f"High-risk catalyst guardrail active. Trim {long_sym} down to {tgt_long_pct:.0f}% at 15:50 EST."
            adv_zh = ev_g.get("note_zh") or f"高风险事件护栏生效，请在 15:50 EST 将 {long_sym} 降至 {tgt_long_pct:.0f}%。"
        else:
            sig_en, sig_zh = f"REBALANCE TRIM ({tgt_long_pct:.0f}% {long_sym} / {tgt_cash_pct:.0f}% {cash_sym})", f"风控调仓降权 ({tgt_long_pct:.0f}% {long_sym} / {tgt_cash_pct:.0f}% {cash_sym})"
            adv_en = f"Target exposure adjusted to {tgt_long_pct:.0f}% {long_sym} under {regime['regime_label_en']} (vol-scaled). Trim at 15:50 EST."
            adv_zh = f"当前处于{regime['regime_label_zh']}（波动率缩放后目标 {tgt_long_pct:.0f}%），请在 15:50 EST 减仓 {long_sym} 至 {tgt_long_pct:.0f}%。"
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
        "days_since_last_entry": ticket.get("days_since_last_entry"),
        "entry_hold_blocked": ticket.get("entry_hold_blocked"),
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
