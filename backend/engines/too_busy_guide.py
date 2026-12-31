"""
Human-Readable Explainer & Decision-Guide Builders for TooBusyEngine ("Too Busy" Tool - Tab 5).

Separates bilingual plain-English / everyday-analogy UI payloads from core quantitative execution
so both modules stay focused, readable, and easy to maintain.
"""

from typing import Dict, Any, List, Optional


# Static ETF families & structural US vs. Canada comparisons kept in a single data table
# rather than hardcoding conditional branches in multiple endpoints.
EQUIVALENT_ETF_FAMILIES: List[Dict[str, str]] = [
    {
        "family_id": "NDX_3X",
        "index_name_en": "Nasdaq-100 (^NDX)",
        "index_name_zh": "纳斯达克100 (^NDX)",
        "leverage": "3x Daily",
        "market": "US",
        "currency": "USD",
        "long_etf": "TQQQ",
        "short_etf": "SQQQ",
        "cash_etf": "SGOV",
        "best_for_en": "Primary Growth Engine: Highest liquid 3x beta; ideal for both Dual Attack and Balanced Long-Only.",
        "best_for_zh": "首选核心成长引擎：流动性最强、价差最小，同时完美适配双工激进与长多稳健模式。",
    },
    {
        "family_id": "SP500_3X",
        "index_name_en": "S&P 500 (^GSPC)",
        "index_name_zh": "标普500指数 (^GSPC)",
        "leverage": "3x Daily",
        "market": "US",
        "currency": "USD",
        "long_etf": "UPRO / SPXL",
        "short_etf": "SPXU / SPXS",
        "cash_etf": "SGOV / BIL",
        "best_for_en": "Broader 500-company US blend with slightly lower volatility and lower tech concentration than TQQQ.",
        "best_for_zh": "全美500强均衡盘：行业更分散，单日波动率略低于纯科技权重较高的纳指3倍。",
    },
    {
        "family_id": "SEMIS_3X",
        "index_name_en": "ICE Semiconductor Index",
        "index_name_zh": "费城/ICE 半导体指数",
        "leverage": "3x Daily",
        "market": "US",
        "currency": "USD",
        "long_etf": "SOXL",
        "short_etf": "SOXS",
        "cash_etf": "SGOV",
        "best_for_en": "Extreme-beta tactical satellite ONLY — huge swings (-85%+ drops); do NOT use as core beginner sleeve.",
        "best_for_zh": "极高波动战术卫星：半导体周期剧烈（回撤常达 -85%+），切勿用作新手底仓主仓。",
    },
    {
        "family_id": "NDX_1X_CORE",
        "index_name_en": "Nasdaq-100 Unleveraged (^NDX)",
        "index_name_zh": "纳斯达克100 无杠杆 (^NDX)",
        "leverage": "1x Spot",
        "market": "US / CA",
        "currency": "USD / CAD",
        "long_etf": "QQQ / QQQM (CA: QQC.TO / HXQ.TO)",
        "short_etf": "SGOV / CBIL.TO / CASH.TO",
        "cash_etf": "SGOV / CBIL.TO / CASH.TO",
        "best_for_en": "Low-stress 1x foundation (e.g., QQC.TO + CBIL.TO in CAD or QQQ + SGOV in USD) with zero leverage decay.",
        "best_for_zh": "零杠杆安心底仓（如加元 QQC.TO + CBIL.TO 或美元 QQQ + SGOV）：零融券成本与每日复利损耗。",
    },
    {
        "family_id": "CA_TSX_3X",
        "index_name_en": "Nasdaq-100 Canada BetaPro (Cboe CA / TSX)",
        "index_name_zh": "加股 BetaPro 纳指100 (Cboe CA / TSX)",
        "leverage": "3x Daily (2x Alt Available)",
        "market": "CA",
        "currency": "CAD",
        "long_etf": "TQQQ.TO (+3x BetaPro) / QQU.TO (+2x)",
        "short_etf": "SQQQ.TO (-3x BetaPro) / QQD.TO (-2x)",
        "cash_etf": "CBIL.TO / CASH.TO / PSA.TO",
        "best_for_en": "Native CAD TFSA/RRSP account: matches US 3x engine 1:1 with TQQQ.TO/SQQQ.TO while avoiding 1.5% FX conversion fees (legacy HQU.TO/HQD.TO rebranded to QQU.TO/QQD.TO).",
        "best_for_zh": "原生加元 TFSA/RRSP 账户首选：使用 Global X BetaPro TQQQ.TO/SQQQ.TO 即可实现与美股 1:1 的 3倍策略跟踪，免 1.5% 换汇损费（原 HQU/HQD 已更名为 QQU.TO/QQD.TO）。",
    },
]

US_VS_CANADA_DIFFERENCES: List[Dict[str, str]] = [
    {
        "id": "ca_3x_liquidity_mer",
        "title_en": "1. 3x Exists in Canada Too (TQQQ.TO vs. US TQQQ Liquidity & MER)",
        "title_zh": "1. 加拿大同样可交易原生 3倍 ETF（TQQQ.TO vs 美股 TQQQ 流动性与费率差异）",
        "detail_en": "Global X BetaPro offers native CAD 3x Alternative ETFs (TQQQ.TO / SQQQ.TO) alongside 2x TSX ETFs (QQU.TO / QQD.TO; replacing legacy HQU.TO / HQD.TO). US TQQQ remains far deeper in volume with 1-cent spreads and lower MER (~0.82–0.95%), whereas CAD ETFs suit pure-CAD accounts avoiding FX tolls.",
        "detail_zh": "加拿大现已通过 Global X BetaPro 另类 ETF 框架上线原生加元 3倍 TQQQ.TO / SQQQ.TO（同时保留 2倍 QQU.TO / QQD.TO，替代已下线的 HQU.TO / HQD.TO）。美股 TQQQ 成交深度与买卖点差（1美分）及管理费显著优于加股，而 TQQQ.TO 适合不愿换汇的加元 TFSA/RRSP 账户。",
    },
    {
        "id": "currency_and_fx",
        "title_en": "2. Hidden 1.5% Currency Conversion Trap in CAD Accounts",
        "title_zh": "2. 加元账户直接买美股 ETF 的 1.5% 隐藏换汇杀手",
        "detail_en": "Buying US-listed TQQQ in a pure CAD broker account triggers ~1.5% FX spread each trade (~3% round-trip), compounding fast drag. Trade native TQQQ.TO / CASH.TO in CAD or keep USD trades strictly inside a USD sub-account.",
        "detail_zh": "如果在纯加元账户频繁买卖美股 TQQQ，单边约 1.5% 的换汇点差会严重侵蚀复利收益。加元资金请直接用 TQQQ.TO / CASH.TO，美元资金请放在独立美元子账户。",
    },
    {
        "id": "tax_sheltered_accounts",
        "title_en": "3. Tax-Sheltered Matchmaking (Roth IRA vs. TFSA & RRSP)",
        "title_zh": "3. 避税账户精确配对（US Roth IRA / CA TFSA & RRSP）",
        "detail_en": "Frequent 15:50 EST rotations trigger short-term capital gains & wash-sales in taxable accounts. Keep US 3x Dual inside a Roth IRA / Tax-Sheltered account, and CAD inside TFSA/RRSP (1 trade/day max avoids CRA business-income flags).",
        "detail_zh": "高频尾盘调仓在应税账户易产生短期税负与洗售问题。美股建议放 Roth IRA 或免税账户，加元放入 TFSA/RRSP（每日收盘仅调仓一次，保持低换手以防 CRA 认定为高频商业日内交易）。",
    },
    {
        "id": "cash_yield_vehicle",
        "title_en": "4. Risk-Free Cash Parking (SGOV USD vs. CASH.TO CAD)",
        "title_zh": "4. 避险现金收息工具差异 (SGOV vs CASH.TO)",
        "detail_en": "When markets break down, US funds park in SGOV (0–3M US T-Bills); Canadian funds park in CASH.TO / PSA.TO (High-Interest Savings ETFs).",
        "detail_zh": "避险空仓期间，美元资金泊入 SGOV 短期美债，加元泊入 CASH.TO 高息储蓄 ETF，躺赚无风险利息。",
    },
]


def build_equivalent_etf_matrix() -> Dict[str, Any]:
    """Returns global 1x/2x/3x ETF execution alternatives and US vs. Canada structural constraints."""
    return {
        "families": list(EQUIVALENT_ETF_FAMILIES),
        "us_vs_canada_differences": list(US_VS_CANADA_DIFFERENCES),
    }


def build_sub_strategy_cards(
    features: Dict[str, Any],
    scores: Dict[str, Any],
    vehicles: Dict[str, Any],
    mode: str,
) -> List[Dict[str, Any]]:
    """
    Formats the S1-S7 mechanical signals into beginner-friendly telemetry cards.
    Always emits all 7 cards; S6 & S7 clearly display 'would allocate' telemetry even when dormant in Long-Only mode.
    """
    c = float(features["current_close"])
    sma_20 = float(features["sma_20"])
    sma_50 = float(features["sma_50"])
    sma_250 = float(features["sma_250"])
    ext_50 = float(features["ext_50_pct"])
    ext_250 = float(features["ext_250_pct"])
    roc_5 = float(features["roc_5_pct"])
    roc_10 = float(features["roc_10_pct"])
    roc_20 = float(features["roc_20_pct"])
    d_roc_5 = float(features["d_roc_5_pct"])
    z_bb_20 = float(features["z_bb_20"])
    rsi_5 = float(features["rsi_5"])
    rsi_10 = float(features["rsi_10"])
    sma_20 = float(features["sma_20"])
    ema_10 = float(features.get("ema_10", sma_20))
    rvol_10 = float(features.get("rvol_10_pct", 0.0))

    s1_state, s1_weight = scores["s1_state"], scores["s1_weight"]
    s2_state, s2_weight = scores["s2_state"], scores["s2_weight"]
    s3_state, s3_weight = scores["s3_state"], scores["s3_weight"]
    s3_breakdown_blocked = bool(scores.get("s3_breakdown_blocked", False))
    s4_state, s4_weight = scores["s4_state"], scores["s4_weight"]
    s4_bridge_tier = scores.get("s4_bridge_tier")
    s4_vol_blocked = bool(scores.get("s4_vol_blocked", False))
    s5_state, s5_cap_pct, s5_effect = scores["s5_state"], scores["s5_cap_pct"], scores["s5_effect"]
    s6_weight, s7_weight = scores["s6_weight"], scores["s7_weight"]

    is_dual = mode == "TOO_BUSY_DUAL"
    is_1x = mode == "CORE_1X"
    long_etf = vehicles["long_etf"]
    short_etf = vehicles["short_etf"]
    cash_etf = vehicles["cash_etf"]
    lev_str = f"{int(vehicles['leverage'])}x"
    mode_tag_en = (
        f"Dual Attack ({lev_str} {long_etf}/{short_etf})"
        if is_dual
        else (f"1x Core ({long_etf})" if is_1x else f"Long-Only Shield ({lev_str} {long_etf})")
    )
    mode_tag_zh = (
        f"双工激进 ({lev_str} {long_etf}/{short_etf})"
        if is_dual
        else (f"1倍稳健 ({long_etf})" if is_1x else f"长多护盾 ({lev_str} {long_etf})")
    )
    pts_to_250 = sma_250 - c
    pct_to_250 = ((sma_250 / c) - 1.0) * 100.0 if c > 0 else 0.0
    pts_to_50 = sma_50 - c
    pct_to_50 = ((sma_50 / c) - 1.0) * 100.0 if c > 0 else 0.0
    pts_to_20 = sma_20 - c

    target_long = float(scores.get("target_long_pct", 0.0))
    target_short = float(scores.get("target_short_pct", 0.0))
    target_cash = float(scores.get("target_cash_pct", 100.0))
    is_golden_cross = bool(sma_50 > sma_250)
    cross_state = str(features.get("trend_cross_state") or ("GOLDEN_INTACT" if (is_golden_cross and c > sma_250) else ("LATE_BULL_BREAKDOWN" if (is_golden_cross and sma_20 <= sma_250) else ("GOLDEN_SHAKEOUT" if is_golden_cross else "DEATH_CROSS"))))
    cross_short_en = (
        "Late-Bull Breakdown (50D>250D Lagging · 20D<250D)"
        if cross_state == "LATE_BULL_BREAKDOWN"
        else (
            "Golden Cross Converging (50D Falling)"
            if cross_state == "GOLDEN_CONVERGING"
            else ("Golden-Cross Shakeout (50D>250D)" if cross_state == "GOLDEN_SHAKEOUT" else ("Golden Cross" if is_golden_cross else "Death Cross"))
        )
    )
    cross_short_zh = (
        "牛末破位 (50日滞后金叉 · 20日<250日)"
        if cross_state == "LATE_BULL_BREAKDOWN"
        else (
            "金叉收口警戒 (50日下行)"
            if cross_state == "GOLDEN_CONVERGING"
            else ("金叉深蹲回踩" if cross_state == "GOLDEN_SHAKEOUT" else ("牛市金叉" if is_golden_cross else "死叉"))
        )
    )
    is_cash_shield_active = bool(target_long == 0.0 and target_short == 0.0)
    s3_profit_reached = bool(s3_state != "ACTIVE" and is_golden_cross and c <= sma_250 and d_roc_5 > 0.0 and rsi_10 >= 48.0)
    is_full_bull = bool(c > sma_250 and c > sma_50)
    s7_blocked_in_bear = bool(
        c <= sma_250 and c <= sma_50 and (is_golden_cross or ext_50 < -9.0 or d_roc_5 >= 0.0 or rsi_10 < 35.0 or rsi_5 < 28.0)
    )
    shorts_off_en = "1X CORE (SHORTS OFF)" if is_1x else "LONG-ONLY (SHORTS OFF)"
    shorts_off_zh = "1倍模式关闭做空" if is_1x else "长多护盾禁用做空"

    cards = [
        {
            "id": "S1",
            "code": "TF_LONG_CORE",
            "term_key": "SMA250_Trend",
            "name_en": "S1: Core 50D/250D Trend Long",
            "name_zh": "S1: 50日/250日核心趋势长线多头",
            "category": "TREND_LONG",
            "status": (
                "ACTIVE"
                if s1_state == "ACTIVE"
                else ("SHIELD_ACTIVE" if is_cash_shield_active else ("SHIELD_PARTIAL" if target_long > 0 else "TREND_OFF"))
            ),
            "tag_tone": "GREEN" if s1_state == "ACTIVE" else "SKY",
            "tag_label_en": (
                f"ACTIVE (+{int(s1_weight)}% {long_etf})"
                if s1_state == "ACTIVE"
                else (
                    f"SHIELD ON → {int(target_cash)}% {cash_etf}"
                    if is_cash_shield_active
                    else (f"RESERVE → {int(target_cash)}% {cash_etf}" if target_long > 0 else f"TREND OFF (0% {long_etf})")
                )
            ),
            "tag_label_zh": (
                f"顺势多头 (+{int(s1_weight)}% {long_etf})"
                if s1_state == "ACTIVE"
                else (
                    f"护盾生效 → {int(target_cash)}% {cash_etf}"
                    if is_cash_shield_active
                    else (f"预备队护航 → {int(target_cash)}% {cash_etf}" if target_long > 0 else f"趋势关闭 (0% {long_etf})")
                )
            ),
            "status_human_en": (
                "Green Light: Trend Engine Active"
                if s1_state == "ACTIVE"
                else (
                    f"Active Safety Shield: Parking 100% in {cash_etf} (Below 50D & 250D SMAs)"
                    if is_cash_shield_active
                    else f"Safety Off: Core Trend Standing Down (Holding {int(target_cash)}% {cash_etf} Shield)"
                )
            ),
            "status_human_zh": (
                "绿灯启动：顺势主引擎持仓中"
                if s1_state == "ACTIVE"
                else (
                    f"安全护盾生效：已避险转入 100% {cash_etf}（指数位于均线下方）"
                    if is_cash_shield_active
                    else f"防线收缩：主趋势待命，保留 {int(target_cash)}% {cash_etf} 避险护航"
                )
            ),
            "weight_pct": s1_weight,
            "potential_weight_pct": 70.0 if c > sma_250 else 30.0,
            "target_vehicle": long_etf if s1_state == "ACTIVE" else cash_etf,
            "mode_badge_en": mode_tag_en,
            "mode_badge_zh": mode_tag_zh,
            "effect_label": (
                f"+{int(s1_weight)}% {long_etf} (Max +70% {long_etf})"
                if s1_state == "ACTIVE"
                else (f"+{int(target_cash)}% {cash_etf} Shield Active (0% {long_etf})" if is_cash_shield_active else f"+0% {long_etf} (Max +70% {long_etf})")
            ),
            "telemetry": f"NDX ${c:,.0f} vs 50D ${sma_50:,.0f} & 250D ${sma_250:,.0f}",
            "next_trigger_en": (
                f"Active now (+{int(s1_weight)}% {long_etf}). Scales to +70% above 50D SMA (${sma_50:,.0f})."
                if s1_state == "ACTIVE"
                else f"Next Trigger: Close > 250D SMA (${sma_250:,.0f}, {pts_to_250:+,.0f} pts / {pct_to_250:+.2f}% away) for +30% {long_etf}, or > 50D SMA (${sma_50:,.0f}, {pct_to_50:+.2f}%) for +70% {long_etf}."
            ),
            "next_trigger_zh": (
                f"当前已激活 (+{int(s1_weight)}% {long_etf})；站上50日线 (${sma_50:,.0f}) 可升至 +70%。"
                if s1_state == "ACTIVE"
                else f"下一触发点：收盘站上 250日均线 (${sma_250:,.0f}，距今 {pts_to_250:+,.0f} 点 / {pct_to_250:+.2f}%) 即开启 +30% {long_etf}；站上 50日线 (${sma_50:,.0f}) 开启 +70% {long_etf}。"
            ),
            "rule_en": "Holds core long position (+30% above 250D SMA, +70% above both 250D & 50D SMAs).",
            "rule_zh": "当纳指100 (^NDX) 站上250日线配置 +30% 底仓，同时站上250日与50日均线时配置 +70% 核心多头。",
            "why_status_en": (
                f"Active (+{int(s1_weight)}% {long_etf}) because Nasdaq-100 (${c:,.0f}) is holding above trend support."
                if s1_state == "ACTIVE"
                else f"Safety Shield Enforced (0% {long_etf} -> {cash_etf}): Nasdaq-100 (${c:,.0f}) is still below both its 50D (${sma_50:,.0f}) and 250D (${sma_250:,.0f}) SMAs."
            ),
            "why_status_zh": (
                f"已触发 (+{int(s1_weight)}% {long_etf})：纳指100 (${c:,.0f}) 位于核心趋势均线上方。"
                if s1_state == "ACTIVE"
                else f"安全护盾已启动 (0% {long_etf} -> 转入 {cash_etf})：纳指100 (${c:,.0f}) 仍低于 50日 (${sma_50:,.0f}) 与 250日 (${sma_250:,.0f}) 均线，稳健防守。"
            ),
            "analogy_en": "Sailing with the wind at your back: hoist full sails only when the ocean current flows forward; anchor in harbor (SGOV) below the moving averages.",
            "analogy_zh": "顺风扬帆、逆风收帆：大潮向上时张开主帆，低于主要均线时主动在避风港 (SGOV/CBIL) 生息。",
        },
        {
            "id": "S2",
            "code": "MOM_LONG_ACCEL",
            "term_key": "Velocity_ROC",
            "name_en": "S2: Momentum Velocity Amplifier",
            "name_zh": "S2: 动量加速主升浪放大器",
            "category": "MOMENTUM_LONG",
            "status": "ACTIVE" if s2_state == "ACTIVE" else "WAITING",
            "tag_tone": "GREEN" if s2_state == "ACTIVE" else "MUTED",
            "tag_label_en": f"ACTIVE (+{int(s2_weight)}% {long_etf})" if s2_state == "ACTIVE" else "WAITING (>50D & SPEED)",
            "tag_label_zh": f"涡轮加速 (+{int(s2_weight)}% {long_etf})" if s2_state == "ACTIVE" else "等待站上50日线加速",
            "status_human_en": "Green Light: Turbo Boost Active" if s2_state == "ACTIVE" else "Waiting (Needs 50D Reclaim & +1.5% Speed)",
            "status_human_zh": "绿灯开启：动量涡轮加速中" if s2_state == "ACTIVE" else "等待确认（需站上50日线且10日动量 >= +1.5%）",
            "weight_pct": s2_weight,
            "potential_weight_pct": 30.0,
            "target_vehicle": long_etf,
            "mode_badge_en": mode_tag_en,
            "mode_badge_zh": mode_tag_zh,
            "effect_label": f"+{int(s2_weight)}% {long_etf} (Turbo +30% {long_etf})",
            "telemetry": f"ROC(10): {roc_10:+.2f}% | dROC(5): {d_roc_5:+.2f}%",
            "next_trigger_en": (
                f"Active now (+{int(s2_weight)}% {long_etf})."
                if s2_state == "ACTIVE"
                else f"Next Trigger: Close > 50D SMA (${sma_50:,.0f}, {pts_to_50:+,.0f} pts away) & 20D SMA (${sma_20:,.0f}) with 10D ROC >= +1.5% (now {roc_10:+.2f}%) for +30% {long_etf}."
            ),
            "next_trigger_zh": (
                f"当前已激活 (+{int(s2_weight)}% {long_etf})。"
                if s2_state == "ACTIVE"
                else f"下一触发点：收盘站上 50日线 (${sma_50:,.0f}) 与 20日线 (${sma_20:,.0f}) 且 10日动量 >= +1.5%（当前 {roc_10:+.2f}%）时加仓 +30% {long_etf}。"
            ),
            "rule_en": "Adds +30% turbo (scaling S1 70% -> 100%) when price is above 50D & 20D SMAs with 10-day momentum >= +1.5%.",
            "rule_zh": "当指数站上50日与20日线且10日动量 >= +1.5% 时，额外增加 +30% 涡轮仓位（与S1合计达 100%）。",
            "why_status_en": (
                f"Active (+{int(s2_weight)}% {long_etf}): 10-day speed is positive ({roc_10:+.2f}%) and pushing forward."
                if s2_state == "ACTIVE"
                else f"Waiting (0% {long_etf}): 10-day momentum is {roc_10:+.2f}% (needs positive upside speed >= +1.5% above 50D SMA)."
            ),
            "why_status_zh": (
                f"已触发 (+{int(s2_weight)}% {long_etf})：10日涨速 {roc_10:+.2f}% 保持强劲向上。"
                if s2_state == "ACTIVE"
                else f"等待触发 (0% {long_etf})：10日动量为 {roc_10:+.2f}%，尚未满足站上50日线且稳定加速的条件。"
            ),
            "analogy_en": "Highway turbo boost: press the gas to 100% only after merging cleanly onto a fast, clear highway.",
            "analogy_zh": "高速涡轮增压：只有在车流顺畅的高速路上，才踩满油门到 100%。",
        },
        {
            "id": "S3",
            "code": "MR_LONG_UPTREND_DIP",
            "term_key": "Wilder_RSI",
            "name_en": "S3: Bull-Market Pullback & Golden-Cross Shakeout Buyer",
            "name_zh": "S3: 牛市回调与金叉深蹲企稳低吸",
            "category": "MEAN_REVERSION_LONG",
            "status": (
                "ACTIVE"
                if s3_state == "ACTIVE"
                else (
                    "BLOCKED_BREAKDOWN"
                    if s3_breakdown_blocked
                    else ("PROFIT_LOCKED" if s3_profit_reached else ("NOT_NEEDED" if is_full_bull else "WAITING"))
                )
            ),
            "tag_tone": "GREEN" if s3_state == "ACTIVE" else ("AMBER" if s3_breakdown_blocked else ("SKY" if s3_profit_reached else "MUTED")),
            "tag_label_en": (
                f"ACTIVE (+{int(s3_weight)}% {long_etf})"
                if s3_state == "ACTIVE"
                else (
                    "BLOCKED (LATE-BULL BREAKDOWN)"
                    if s3_breakdown_blocked
                    else (
                        f"PROFIT LOCKED → {cash_etf}"
                        if s3_profit_reached
                        else ("BULL TREND (NO DIP)" if is_full_bull else "WAITING FOR DIP/TURN")
                    )
                )
            ),
            "tag_label_zh": (
                f"低吸反弹 (+{int(s3_weight)}% {long_etf})"
                if s3_state == "ACTIVE"
                else (
                    "已拦截 (牛末滞后破位)"
                    if s3_breakdown_blocked
                    else (
                        f"已止盈转 {cash_etf}"
                        if s3_profit_reached
                        else ("主升浪无需抄底" if is_full_bull else "等待超卖回踩拐点")
                    )
                )
            ),
            "status_human_en": (
                "Active: Buying Bull Dip / Golden-Cross Rebound"
                if s3_state == "ACTIVE"
                else (
                    f"Blocked: Late-Bull Lagging Breakdown (Shielded in {cash_etf})"
                    if s3_breakdown_blocked
                    else (
                        f"Profit-Target Reached -> Banked Into {cash_etf} (RSI_10 >= 48 Ceiling)"
                        if s3_profit_reached
                        else ("Not Needed (Full Bull Uptrend Already Active)" if is_full_bull else "Waiting for Oversold Dip or Rebound Turn")
                    )
                )
            ),
            "status_human_zh": (
                "已触发：牛市回调 / 金叉深蹲企稳低吸"
                if s3_state == "ACTIVE"
                else (
                    f"已熔断拦截：50日滞后金叉且跌破250日结构（保持 {cash_etf} 防守）"
                    if s3_breakdown_blocked
                    else (
                        f"反弹止盈达成 → 已落袋转入 {cash_etf}（RSI_10 达 48 上限）"
                        if s3_profit_reached
                        else ("当前主升浪已开启（无需回调低吸）" if is_full_bull else "等待回踩超卖或动能转正")
                    )
                )
            ),
            "weight_pct": s3_weight,
            "potential_weight_pct": 40.0,
            "target_vehicle": long_etf if s3_state == "ACTIVE" else cash_etf,
            "mode_badge_en": mode_tag_en,
            "mode_badge_zh": mode_tag_zh,
            "effect_label": (
                f"+{int(s3_weight)}% {long_etf} (Rebound +40% {long_etf})"
                if s3_state == "ACTIVE"
                else (f"Banked -> 100% {cash_etf} (Was +40% {long_etf})" if s3_profit_reached else f"+0% {long_etf} (Rebound +40% {long_etf})")
            ),
            "telemetry": f"Trend Cross: {cross_short_en} | Ext(50D): {ext_50:+.2f}% | RSI(10): {rsi_10:.1f} | dROC(5): {d_roc_5:+.2f}%",
            "next_trigger_en": (
                f"Active now (+{int(s3_weight)}% {long_etf}) until RSI(10) reaches 48.0 (currently {rsi_10:.1f})."
                if s3_state == "ACTIVE"
                else f"Next Trigger: Re-activates +40% {long_etf} if RSI(10) cools below 48.0 (now {rsi_10:.1f}) while 50D > 250D & dROC_5 > 0, or +30% on a dip above 250D SMA."
            ),
            "next_trigger_zh": (
                f"当前已激活 (+{int(s3_weight)}% {long_etf})，持有至 RSI(10) 达 48.0 止盈线（当前 {rsi_10:.1f}）。"
                if s3_state == "ACTIVE"
                else f"下一触发点：若金叉结构下回踩使 RSI(10) 回落至 < 48.0（当前 {rsi_10:.1f}）且 dROC_5 > 0，将重新开启 +40% {long_etf} 低吸。"
            ),
            "rule_en": "Buys oversold pullbacks (>250D SMA, +30%) or Golden-Cross 250D shakeout rebounds (50D > 250D, dROC_5 > 0, and RSI_10 < 45 or Ext_50 <= -6% with RSI_10 < 48, +40%).",
            "rule_zh": "在250日线上方超卖低吸 (+30%)，或在牛市金叉 (50日>250日线) 假摔跌破250日线且5日动量转正 (dROC_5 > 0，RSI_10 < 45 或偏离50日线 <= -6% 且 RSI_10 < 48) 时右侧回补 (+40%)。",
            "why_status_en": (
                f"Active (+{int(s3_weight)}% {long_etf}): Macro Golden Cross (50D ${sma_50:,.0f} > 250D ${sma_250:,.0f}) is intact, index is discounted {ext_50:+.2f}% vs 50D SMA (RSI_10 {rsi_10:.1f}), and 5-day velocity turned positive ({d_roc_5:+.2f}%)."
                if s3_state == "ACTIVE"
                else (
                    f"Blocked (0% {long_etf}): Although 50D SMA (${sma_50:,.0f}) > 250D SMA (${sma_250:,.0f}), 20D SMA (${sma_20:,.0f}) <= 250D SMA or negative 50D slope flags Late-Bull Breakdown — Shielded in {cash_etf}."
                    if s3_breakdown_blocked
                    else (
                        f"Profit-Target Reached -> Banked to {cash_etf} (0% {long_etf}): Recent +40% {long_etf} rebound pushed RSI(10) to {rsi_10:.1f} (>= 48.0 ceiling) right beneath 20D (${sma_20:,.0f}) & 250D (${sma_250:,.0f}) resistance. Waiting for Close > 250D SMA (${sma_250:,.0f}) or RSI(10) < 48."
                        if s3_profit_reached
                        else f"Waiting (0% {long_etf}): Requires either Index > 250D SMA (${sma_250:,.0f}) on an oversold dip, or a Golden-Cross (50D > 250D) rebound with dROC_5 > 0 (currently {d_roc_5:+.2f}%)."
                    )
                )
            ),
            "why_status_zh": (
                f"已触发 (+{int(s3_weight)}% {long_etf})：宏观牛市金叉 (50日 ${sma_50:,.0f} > 250日 ${sma_250:,.0f}) 完好，距50日线仍深跌打折 ({ext_50:+.2f}%, RSI_10 {rsi_10:.1f})，且 5日加速度已强势转正 ({d_roc_5:+.2f}%)，顺势右侧回补 +40%。"
                if s3_state == "ACTIVE"
                else (
                    f"已熔断拦截 (0% {long_etf})：虽 50日线 (${sma_50:,.0f}) > 250日线 (${sma_250:,.0f})，但 20日线 (${sma_20:,.0f}) <= 250日线或 50日均线拐头向下（牛末破位），护盾禁止逆势抄底并保持 {cash_etf}。"
                    if s3_breakdown_blocked
                    else (
                        f"已达止盈线并锁利转入 {cash_etf} (0% {long_etf})：近期 +40% {long_etf} 反弹将 RSI(10) 推升至 {rsi_10:.1f}（>= 48.0 止盈上限）并紧贴 20日 (${sma_20:,.0f}) 与 250日 (${sma_250:,.0f}) 压力位。等待站上 250日线 (${sma_250:,.0f}) 或回踩 RSI(10) < 48。"
                        if s3_profit_reached
                        else f"等待条件 (0% {long_etf})：需处于250日线上方超卖回调，或在金叉结构下出现 5日动量转正 (当前 dROC_5 {d_roc_5:+.2f}%)。"
                    )
                )
            ),
            "analogy_en": "Black Friday sale in a great neighborhood: buy the discounted rebound while RSI(10) < 48, and bank profits into cash once it hits overhead resistance.",
            "analogy_zh": "好地段的黄金深蹲：在 RSI(10) < 48 时低吸吃下反弹主段，冲到均线天花板 (RSI >= 48) 时先落袋进国债。",
        },
        {
            "id": "S4",
            "code": "MR_LONG_PIVOT_AND_FLUSH",
            "term_key": "Bollinger_Z",
            "name_en": "S4: 20D/10D-EMA Rebound Bridge & Panic V-Bounce",
            "name_zh": "S4: 20日/10日均线右侧过渡桥与恐慌 V 型反弹",
            "category": "MEAN_REVERSION_LONG",
            "status": (
                "ACTIVE"
                if s4_state == "ACTIVE"
                else ("VOL_BLOCKED" if s4_vol_blocked else ("NOT_NEEDED" if is_full_bull else "WAITING"))
            ),
            "tag_tone": (
                "GREEN"
                if s4_state == "ACTIVE"
                else ("AMBER" if s4_vol_blocked else "MUTED")
            ),
            "tag_label_en": (
                f"BRIDGE ON → {int(s4_weight)}% {long_etf}"
                if s4_bridge_tier is not None
                else (
                    f"ACTIVE (+{int(s4_weight)}% {long_etf})"
                    if s4_state == "ACTIVE"
                    else (
                        "VOL BLOCK (>52% RVol)"
                        if s4_vol_blocked
                        else ("ABOVE ALL SMAS" if is_full_bull else "NEEDS 10D/20D BRIDGE OR PANIC")
                    )
                )
            ),
            "tag_label_zh": (
                f"{'右侧过渡' if s4_bridge_tier == 'GC_20D_RECLAIM' else '动量续航'} → {int(s4_weight)}% {long_etf}"
                if s4_bridge_tier is not None
                else (
                    f"拐点/抄底 (+{int(s4_weight)}% {long_etf})"
                    if s4_state == "ACTIVE"
                    else (
                        "高波动拦截 (>52%)"
                        if s4_vol_blocked
                        else ("均线上方无需触发" if is_full_bull else "待10日/20日右侧桥或恐慌极值")
                    )
                )
            ),
            "status_human_en": (
                f"Active: Golden-Cross Vol-Gated Bridge ({int(s4_weight)}% {long_etf}, RVol {rvol_10:.1f}%)"
                if s4_bridge_tier is not None
                else (
                    "Active: Capitulation / Pivot Bounce Open"
                    if s4_state == "ACTIVE"
                    else (
                        f"Blocked by Vol Gate: RVol_10 {rvol_10:.1f}% > 52.0% Ceiling (100% {cash_etf})"
                        if s4_vol_blocked
                        else "Waiting (Needs Golden-Cross 10D/20D Bridge with RVol<=52%, 250D+20D Reclaim, or RSI_5 < 18 Panic)"
                    )
                )
            ),
            "status_human_zh": (
                f"已激活：金叉低波右侧过渡桥 ({int(s4_weight)}% {long_etf}，RVol {rvol_10:.1f}%)"
                if s4_bridge_tier is not None
                else (
                    "已触发：极值恐慌抄底 / 右侧拐点开启"
                    if s4_state == "ACTIVE"
                    else (
                        f"高波动门禁拦截：RVol_10 {rvol_10:.1f}% > 52.0% 上限（保持 100% {cash_etf}）"
                        if s4_vol_blocked
                        else "等待触发（静待金叉低波 10D/20D 过渡、站上250+20日线或极端恐慌日）"
                    )
                )
            ),
            "weight_pct": s4_weight,
            "potential_weight_pct": 40.0 if c > sma_20 else (30.0 if c > ema_10 else 50.0),
            "target_vehicle": long_etf,
            "mode_badge_en": mode_tag_en,
            "mode_badge_zh": mode_tag_zh,
            "effect_label": f"+{int(s4_weight)}% {long_etf} (Bridge +30%/+40% | Flush +50% {long_etf})",
            "telemetry": f"10D EMA: ${ema_10:,.0f} | 20D SMA: ${sma_20:,.0f} ({pts_to_20:+,.0f} pts) | RVol_10: {rvol_10:.1f}% | RSI_5: {rsi_5:.1f}",
            "next_trigger_en": (
                f"Active now (+{int(s4_weight)}% {long_etf}, RVol_10 {rvol_10:.1f}%)."
                if s4_state == "ACTIVE"
                else (
                    f"Blocked by Vol Gate: Price/momentum met bridge criteria, but RVol_10 ({rvol_10:.1f}%) exceeds the 52.0% guardrail; unlocks once RVol_10 <= 52.0% or Close > 250D SMA (${sma_250:,.0f})."
                    if s4_vol_blocked
                    else f"Next Trigger: Golden Cross + Close > 10D EMA (${ema_10:,.0f}) or 20D SMA (${sma_20:,.0f}) with RVol_10 <= 52% (+30%/+40% {long_etf}), Close > 250D+20D (+30%), or RSI(5) < 18 panic (+50%)."
                )
            ),
            "next_trigger_zh": (
                f"当前已激活 (+{int(s4_weight)}% {long_etf}，RVol_10 {rvol_10:.1f}%)。"
                if s4_state == "ACTIVE"
                else (
                    f"高波动拦截：价格与动量已达标，但 10日实现波动率 ({rvol_10:.1f}%) 超过 52.0% 防暴跌红线；待波动率降至 52% 以下或收复 250日线 (${sma_250:,.0f}) 自动解锁。"
                    if s4_vol_blocked
                    else f"下一触发点：金叉结构下站上 10日EMA (${ema_10:,.0f}) 或 20日线 (${sma_20:,.0f}) 且 RVol_10 <= 52% (+30%/+40%)，或站上 250+20日线 (+30%)，或 RSI(5) < 18 极度恐慌抄底 (+50%)。"
                )
            ),
            "rule_en": "Adds +30%/+40% in Golden-Cross pullbacks when Close > 10D EMA or 20D SMA with RVol_10 <= 52%, +30% above 250D+20D SMAs, or +50% on extreme panic (RSI_5 < 18).",
            "rule_zh": "金叉回调阶段若波动率受控 (RVol_10 <= 52%) 且站上 10日EMA (+30%) 或 20日线 (+40%) 自动开启右侧过渡桥；站稳 250+20日线 (+30%)；极端恐慌 (RSI_5 < 18) 当日抄底 +50%。",
            "why_status_en": (
                f"Active (+{int(s4_weight)}% {long_etf}): Golden Cross + Close > {'20D SMA' if s4_bridge_tier == 'GC_20D_RECLAIM' else '10D EMA'} + ROC_5 {roc_5:+.2f}% + dROC_5 {d_roc_5:+.2f}% with RVol_10 {rvol_10:.1f}% <= 52.0%."
                if s4_bridge_tier is not None
                else (
                    f"Active (+{int(s4_weight)}% {long_etf}): Extreme panic capitulation or 20D pivot reclaim triggered (RSI_5 {rsi_5:.1f}, Z_BB {z_bb_20:+.2f}σ)."
                    if s4_state == "ACTIVE"
                    else (
                        f"VOL BLOCK (0% {long_etf}): Bridge trend/velocity met, but RVol_10 ({rvol_10:.1f}% > 52.0%) flagged crash-whipsaw risk — keeping capital in 100% {cash_etf}."
                        if s4_vol_blocked
                        else f"Waiting (0% {long_etf}): Needs Golden-Cross 10D/20D bridge (RVol_10 <= 52%, now {rvol_10:.1f}%), Close > 250D+20D SMAs, or RSI_5 < 18.0 (now {rsi_5:.1f})."
                    )
                )
            ),
            "why_status_zh": (
                f"已激活 (+{int(s4_weight)}% {long_etf})：满足金叉结构、收盘站上 {'20日均线' if s4_bridge_tier == 'GC_20D_RECLAIM' else '10日EMA'}、ROC_5 {roc_5:+.2f}%、dROC_5 {d_roc_5:+.2f}%，且 RVol_10 ({rvol_10:.1f}%) <= 52.0%。"
                if s4_bridge_tier is not None
                else (
                    f"已触发 (+{int(s4_weight)}% {long_etf})：满足极端恐慌抛售抄底或20日线收复条件 (RSI_5 {rsi_5:.1f}, Z_BB {z_bb_20:+.2f}σ)。"
                    if s4_state == "ACTIVE"
                    else (
                        f"高波动门禁拦截 (0% {long_etf})：均线与动量已转强，但 10日波动率 {rvol_10:.1f}% 超过 52.0% 红线，继续维持 100% {cash_etf} 避险。"
                        if s4_vol_blocked
                        else f"等待触发 (0% {long_etf})：需满足金叉低波 10D/20D 过渡 (当前 RVol_10 {rvol_10:.1f}%)、站上250+20日线或 RSI_5 < 18.0（当前 {rsi_5:.1f}）。"
                    )
                )
            ),
            "analogy_en": "Bridge between calm waves: ride +30%–40% once choppy volatility cools (RVol <= 52%) and price climbs back over the 10D/20D rail, rather than waiting all the way to the 250D pier.",
            "analogy_zh": "风浪收敛后的右侧栈桥：一旦 10日波动率回落至 52% 以内且重新站上 10日/20日短轨，先平滑接回 30%–40% 仓位吃反弹主段，无需傻等到 250日线才追。",
        },
        {
            "id": "S5",
            "code": "MR_OVEREXT_DECEL_TRIM",
            "term_key": "MA_Extension",
            "name_en": "S5: Overextension Velocity Decel Trimmer",
            "name_zh": "S5: 超涨速率衰减自动降仓锁利器",
            "category": "VELOCITY_TRIM_SHIELD",
            "status": "ACTIVE_TRIM" if s5_state == "ACTIVE_TRIM" else "CLEAR",
            "tag_tone": "AMBER" if s5_state == "ACTIVE_TRIM" else "MUTED",
            "tag_label_en": f"TRIMMING → {int(target_cash)}% {cash_etf}" if s5_state == "ACTIVE_TRIM" else "NO OVERHEAT (CLEAR)",
            "tag_label_zh": f"超涨降仓 → {int(target_cash)}% {cash_etf}" if s5_state == "ACTIVE_TRIM" else "未过热（无需止盈）",
            "status_human_en": f"Alert Active: Locking Profit ({s5_effect})" if s5_state == "ACTIVE_TRIM" else "Clear (Market Is Not Overstretched Above 50D SMA)",
            "status_human_zh": f"已触发止盈：自动减仓锁利 ({s5_effect})" if s5_state == "ACTIVE_TRIM" else "安全绿区（当前未超涨偏离 50日线）",
            "weight_pct": s5_cap_pct if s5_cap_pct is not None else 0.0,
            "potential_weight_pct": 30.0,
            "target_vehicle": cash_etf,
            "mode_badge_en": mode_tag_en,
            "mode_badge_zh": mode_tag_zh,
            "effect_label": s5_effect,
            "telemetry": f"Ext(50D): {ext_50:+.2f}% | Ext(250D): {ext_250:+.2f}% | dROC(5): {d_roc_5:+.2f}%",
            "next_trigger_en": f"Next Trigger: Fires only when ^NDX sprints > +10% above 50D SMA (${sma_50 * 1.10:,.0f}) with negative 5D acceleration (currently Ext_50 is {ext_50:+.2f}%).",
            "next_trigger_zh": f"下一触发点：仅当指数暴涨超 50日线 +10% 以上（约 ${sma_50 * 1.10:,.0f}）且 5日动量减速转负时触发自动锁利（当前偏离 {ext_50:+.2f}%）。",
            "rule_en": "Velocity deceleration rule: when stretched >10% above 50D SMA and 5D velocity slows down, trims growth ETF to 30% and parks 70% in T-Bills.",
            "rule_zh": "趋势减速锁利规则：当偏离50日线超 +10% 且 5日动量减速转负时，自动将进攻仓位降至 30%，70% 转入国债锁利。",
            "why_status_en": (
                f"Active Trim: Index stretched {ext_50:+.1f}% above 50D SMA while velocity slowed ({d_roc_5:+.2f}%), capping risk to lock gains."
                if s5_state == "ACTIVE_TRIM"
                else f"No Trim Needed: Index is {ext_50:+.2f}% vs 50D SMA (S5 only trims when overheated > +10% above 50D SMA and decelerating)."
            ),
            "why_status_zh": (
                f"已触发降仓：指数偏离 50日线达 {ext_50:+.1f}% 且速度放缓 ({d_roc_5:+.2f}%)，自动兑现部分利润进国债。"
                if s5_state == "ACTIVE_TRIM"
                else f"当前无需触发：指数距 50日均线仅 {ext_50:+.2f}%（S5 仅在超涨 > +10% 且开始减速时自动减仓锁利）。"
            ),
            "analogy_en": "Taking chips off the table when a hot streak starts cooling down, before giving gains back.",
            "analogy_zh": "连胜滚大之后见好就收：当冲刺速度明显放缓时，提前把七成筹码换回保险箱。",
        },
        {
            "id": "S6",
            "code": "MR_BEAR_RALLY_SHORT",
            "term_key": "SQQQ_ETF",
            "name_en": "S6: Bear-Rally Exhaustion Short (Dual Mode)",
            "name_zh": "S6: 熊市超买反抽衰竭做空 (双工模式)",
            "category": "MEAN_REVERSION_SHORT",
            "status": (
                "ACTIVE"
                if (is_dual and s6_weight > 0)
                else (("GUARDRAIL_BLOCKED" if is_golden_cross else "WAITING") if is_dual else "DISABLED_IN_LONG_ONLY")
            ),
            "tag_tone": (
                "ROSE"
                if (is_dual and s6_weight > 0)
                else ("AMBER" if (is_dual and is_golden_cross) or (not is_dual) else "MUTED")
            ),
            "tag_label_en": (
                f"SHORTING (+{int(s6_weight)}% {short_etf})"
                if (is_dual and s6_weight > 0)
                else (
                    f"BLOCKED (0% {short_etf} SAFE)"
                    if (is_dual and is_golden_cross)
                    else ("WAITING (NO BEAR RALLY)" if is_dual else shorts_off_en)
                )
            ),
            "tag_label_zh": (
                f"做空中 (+{int(s6_weight)}% {short_etf})"
                if (is_dual and s6_weight > 0)
                else (
                    f"金叉拦截 (0% {short_etf})"
                    if (is_dual and is_golden_cross)
                    else ("待熊市超买反抽" if is_dual else shorts_off_zh)
                )
            ),
            "status_human_en": (
                f"Active Short: Fading Weak Bear Bounce (+40% {short_etf})"
                if (is_dual and s6_weight > 0)
                else (
                    "Blocked by Golden Cross (No Shorting Against 50D > 250D)"
                    if (is_dual and is_golden_cross)
                    else ("Waiting: Death Cross Rally Not Overbought" if is_dual else f"Disabled in {mode_tag_en} (Click to Switch to Dual)")
                )
            ),
            "status_human_zh": (
                f"双工做空启动：逢高做空衰竭反弹 (+40% {short_etf})"
                if (is_dual and s6_weight > 0)
                else (
                    "宏观金叉拦截做空：50日 > 250日均线时不反向做空"
                    if (is_dual and is_golden_cross)
                    else ("待命中：死叉结构下暂无反抽超买衰竭" if is_dual else f"当前 {mode_tag_zh} 已关闭做空（点击可切换双工模式）")
                )
            ),
            "weight_pct": s6_weight if is_dual else 0.0,
            "potential_weight_pct": 40.0,
            "target_vehicle": short_etf if is_dual else cash_etf,
            "mode_badge_en": mode_tag_en,
            "mode_badge_zh": mode_tag_zh,
            "would_allocate_short_pct": s6_weight,
            "effect_label": (
                f"+{int(s6_weight)}% {short_etf} (Max +40% {short_etf})"
                if is_dual
                else f"0% Short in {mode_tag_en} (Dual Mode Today: +{int(s6_weight)}% {short_etf})"
            ),
            "telemetry": f"Trend Cross: {cross_short_en} | RSI(5): {rsi_5:.1f} | dROC(5): {d_roc_5:+.2f}%",
            "next_trigger_en": f"Next Trigger: Requires Death Cross (50D <= 250D), Close >= 20D SMA (${sma_20:,.0f}), RSI(5) > 65 (now {rsi_5:.1f}), and dROC_5 < 0 in Dual Mode.",
            "next_trigger_zh": f"下一触发点：需在双工模式下出现死叉 (50日<=250日线)、反抽站上20日线 (${sma_20:,.0f}) 且 RSI(5) > 65（当前 {rsi_5:.1f}）并减速。",
            "rule_en": "Shorts exhausted bear-market relief rallies (+40% inverse ETF) below falling 250D & 50D SMAs during a confirmed Death Cross.",
            "rule_zh": "在死叉确认的250日与50日均线下方，当熊市反弹出现 RSI(5) > 65 且减速时配置 +40% 反向 ETF。",
            "why_status_en": (
                f"Shorting exhausted bounce above 20D SMA (RSI_5 {rsi_5:.1f} > 65) while primary trend remains down."
                if (is_dual and s6_weight > 0)
                else f"Blocked (0% Short): Requires Death Cross (50D <= 250D) and NDX >= 20D SMA (${sma_20:,.0f}) with RSI_5 > 65 (currently {cross_short_en} & RSI_5 {rsi_5:.1f})."
            ),
            "why_status_zh": (
                f"熊市弱反弹触及短期超买衰竭 (RSI_5 {rsi_5:.1f} > 65)，配置反向 ETF 博弈回落。"
                if (is_dual and s6_weight > 0)
                else f"未开启做空 (0%)：需处于死叉结构 (50日<=250日线) 且反抽站上20日线 (${sma_20:,.0f}) 同时 RSI_5 > 65（当前处于 {cross_short_zh} 且 RSI_5 {rsi_5:.1f}）。"
            ),
            "analogy_en": "Profiting when a weak dead-cat bounce runs out of breath under a heavy ceiling.",
            "analogy_zh": "熊市天花板下的“假动作”：等弱势反抽喘不过气时反向做空。",
        },
        {
            "id": "S7",
            "code": "MOM_BEAR_BREAKDOWN_SHORT",
            "term_key": "SQQQ_ETF",
            "name_en": "S7: Bear Breakdown Velocity Short (Dual Mode)",
            "name_zh": "S7: 熊市破位加速顺势做空 (双工模式)",
            "category": "MOMENTUM_SHORT",
            "status": (
                "ACTIVE"
                if (is_dual and s7_weight > 0)
                else (("GUARDRAIL_BLOCKED" if s7_blocked_in_bear else "WAITING") if is_dual else "DISABLED_IN_LONG_ONLY")
            ),
            "tag_tone": (
                "ROSE"
                if (is_dual and s7_weight > 0)
                else ("AMBER" if (is_dual and s7_blocked_in_bear) or (not is_dual) else "MUTED")
            ),
            "tag_label_en": (
                f"SHORTING (+{int(s7_weight)}% {short_etf})"
                if (is_dual and s7_weight > 0)
                else (
                    f"SAFE BLOCK → 0% {short_etf}"
                    if (is_dual and s7_blocked_in_bear)
                    else ("BULL TREND (NO SHORT)" if is_dual else shorts_off_en)
                )
            ),
            "tag_label_zh": (
                f"顺势做空 (+{int(s7_weight)}% {short_etf})"
                if (is_dual and s7_weight > 0)
                else (
                    f"防轧空拦截 → 0% {short_etf}"
                    if (is_dual and s7_blocked_in_bear)
                    else ("牛市均线上不做空" if is_dual else shorts_off_zh)
                )
            ),
            "status_human_en": (
                f"Active Bear Short: Riding Downtrend (+{int(s7_weight)}% {short_etf})"
                if (is_dual and s7_weight > 0)
                else (
                    f"Anti-Squeeze Guardrail Blocked {short_etf} -> Protecting in {cash_etf}"
                    if (is_dual and s7_blocked_in_bear)
                    else ("Bull Trend Active (Shorting Not Needed)" if is_dual else f"Disabled in {mode_tag_en} (Click to Switch to Dual)")
                )
            ),
            "status_human_zh": (
                f"双工引擎做空启动：顺势持有 +{int(s7_weight)}% {short_etf}"
                if (is_dual and s7_weight > 0)
                else (
                    f"防轧空护栏已拦截 {short_etf} -> 资金转入 {cash_etf} 避险"
                    if (is_dual and s7_blocked_in_bear)
                    else ("牛市格局无需做空" if is_dual else f"当前 {mode_tag_zh} 已关闭做空（点击可切换双工模式）")
                )
            ),
            "weight_pct": s7_weight if is_dual else 0.0,
            "potential_weight_pct": 50.0,
            "target_vehicle": short_etf if is_dual else cash_etf,
            "mode_badge_en": mode_tag_en,
            "mode_badge_zh": mode_tag_zh,
            "would_allocate_short_pct": s7_weight,
            "effect_label": (
                f"+{int(s7_weight)}% {short_etf} (Max +50% {short_etf})"
                if is_dual
                else f"0% Short in {mode_tag_en} (Dual Mode Today: +{int(s7_weight)}% {short_etf})"
            ),
            "telemetry": f"Trend Cross: {cross_short_en} | Ext(50D): {ext_50:+.2f}% | dROC(5): {d_roc_5:+.2f}%",
            "next_trigger_en": f"Next Trigger: Requires Death Cross (50D <= 250D; currently {cross_short_en}, 50D ${sma_50:,.0f} {'>' if is_golden_cross else '<='} 250D ${sma_250:,.0f}), Close < 20D SMA, dROC_5 < 0 (now {d_roc_5:+.2f}%), and RSI(10) >= 35.",
            "next_trigger_zh": f"下一触发点：需在双工模式下出现宏观死叉（当前 {cross_short_zh}，50日 ${sma_50:,.0f} {'>' if is_golden_cross else '<='} 250日 ${sma_250:,.0f}）、跌破20日线、dROC_5 < 0（当前 {d_roc_5:+.2f}%）且 RSI(10) >= 35。",
            "rule_en": "Allocates 30%–50% inverse ETF only in confirmed Death Cross bear breakdowns (50D <= 250D, dROC_5 < 0, Ext_50 >= -9%, RSI_10 >= 35).",
            "rule_zh": "仅在死叉确认的熊市加速下破 (50日<=250日线、dROC_5 < 0、偏离50日线 >= -9%、RSI_10 >= 35) 时配置 30%–50% 反向 ETF；牛市金叉深蹲或动量转正时严禁做空。",
            "why_status_en": (
                f"Death Cross downtrend confirmed (50D <= 250D, Ext_50 {ext_50:+.2f}% >= -9%, dROC_5 {d_roc_5:+.2f}% < 0, RSI_10 {rsi_10:.1f} >= 35)."
                if s7_weight > 0
                else (
                    f"Anti-squeeze guardrail blocked {short_etf} (0%): {cross_short_en} (50D ${sma_50:,.0f} {'>' if sma_50 > sma_250 else '<='} 250D ${sma_250:,.0f}), Ext_50 {ext_50:+.2f}%, dROC_5 {d_roc_5:+.2f}%, RSI_10 {rsi_10:.1f} — shorts unlock only on confirmed Death Cross (50D <= 250D) with anti-squeeze floors clear."
                    if (c <= sma_250 and c <= sma_50 and (sma_50 > sma_250 or ext_50 < -9.0 or d_roc_5 >= 0.0 or rsi_10 < 35.0))
                    else "Standby: Needs confirmed Death Cross bear breakdown below 20D/50D/250D SMAs with negative acceleration."
                )
            ),
            "why_status_zh": (
                f"死叉加速跌势确认（50日<=250日线，距50日线 {ext_50:+.2f}% >= -9%，5日加速度 {d_roc_5:+.2f}% < 0，RSI_10 {rsi_10:.1f} >= 35），适度配置 {int(s7_weight)}% 反向仓位。"
                if s7_weight > 0
                else (
                    f"防轧空护栏已拦截 {short_etf} (0%)：当前处于 {cross_short_zh}（50日 ${sma_50:,.0f} {'>' if sma_50 > sma_250 else '<='} 250日 ${sma_250:,.0f}，Ext_50 {ext_50:+.2f}%，dROC_5 {d_roc_5:+.2f}%，RSI_10 {rsi_10:.1f}），仅在确认死叉 (50日<=250日) 且未过度超卖时才允许做空。"
                    if (c <= sma_250 and c <= sma_50 and (sma_50 > sma_250 or ext_50 < -9.0 or d_roc_5 >= 0.0 or rsi_10 < 35.0))
                    else "待命中：仅在死叉确认且跌破20/50/250日所有均线并加速下行时开启。"
                )
            ),
            "analogy_en": "Wearing spiked boots on an icy slope, with an automatic brake if the macro trend is still a Golden Cross or RSI < 35.",
            "analogy_zh": "在结冰下坡路换上冰爪借势下行，但只要宏观金叉未破或动量向上就立即锁死刹车防轧空。",
        },
    ]
    sequence_meta = {
        "S1": (1, 1, "Stage 1 · Primary Core", "第1步 · 趋势底座"),
        "S2": (1, 2, "Stage 1 · Momentum Add-on", "第1步 · 动量涡轮"),
        "S3": (1, 3, "Stage 1 · Priority Over S4 Bridge", "第1步 · 优先于 S4 过渡桥"),
        "S4": (1, 4, "Stage 1 · Fallback Bridge / Flush", "第1步 · 兜底过渡桥 / 极值抄底"),
        "S5": (2, 5, "Stage 2 · Overheat Cap Guard", "第2步 · 超涨降仓上限阀"),
        "S6": (3, 6, "Stage 3 · Dual Bear Rally Short", "第3步 · 双工熊市反抽做空"),
        "S7": (3, 7, "Stage 3 · Dual Bear Crash Short", "第3步 · 双工熊市下破做空"),
    }
    for card in cards:
        stage, order, badge_en, badge_zh = sequence_meta.get(card["id"], (1, 9, "Stage 1", "第1步"))
        card["sequence_stage"] = stage
        card["sequence_order"] = order
        card["sequence_badge_en"] = badge_en
        card["sequence_badge_zh"] = badge_zh
    return cards


def _build_action_verdict(regime: Dict[str, Any]) -> Dict[str, str]:
    """Synthesizes one unmistakable plain-English headline + everyday analogy for today's verdict."""
    f = regime["features"]
    v = regime["vehicles"]
    c, sma_50, sma_250 = float(f["current_close"]), float(f["sma_50"]), float(f["sma_250"])
    ext_50, roc_10, d_roc_5, rsi_10 = float(f["ext_50_pct"]), float(f["roc_10_pct"]), float(f["d_roc_5_pct"]), float(f["rsi_10"])
    long_pct, short_pct, cash_pct = float(regime["target_long_pct"]), float(regime["target_short_pct"]), float(regime["target_cash_pct"])
    would_short = float(regime.get("would_allocate_short_pct", short_pct))
    long_sym, short_sym, cash_sym = v["long_etf"], v["short_etf"], v["cash_etf"]

    if short_pct > 0:
        return {
            "verdict_color": "ROSE",
            "headline_en": f"ATTACK BEAR TREND: Hold {int(short_pct)}% {short_sym} + {int(cash_pct)}% {cash_sym}",
            "headline_zh": f"顺势做空熊市：配置 {int(short_pct)}% {short_sym} + {int(cash_pct)}% {cash_sym}",
            "why_plain_en": (
                f"Nasdaq-100 (${c:,.0f}) is below both its 2-month (${sma_50:,.0f}) and 1-year (${sma_250:,.0f}) averages with falling momentum ({roc_10:+.2f}%). "
                f"In Aggressive Dual mode, {short_sym} climbs when Nasdaq drops, while keeping {int(cash_pct)}% in safe {cash_sym} and enforcing the RSI_10 ({rsi_10:.1f} >= 30) anti-squeeze floor."
            ),
            "why_plain_zh": (
                f"纳指100 (${c:,.0f}) 当前位于2个月线 (${sma_50:,.0f}) 与1年生命线 (${sma_250:,.0f}) 下方，动量偏弱 ({roc_10:+.2f}%)。"
                f"在双工激进模式下，通过 {short_sym} 从下跌中获利，同时保留 {int(cash_pct)}% 现金 {cash_sym} 且严格遵守 RSI_10 ({rsi_10:.1f} >= 30) 防轧空底线。"
            ),
            "analogy_en": "Instead of sitting indoors during a storm, Dual mode flips into snow-tires (SQQQ) to profit from the downhill slide, with an airbag ready if RSI drops under 30.",
            "analogy_zh": "暴风雪下山时不再只是躲在屋里避险，而是换上防滑雪地胎 (SQQQ) 顺坡加速，同时一旦指标过冷 (RSI < 30) 自动弹出防反弹气囊。",
        }

    if long_pct == 0.0:
        return {
            "verdict_color": "AMBER",
            "headline_en": f"STAY IN SAFE T-BILL SHIELD: 100% {cash_sym} (0% {long_sym})",
            "headline_zh": f"开启国债安全护盾：100% 持有 {cash_sym} (0% {long_sym})",
            "why_plain_en": (
                f"Nasdaq-100 (${c:,.0f}) is trading under both its 2-month (${sma_50:,.0f}) and 1-year (${sma_250:,.0f}) safety lines. "
                f"Long-Only parks 100% in {cash_sym} earning steady interest instead of fighting a falling market."
            ),
            "why_plain_zh": (
                f"纳指100 (${c:,.0f}) 同时跌破 2个月 (${sma_50:,.0f}) 与 1年生命线 (${sma_250:,.0f})。"
                f"稳健长多模式拒绝接下跌飞刀，选择 100% 转入 {cash_sym} 货币/国债基金躺赚稳定利息（若想熊市做空可点击上方切换至双工激进模式，今日目标 {int(would_short)}% {short_sym}）。"
            ),
            "analogy_en": "Storm warning on the ocean: dock the sailboat in a safe harbor paying daily rent until sunshine returns.",
            "analogy_zh": "海上挂起风暴预警信号：先将帆船停进避风港收租生息，等风平浪静再重新出海。",
        }

    if regime["regime_code"] == "BULL_OVEREXTENDED_TRIM":
        return {
            "verdict_color": "SKY",
            "headline_en": f"LOCK IN PROFITS: Trim {long_sym} to {int(long_pct)}% + {int(cash_pct)}% {cash_sym}",
            "headline_zh": f"见好就收止盈：{long_sym} 降至 {int(long_pct)}% + {int(cash_pct)}% {cash_sym}",
            "why_plain_en": (
                f"The bull trend is still up, but price sprinted {ext_50:+.1f}% ahead of its 2-month average while 5-day acceleration cooled ({d_roc_5:+.2f}%). We bank {int(cash_pct)}% into {cash_sym} before snapbacks happen."
            ),
            "why_plain_zh": (
                f"大趋势依然向上，但价格已跑出2个月均线 {ext_50:+.1f}% 且最近冲刺减速 ({d_roc_5:+.2f}%)，自动兑现 {int(cash_pct)}% 收益入 {cash_sym}。"
            ),
            "analogy_en": "You ran way ahead of your teammates and started panting — slow down and lock your lead before cramping up.",
            "analogy_zh": "长跑甩开大部队太远开始气喘，主动放慢脚步锁定胜局，防止抽筋被反超。",
        }

    if regime["regime_code"] == "GOLDEN_CROSS_SHAKEOUT_REBOUND":
        is_late_breakdown = str(f.get("trend_cross_state") or "") == "LATE_BULL_BREAKDOWN"
        return {
            "verdict_color": "GREEN",
            "headline_en": f"GOLDEN-CROSS SHAKEOUT REBOUND: Hold {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym} (0% {short_sym})",
            "headline_zh": f"牛市金叉深蹲企稳反弹：持有 {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym} (0% {short_sym})",
            "why_plain_en": (
                (
                    f"Nasdaq-100 (${c:,.0f}) is in a Late-Bull Breakdown below 250D SMA (${sma_250:,.0f}) while lagging 50D SMA "
                    if is_late_breakdown
                    else f"Although Nasdaq-100 (${c:,.0f}) temporarily dipped below its 1-year line (${sma_250:,.0f}), the macro Golden Cross "
                ) +
                (
                    f"(${sma_50:,.0f} > 250D) has not yet crossed down, price is deeply discounted ({ext_50:+.2f}% vs 50D SMA, RSI_10 {rsi_10:.1f}), "
                    if is_late_breakdown
                    else f"(50D ${sma_50:,.0f} > 250D ${sma_250:,.0f}) is intact, price is deeply discounted ({ext_50:+.2f}% vs 50D SMA, RSI_10 {rsi_10:.1f}), "
                ) + (
                f"and 5-day velocity acceleration turned strongly positive (dROC_5 {d_roc_5:+.2f}%). Rule S3 allocates {int(long_pct)}% {long_sym} "
                f"(59.6% 40-year win rate) while keeping {int(cash_pct)}% in {cash_sym} T-Bill shield until 250D SMA is reclaimed."
                )
            ),
            "why_plain_zh": (
                (
                    f"纳指100 (${c:,.0f}) 处于“牛末破位警戒”（现价与20日线低于250日年线 ${sma_250:,.0f}，但慢速50日线 ${sma_50:,.0f} 仍滞后高于年线），"
                    if is_late_breakdown
                    else f"虽然纳指100 (${c:,.0f}) 暂时跌破250日年线 (${sma_250:,.0f})，但宏观牛市金叉 (50日 ${sma_50:,.0f} > 250日 ${sma_250:,.0f}) 完好无损，"
                ) + (
                f"指数距50日线仍深跌打折 ({ext_50:+.2f}%, RSI_10 {rsi_10:.1f}) 且 5日动量加速度已强势转正 (dROC_5 {d_roc_5:+.2f}%)。"
                f"S3 规则右侧回补 {int(long_pct)}% {long_sym}（40年回测胜率 59.6%），同时保留 {int(cash_pct)}% {cash_sym} 国债安全垫并严禁做空 (0% {short_sym})。"
                )
            ),
            "analogy_en": "Buying a prime neighborhood dip when the foundation (50D > 250D Golden Cross) is solid and momentum is already rebounding upward, while keeping 60% cash reserve.",
            "analogy_zh": "好地段的黄金坑右侧上车：地基（50日>250日金叉）完好且反弹车速已转正，先派 40% 先锋部队吃反弹，留 60% 国债预备队等收复年线再满仓。",
        }

    if regime["regime_code"] == "GOLDEN_CROSS_REBOUND_BRIDGE":
        ema_10 = float(f.get("ema_10", f["sma_20"]))
        rvol_10 = float(f.get("rvol_10_pct", 0.0))
        return {
            "verdict_color": "GREEN",
            "headline_en": f"VOL-GATED REBOUND BRIDGE: Hold {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym} (0% {short_sym})",
            "headline_zh": f"牛市金叉低波修复过渡：持有 {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym} (0% {short_sym})",
            "why_plain_en": (
                f"Macro Golden Cross (50D ${sma_50:,.0f} > 250D ${sma_250:,.0f}) is intact, Nasdaq-100 (${c:,.0f}) reclaimed right-side momentum "
                f"above 10D EMA (${ema_10:,.0f}) / 20D SMA with calm 10D realized volatility (RVol {rvol_10:.1f}% <= 52%). "
                f"Rule S4 holds {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym} across the 20D→250D air pocket."
            ),
            "why_plain_zh": (
                f"宏观牛市金叉 (50日 ${sma_50:,.0f} > 250日 ${sma_250:,.0f}) 完好，纳指100 (${c:,.0f}) 在 10日实现波动率受控 (RVol {rvol_10:.1f}% <= 52%) 下"
                f"强势收复 10日EMA (${ema_10:,.0f}) / 20日线。S4 过渡桥自动接回 {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym}，避免在 20D→250D 真空区踏空。"
            ),
            "analogy_en": "Smooth right-side on-ramp: once storm volatility drops under 52% and short-term trend turns positive, step back in cleanly at 30%–40% rather than waiting at 0%.",
            "analogy_zh": "风浪平息后的右侧匝道：当 10日波动率回落至 52% 安全线下且短均线转强，先按 30%–40% 分步登车接力反弹。",
        }

    if regime["regime_code"] == "KNIFE_EDGE_50D_TAPER":
        ke = regime.get("knife_edge_zone") or {}
        hard_exit = float(ke.get("hard_exit_line_50d") or round(sma_50 * 0.9965, 2))
        return {
            "verdict_color": "AMBER",
            "headline_en": f"50D KNIFE-EDGE BUFFER: Hold {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym} (Exit < ${hard_exit:,.0f})",
            "headline_zh": f"50日线刀锋缓冲带：保持 {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym}（跌破 ${hard_exit:,.0f} 再清仓）",
            "why_plain_en": (
                f"Nasdaq-100 (${c:,.0f}) is hovering within ±0.35% of its 50-day SMA (${sma_50:,.0f}) while below the 250-day line (${sma_250:,.0f}). "
                f"Soft-landing taper holds a calm {int(long_pct)}% {long_sym} pilot instead of flipping 50% ↔ 0% on closing-bell noise. "
                f"Full 0% exit triggers cleanly below ${hard_exit:,.0f} (-0.35%)."
            ),
            "why_plain_zh": (
                f"纳指100 (${c:,.0f}) 正在 50日均线 (${sma_50:,.0f}) 上下 ±0.35% 窄幅震荡（仍位于 250日均线 ${sma_250:,.0f} 下方）。"
                f"软着陆缓冲机制自动维持 {int(long_pct)}% {long_sym} 试探仓，消除尾盘几点的 50% ↔ 0% 反复跳变；仅当有效跌破 ${hard_exit:,.0f} (-0.35%) 时才执行全面清仓。"
            ),
            "analogy_en": "Shock absorbers on a gravel shoulder: instead of slamming the emergency brake at 50% -> 0% on every tiny pebble, ease down to 20% and exit completely only if you truly cross the -0.35% rumble strip.",
            "analogy_zh": "碎石路肩上的缓冲减震器：不在压到 1 点碎石时就把 50% 一脚刹死到 0%，而是先降至 20% 平稳过渡，真跌破 -0.35% 警戒带再彻底撤离。",
        }

    if regime["regime_code"] == "POST_250D_ROLLOVER_WATCH":
        return {
            "verdict_color": "AMBER",
            "headline_en": f"250D BREAKDOWN WATCH: Caution Above 50D Support ({int(long_pct)}% {long_sym} / {int(cash_pct)}% {cash_sym})",
            "headline_zh": f"250日年线破位警戒：回踩50日线支撑（目标 {int(long_pct)}% {long_sym} / {int(cash_pct)}% {cash_sym}）",
            "why_plain_en": (
                f"Nasdaq-100 (${c:,.0f}) just slipped back below its 250-day line (${sma_250:,.0f}) while still holding above "
                f"the 50-day SMA (${sma_50:,.0f}). This is NOT an early bottom recovery — watch ${sma_50:,.0f} closely; "
                f"a close below 50D SMA triggers an immediate defensive exit to 0% {long_sym}."
            ),
            "why_plain_zh": (
                f"纳指100 (${c:,.0f}) 刚从年线上方回落跌破 250日均线 (${sma_250:,.0f})，目前仅贴近 50日均线 (${sma_50:,.0f}) 苦撑。"
                f"这并非底部复苏拐点，切忌追高；若尾盘有效跌破 ${sma_50:,.0f} (50日线)，模型将立即触发零延迟防守清仓至 0% {long_sym}。"
            ),
            "analogy_en": "Yellow caution flag on the highway: you just lost the long-term fast lane and are riding the last guardrail (50D SMA). Do not floor the gas; prepare to exit immediately if the guardrail breaks.",
            "analogy_zh": "高速路上的黄色警戒旗：刚失去长期快车道、正在紧贴最后一道护栏（50日均线）行驶。切勿猛踩油门，护栏一破立刻撤入国债避险区。",
        }

    if regime["regime_code"] == "CAPITULATION_FLUSH_BOUNCE":
        return {
            "verdict_color": "GREEN",
            "headline_en": f"EXTREME CAPITULATION V-BOUNCE: Hold {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym}",
            "headline_zh": f"极度超卖恐慌 V 型反弹：持有 {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym}",
            "why_plain_en": (
                f"Nasdaq-100 (${c:,.0f}) hit extreme panic oversold levels (RSI_5 < 18 or -2.2σ Bollinger flush). "
                f"Rule S4 deploys {int(long_pct)}% {long_sym} (60.0% 40-year next-day win rate, +2.64%/day 3x return) with {int(cash_pct)}% {cash_sym} reserve."
            ),
            "why_plain_zh": (
                f"纳指100 (${c:,.0f}) 触及极端恐慌抛售极值 (RSI_5 < 18 或布林带 -2.2σ)。"
                f"S4 规则在尾盘逆向抄底 {int(long_pct)}% {long_sym}（40年回测次日反弹胜率 60.0%，3倍ETF次日平均 +2.64%），保留 {int(cash_pct)}% {cash_sym}。"
            ),
            "analogy_en": "Catching a rubber band stretched to its absolute breaking point right as panic sellers run out of shares.",
            "analogy_zh": "橡皮筋拉到极限后的暴力回弹：在全市场极度恐慌衰竭的尾盘半仓出击。",
        }

    return {
        "verdict_color": "GREEN",
        "headline_en": f"RIDE GROWTH UPTREND: Hold {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym}",
        "headline_zh": f"顺势做多进攻：持有 {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym}",
        "why_plain_en": f"Nasdaq-100 (${c:,.0f}) is above trend support and momentum favors upside growth over the next trading session.",
        "why_plain_zh": f"纳指100 (${c:,.0f}) 站稳核心趋势均线，多头动能健康，顺势配置 {int(long_pct)}% {long_sym} 把握明天的上涨延续。",
        "analogy_en": "Clear green highway ahead with tail-winds: stay in the growth lane and let compounding work.",
        "analogy_zh": "前方绿灯顺风高速路：安心在快车道跟随趋势复利前行。",
    }


def _build_key_signals_checklist(features: Dict[str, Any]) -> List[Dict[str, str]]:
    """Builds the 5-item honest regime traffic-light checklist (Macro + 50D + Velocity/DD + RSI + Vol)."""
    c, sma_20, sma_50, sma_250 = (
        float(features["current_close"]),
        float(features.get("sma_20") or features["sma_50"]),
        float(features["sma_50"]),
        float(features["sma_250"]),
    )
    ext_50 = float(features["ext_50_pct"])
    roc_10, roc_20, d_roc_5 = float(features["roc_10_pct"]), float(features.get("roc_20_pct") or 0.0), float(features["d_roc_5_pct"])
    rsi_5, rsi_10 = float(features["rsi_5"]), float(features["rsi_10"])
    sma_50_slope = float(features.get("sma_50_slope_5d_pct") or 0.0)
    dd_250 = float(features.get("drawdown_250d_pct") or 0.0)
    rvol_10 = float(features.get("rvol_10_pct") or 18.0)
    vxn_lvl = float(features.get("vxn_level")) if features.get("vxn_level") is not None else None
    vix_lvl = float(features.get("vix_level")) if features.get("vix_level") is not None else None
    cross_state = str(
        features.get("trend_cross_state")
        or ("LATE_BULL_BREAKDOWN" if (sma_50 > sma_250 and c <= sma_250 and (sma_20 <= sma_250 or sma_50_slope < 0)) else ("GOLDEN_INTACT" if c > sma_250 and sma_50 > sma_250 else "DEATH_CROSS"))
    )

    if cross_state in ("LATE_BULL_BREAKDOWN", "DEATH_CROSS") or dd_250 <= -12.0 or c <= sma_250:
        light_macro = "RED"
        macro_badge_en = "DEFENSIVE BREAKDOWN" if cross_state == "LATE_BULL_BREAKDOWN" else "BEAR / BELOW 250D"
        macro_badge_zh = "牛末破位防区" if cross_state == "LATE_BULL_BREAKDOWN" else "熊市跌破年线"
    elif cross_state == "GOLDEN_CONVERGING":
        light_macro = "AMBER"
        macro_badge_en = "CONVERGING · 50D FALLING"
        macro_badge_zh = "金叉收口 · 50日下行"
    elif c > sma_250 and sma_50 > sma_250 and sma_50_slope >= -0.15 and dd_250 > -8.0:
        light_macro = "GREEN"
        macro_badge_en = "BULL SEASON (Trend Intact)"
        macro_badge_zh = "牛市季节 (结构完好)"
    else:
        light_macro = "AMBER"
        macro_badge_en = "CAUTION — SLOPE / PIVOT WATCH"
        macro_badge_zh = "警戒期 (斜率走弱/观察年线)"

    if c > sma_50 and sma_50_slope >= -0.15:
        light_50d = "GREEN"
    elif c > sma_50:
        light_50d = "AMBER"
    else:
        light_50d = "RED"

    if roc_10 >= 1.5 and d_roc_5 >= -0.5 and dd_250 > -8.0:
        light_vel = "GREEN"
    elif roc_10 <= -3.0 or dd_250 <= -10.0:
        light_vel = "RED"
    else:
        light_vel = "AMBER"

    # Regime-aware RSI check (never paint oversold breakdown in GREEN)
    in_uptrend = bool(c > sma_50 and c > sma_250 and sma_50_slope >= -0.15)
    if in_uptrend:
        light_rsi = "GREEN" if 35.0 <= rsi_10 <= 72.0 else "AMBER"
        rsi_badge_en = "HEALTHY UPTREND RSI" if 35.0 <= rsi_10 <= 72.0 else ("OVERHEATED (>72)" if rsi_10 > 72.0 else "PULLBACK (<35)")
        rsi_badge_zh = "健康多头动量区间" if 35.0 <= rsi_10 <= 72.0 else ("超买过热 (>72)" if rsi_10 > 72.0 else "回调蓄势 (<35)")
    else:
        light_rsi = "AMBER" if rsi_10 < 35.0 else "RED"
        rsi_badge_en = "OVERSOLD BOUNCE WATCH (<35)" if rsi_10 < 35.0 else f"WEAK TAPE ({rsi_10:.1f})"
        rsi_badge_zh = "超跌反弹观察 (<35)" if rsi_10 < 35.0 else f"弱势下行区间 ({rsi_10:.1f})"

    if (vxn_lvl is not None and vxn_lvl >= 28.0) or (vix_lvl is not None and vix_lvl >= 23.0) or rvol_10 > 35.0:
        light_vol = "RED"
        vol_badge_en, vol_badge_zh = "HIGH VOL STRESS (Defense Cap)", "高波警戒 (触发降仓风控)"
    elif (vxn_lvl is not None and vxn_lvl >= 22.0) or rvol_10 >= 24.0:
        light_vol = "AMBER"
        vol_badge_en, vol_badge_zh = "ELEVATED VOL (Scaling Active)", "波动升温 (平滑缩仓生效)"
    else:
        light_vol = "GREEN"
        vol_badge_en, vol_badge_zh = "CALM VOL REGIME", "低波温和环境"

    short_floor_ok = bool(rsi_10 >= 35.0 and rsi_5 >= 28.0)
    return [
        {
            "id": "sig_macro_climate",
            "term_key": "SMA250_Trend",
            "title_en": "Macro Climate & Trend Cross (250D + 50D Slope)",
            "title_zh": "宏观气候与结构门禁 (250日均线 + 斜率)",
            "traffic_light": light_macro,
            "status_badge_en": macro_badge_en,
            "status_badge_zh": macro_badge_zh,
            "current_reading": f"NDX ${c:,.0f} vs 250D ${sma_250:,.0f} ({((c / sma_250 - 1) * 100):+.2f}%) · 50D Slope {sma_50_slope:+.2f}%",
            "plain_explanation_en": (
                f"Structure is {cross_state} (drawdown {dd_250:+.1f}% from 250D peak, 50D slope {sma_50_slope:+.2f}%). "
                f"{'Long-term uptrend intact.' if light_macro == 'GREEN' else 'Deteriorating trend or peak drawdown blocks aggressive bull classification.'}"
            ),
            "plain_explanation_zh": (
                f"当前均线结构处于 {cross_state}（距一年高点回撤 {dd_250:+.1f}%，50日线斜率 {sma_50_slope:+.2f}%）。"
                f"{'长期牛市气候完好。' if light_macro == 'GREEN' else '均线破位或斜率回落，已主动关闭盲目多头标签。'}"
            ),
            "analogy_en": "Checks both whether you are above the 1-year waterline AND which way the tide (50D slope) is flowing.",
            "analogy_zh": "既看指数是否在年线水面上方，也看 50日潮流是在上涨还是退潮。",
        },
        {
            "id": "sig_50d",
            "term_key": "SMA50_Trend",
            "title_en": "2-Month Medium Traffic Light (50-Day Average)",
            "title_zh": "两月期中期交通灯 (50日均线)",
            "traffic_light": light_50d,
            "status_badge_en": "UPWARD LANE" if light_50d == "GREEN" else ("FLAT / FLATTENING" if light_50d == "AMBER" else "DOWNWARD PRESSURE"),
            "status_badge_zh": "中期上升通道" if light_50d == "GREEN" else ("高位走平观察" if light_50d == "AMBER" else "中期承压线下"),
            "current_reading": f"NDX ${c:,.0f} vs 50D ${sma_50:,.0f} ({ext_50:+.2f}%)",
            "plain_explanation_en": (
                f"Price is {abs(ext_50):.2f}% {'above' if c > sma_50 else 'below'} its 2-month trend (${sma_50:,.0f}) with 5D slope {sma_50_slope:+.2f}%."
            ),
            "plain_explanation_zh": (
                f"指数目前{'高于' if c > sma_50 else '低于'}最近2个月平均成本线 (${sma_50:,.0f}) {abs(ext_50):.2f}%，5日均线斜率 {sma_50_slope:+.2f}%。"
            ),
            "analogy_en": "Local traffic flow over the last 8 weeks — green means climbing smoothly; amber/red signals fading lane speed.",
            "analogy_zh": "如同最近两个月的高速路况：绿灯代表车流顺畅上坡，黄/红灯代表车速减弱或制动。",
        },
        {
            "id": "sig_velocity_dd",
            "term_key": "Velocity_ROC",
            "title_en": "Momentum Speed & Peak Drawdown (10D / 20D / DD)",
            "title_zh": "动量车速与峰谷回撤 (10日/20日/回撤)",
            "traffic_light": light_vel,
            "status_badge_en": "ACCELERATING UP" if light_vel == "GREEN" else ("COOLING / NEUTRAL" if light_vel == "AMBER" else "DRAWDOWN / DOWN SPEED"),
            "status_badge_zh": "加速上冲" if light_vel == "GREEN" else ("动量放缓/中性" if light_vel == "AMBER" else "动量走弱/深回撤"),
            "current_reading": f"10D {roc_10:+.2f}% · 20D {roc_20:+.2f}% · Accel {d_roc_5:+.2f}% · DD {dd_250:+.1f}%",
            "plain_explanation_en": (
                f"Over 10D/20D the index returned {roc_10:+.2f}% / {roc_20:+.2f}% while 250D drawdown sits at {dd_250:+.1f}%."
            ),
            "plain_explanation_zh": (
                f"纳指近10日与20日涨跌幅分别为 {roc_10:+.2f}% / {roc_20:+.2f}%，距250日最高点累计回撤 {dd_250:+.1f}%。"
            ),
            "analogy_en": "Speedometer + elevation drop: checks recent acceleration alongside how far below the summit we currently sit.",
            "analogy_zh": "汽车车速表叠加海拔落差：兼顾近两周车速与自高点回落深度。",
        },
        {
            "id": "sig_rsi",
            "term_key": "Wilder_RSI",
            "title_en": "Rubber-Band Tension Meter (Regime-Aware RSI)",
            "title_zh": "皮筋紧绷度表 (趋势联动 RSI)",
            "traffic_light": light_rsi,
            "status_badge_en": rsi_badge_en,
            "status_badge_zh": rsi_badge_zh,
            "current_reading": f"RSI(10): {rsi_10:.1f} · RSI(5): {rsi_5:.1f} · Short Floor >=35 / >=28",
            "plain_explanation_en": (
                f"Dual S6/S7 shorting requires RSI(10) >= 35 & RSI(5) >= 28 ({'passes' if short_floor_ok else 'blocked by oversold floor'}). "
                f"Aggressive capitulation bounce buys require RSI(5) < 18 (now {rsi_5:.1f})."
            ),
            "plain_explanation_zh": (
                f"双工做空门禁要求 RSI(10) >= 35 且 RSI(5) >= 28（当前{'通过' if short_floor_ok else '触发超卖禁空保护'}）；"
                f"右侧外超跌博弈仅在 RSI(5) < 18 时考量（现为 {rsi_5:.1f}）。"
            ),
            "analogy_en": "Tension is always judged against trend direction: stretched down (<35) in an uptrend differs from falling knives in a breakdown.",
            "analogy_zh": "拉紧度必须结合大趋势判读：牛市回调超卖与破位下跌中的弱势震荡不可混为一谈。",
        },
        {
            "id": "sig_vol_stress",
            "term_key": "RVol10_Gate",
            "title_en": "Volatility Regime Stress (^VXN / ^VIX / RVol_10)",
            "title_zh": "波动率高压雷达 (^VXN / ^VIX / 实际波)",
            "traffic_light": light_vol,
            "status_badge_en": vol_badge_en,
            "status_badge_zh": vol_badge_zh,
            "current_reading": f"RVol10 {rvol_10:.1f}% · ^VXN {vxn_lvl if vxn_lvl is not None else '--'} · ^VIX {vix_lvl if vix_lvl is not None else '--'}",
            "plain_explanation_en": (
                f"PRISM Shield v2.0 scales leverage smoothly by 20% / max(VXN, RVol10) and enforces hard below-50D stress caps when ^VXN >= 32 or RVol10 >= 30%."
            ),
            "plain_explanation_zh": (
                f"棱镜 v2.0 按 20% / max(VXN, RVol10) 平滑缩放杠杆，并在跌破50日线且 VXN >= 32 或 RVol10 >= 30% 时强制硬封顶。"
            ),
            "analogy_en": "Weather wind-speed gauge: higher turbulence shrinks sail area automatically before waves swamp the hull.",
            "analogy_zh": "如同航海风速仪：风浪越高，系统自动收紧帆面、增持国债与黄金压舱石。",
        },
    ]


def build_execution_timeline_explainer() -> Dict[str, Any]:
    """Explains in intuitive, plain language why measuring TODAY at 15:50 EST positions capital for TOMORROW."""
    return {
        "headline_en": "Why We Check TODAY's Live Market at 3:50 PM EST to Position for TOMORROW's Performance",
        "headline_zh": "为什么在今天下午 3:50 查看实时市场，却是在为“明天的收益”布局？",
        "steps": [
            {
                "step": "1",
                "time_est": "09:30 – 15:45 EST",
                "title_en": "Ignore Intraday Fakeouts (Do Zero Work)",
                "title_zh": "白盘 9:30 – 15:45 忽略杂波",
                "detail_en": "Morning spikes often reverse by afternoon. Go live your busy day — checking mid-day signals wastes willpower and triggers $25K PDT traps.",
                "detail_zh": "早盘波动经常下午反转，您无需盯盘；频繁盘中买卖还会触发 $25K 美股日内交易次数限制。",
            },
            {
                "step": "2",
                "time_est": "15:50 EST",
                "title_en": "Read Today's True Closing Scoreboard",
                "title_zh": "下午 15:50 读取今日真实战况",
                "detail_en": "At 3:50 PM, 97% of today's institutional buying/selling is settled. We measure live ^NDX against its 250D/50D trends & speed right now — zero stale yesterday data.",
                "detail_zh": "收盘前10分钟，今天机构多空博弈大局已定。引擎使用此刻真实的盘中现价做体检，绝不用过时的昨天数据。",
            },
            {
                "step": "3",
                "time_est": "15:50 – 16:00 EST",
                "title_en": "Place 1 Clean Order Before Bell",
                "title_zh": "15:50 – 16:00 执行唯一一笔尾盘单",
                "detail_en": "Position TQQQ, SQQQ, or SGOV right before the closing bell so you hold across the close cleanly as an overnight swing.",
                "detail_zh": "在敲钟前把仓位换好并隔夜持有，整个操作只需不到 10 分钟。",
            },
            {
                "step": "4",
                "time_est": "16:00 → Tomorrow",
                "title_en": "Your Money Rides Tonight's Futures + Tomorrow's Session",
                "title_zh": "16:00 之后 → 吃满今晚与明天的行情",
                "detail_en": "Today's EOD trade positions you cleanly for overnight futures gaps and tomorrow's regular trading session.",
                "detail_zh": "今天尾盘下班前换到位的钱，正是用来迎接今晚隔夜跳空和明天全天的市场表现。",
            },
        ],
        "why_today_predicts_tomorrow": [
            {
                "title_en": "1. Trend Inertia (Heavy Freight Train)",
                "title_zh": "1. 趋势惯性（大卡车刹车需要距离）",
                "detail_en": "Just like a moving train keeps rolling tomorrow, big multi-week bull rallies and bear slumps statistically continue the next session (~60–70% persistence).",
                "detail_zh": "就像高速行驶的重卡不会瞬间掉头，机构持续数周的资金流入或撤离，在绝大多数交易日都会在明天惯性延续。",
            },
            {
                "title_en": "2. Rubber-Band Snapback (RSI & Extension)",
                "title_zh": "2. 极端超跌反弹与超涨减速规律",
                "detail_en": "When everyone panics together (RSI_5 < 18) or chases too hard (+10% above 50D SMA), tomorrow often snaps back — so we trim winners or block dangerous SQQQ shorts beforehand.",
                "detail_zh": "当全市场集体恐慌抛售或过热拉升后，第二天极易发生反向回弹，因此我们在今天尾盘提前设好止盈或防轧空护栏。",
            },
            {
                "title_en": "3. Overnight Gap Capture (+Free Alpha)",
                "title_zh": "3. 锁定关键的“隔夜跳空”主收益段",
                "detail_en": "Historically, a large share of Nasdaq-100 long-term gains happened overnight between 4:00 PM close and 9:30 AM open. Entering at 3:50 PM captures every overnight gap.",
                "detail_zh": "统计上纳指 100 很大一部分长期回报都来自盘后至次日开盘前的财报与宏观隔夜跳空，3:50 建仓让您完整拥有今晚收益。",
            },
        ],
        "honest_lag_note_en": (
            "Intuitive Plain-Talk Catch: No indicator predicts surprise overnight shocks (like a sudden emergency Fed announcement). "
            "On surprise V-turn days the model adjusts 1 day later at tomorrow's 3:50 PM close — trading a small 1-day turn lag to capture the big multi-month trends."
        ),
        "honest_lag_note_zh": (
            "坦诚的直观大白话提醒：策略并没有水晶球！如果明天早上突发黑天鹅或意外大逆转，它会慢一拍并在明天下午 3:50 才纠正仓位；"
            "但在多年统计中，吃下大牛市中间最肥美的 80% 并躲过漫长熊冬，长期胜率远胜盲目猜明天。"
        ),
    }


def build_proposal_rationale(
    regime: Dict[str, Any],
    market_news: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Synthesizes a comprehensive, plain-English decision brief explaining:
    1. Exactly why today's allocation proposal was chosen (active rule + 4 quantitative/seasonal drivers).
    2. Why weekend / market-closed states lock cleanly to the official exchange closing settlement.
    3. How live market news and macro catalysts contextualize today's institutional flow.
    """
    f = regime["features"]
    v = regime["vehicles"]
    c = float(f["current_close"])
    prev_c = float(f.get("previous_close", c))
    chg_pts = float(f.get("day_change_pts", 0.0))
    roc_1 = float(f.get("roc_1_pct", 0.0)); roc_5 = float(f.get("roc_5_pct", 0.0)); vxn_lvl = f.get("vxn_level")
    sma_20, sma_50, sma_250 = float(f["sma_20"]), float(f["sma_50"]), float(f["sma_250"])
    ema_10 = float(f.get("ema_10", sma_20))
    rvol_10 = float(f.get("rvol_10_pct", 0.0))
    ext_50, ext_250 = float(f["ext_50_pct"]), float(f["ext_250_pct"])
    roc_10, d_roc_5 = float(f["roc_10_pct"]), float(f["d_roc_5_pct"])
    rsi_5, rsi_10 = float(f["rsi_5"]), float(f["rsi_10"])
    is_golden_cross = bool(sma_50 > sma_250)

    long_pct = float(regime["target_long_pct"])
    short_pct = float(regime["target_short_pct"])
    gold_pct = float(regime.get("target_gold_pct") or 0.0)
    cash_pct = float(regime["target_cash_pct"])
    long_sym, short_sym, cash_sym = v["long_etf"], v["short_etf"], v["cash_etf"]
    gold_sym = str(v.get("gold_etf") or ("CGL.TO" if str(regime.get("market") or "US").upper() == "CA" else "GLD"))
    as_of = str(regime.get("as_of_date") or "Latest Session")
    fut = regime.get("after_hours_futures") or {}
    fut_price = float(fut.get("futures_price") or c)
    fut_chg = float(fut.get("futures_change_pct") or 0.0)

    active_rules = [s for s in regime.get("sub_strategies", []) if s.get("status") in ("ACTIVE", "ACTIVE_TRIM")]
    shield_drivers = [s for s in regime.get("sub_strategies", []) if s.get("status") in ("SHIELD_ACTIVE", "PROFIT_LOCKED")]
    vol_blocked = any(s.get("status") == "VOL_BLOCKED" for s in regime.get("sub_strategies", []))
    is_rebound_bridge = bool(regime.get("regime_code") == "GOLDEN_CROSS_REBOUND_BRIDGE")
    s3_profit_reached = bool(is_golden_cross and c <= sma_250 and d_roc_5 > 0.0 and rsi_10 >= 48.0 and long_pct == 0.0 and not is_rebound_bridge)
    vol_throttle = regime.get("vol_throttle") or {}
    vol_triggered = bool(vol_throttle.get("is_triggered"))
    risk_hard = regime.get("risk_hardening") or {}
    rh_triggered = bool(risk_hard.get("is_triggered"))
    ev_guard = regime.get("event_guardrail") or {}
    ev_triggered = bool(ev_guard.get("is_triggered"))
    prof_lock = regime.get("profit_lock") or {}
    pl_triggered = bool(prof_lock.get("is_triggered"))
    if active_rules:
        active_ids = ", ".join(s["id"] for s in active_rules)
    elif shield_drivers:
        active_ids = " + ".join(s["id"] for s in shield_drivers) + f" → 100% {cash_sym} Shield"
    else:
        active_ids = f"100% {cash_sym} T-Bill Shield"
    if rh_triggered:
        active_ids = f"{active_ids} + Risk Hardening"
    if vol_triggered:
        active_ids = f"{active_ids} + Vol Throttle ({vol_throttle.get('mode')})"
    if ev_triggered:
        active_ids = f"{active_ids} + Binary Macro Event Cap"
    if pl_triggered:
        active_ids = f"{active_ids} + Profit-Lock ({prof_lock.get('stage')})"
    if short_pct > 0 and gold_pct > 0:
        alloc_str = f"{int(long_pct)}% {long_sym} / {int(short_pct)}% {short_sym} / {int(gold_pct)}% {gold_sym} / {int(cash_pct)}% {cash_sym}"
    elif short_pct > 0:
        alloc_str = f"{int(long_pct)}% {long_sym} / {int(short_pct)}% {short_sym} / {int(cash_pct)}% {cash_sym}"
    elif gold_pct > 0:
        alloc_str = f"{int(long_pct)}% {long_sym} + {int(gold_pct)}% {gold_sym} + {int(cash_pct)}% {cash_sym}"
    else:
        alloc_str = f"{int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym}"
    extra_en = [str(x.get("note_en") or "") for ok, x in ((rh_triggered, risk_hard), (vol_triggered, vol_throttle), (ev_triggered, ev_guard), (pl_triggered, prof_lock)) if ok and x.get("note_en")]
    extra_zh = [str(x.get("note_zh") or "") for ok, x in ((rh_triggered, risk_hard), (vol_triggered, vol_throttle), (ev_triggered, ev_guard), (pl_triggered, prof_lock)) if ok and x.get("note_zh")]
    vol_suffix_en = (" " + " ".join(extra_en)) if extra_en else ""
    vol_suffix_zh = (" " + " ".join(extra_zh)) if extra_zh else ""

    cross_state = str(f.get("trend_cross_state") or ("GOLDEN_INTACT" if (is_golden_cross and c > sma_250) else ("LATE_BULL_BREAKDOWN" if (is_golden_cross and sma_20 <= sma_250) else ("GOLDEN_SHAKEOUT" if is_golden_cross else "DEATH_CROSS"))))
    cross_lbl_en = str(f.get("trend_cross_label_en") or ("Golden Cross (50D > 250D)" if is_golden_cross else "Death Cross (50D <= 250D)"))
    cross_lbl_zh = str(f.get("trend_cross_label_zh") or ("牛市金叉 (50日 > 250日均线)" if is_golden_cross else "死叉结构 (50日 <= 250日均线)"))
    dd_250 = f.get("drawdown_250d_pct")
    dd_suffix_en = f", 52w drawdown {float(dd_250):.1f}%" if dd_250 is not None else ""
    dd_suffix_zh = f"，距年内高点回撤 {float(dd_250):.1f}%" if dd_250 is not None else ""

    return {
        "headline_en": "Why We Propose This Today: Key Decision Metrics, Signal Transition Audit & Live News",
        "headline_zh": "今日建议决策全解析：核心量化指标、信号切换审计与实时市场新闻",
        "executive_summary_en": (
            f"Today's Unified Proposal ({alloc_str}) is governed by [{active_ids}]: "
            f"^NDX settled at ${c:,.2f} ({chg_pts:+,.2f} pts / {roc_1:+.2f}% vs ${prev_c:,.2f}) under "
            f"{cross_lbl_en}, with 5-day velocity acceleration at {d_roc_5:+.2f}%, "
            f"50D extension at {ext_50:+.2f}%, Wilder RSI(10) at {rsi_10:.1f}{dd_suffix_en}.{vol_suffix_en}"
        ),
        "executive_summary_zh": (
            f"今日全页统一目标方案（{alloc_str}）由 [{active_ids}] 决定："
            f"^NDX 最新收盘结算于 ${c:,.2f}（较前收盘 ${prev_c:,.2f} 变动 {chg_pts:+,.2f} 点 / {roc_1:+.2f}%），"
            f"趋势结构处于 {cross_lbl_zh}，"
            f"5日动量加速度为 {d_roc_5:+.2f}%，距50日均线偏离 {ext_50:+.2f}%，Wilder RSI(10) 为 {rsi_10:.1f}{dd_suffix_zh}。{vol_suffix_zh}"
        ),
        "weekend_settlement_explainer_en": (
            f"Official Settlement & Consistency Lock ({as_of} Close ${c:,.2f} -> {alloc_str}): All cards on this page share one live calculation "
            f"({alloc_str}) driven by ^NDX ${c:,.2f} ({cross_lbl_en}, 5D {roc_5:+.2f}%, RSI_10 {rsi_10:.2f}, Ext_50 {ext_50:+.2f}%, dROC_5 {d_roc_5:+.2f}%)."
        ),
        "weekend_settlement_explainer_zh": (
            f"收盘结算与全页一致性锁定（{as_of} 收盘 ${c:,.2f} -> {alloc_str}）：当前页面所有模块均由同一实时行情快照计算"
            f"（^NDX ${c:,.2f}，{cross_lbl_zh}，5日涨跌 {roc_5:+.2f}%，RSI_10 {rsi_10:.2f}，Ext_50 {ext_50:+.2f}%，dROC_5 {d_roc_5:+.2f}%）。"
        ),
        "metric_drivers": [
            {
                "id": "driver_macro",
                "badge_en": "1. MACRO STRUCTURE (S1 / S7)",
                "badge_zh": "1. 宏观均线结构 (S1 / S7)",
                "title_en": (
                    "Late-Bull Breakdown (Lagging 50D > 250D · Fast 20D < 250D)"
                    if cross_state == "LATE_BULL_BREAKDOWN"
                    else (
                        "Golden Cross Converging (50D Falling Toward 250D)"
                        if cross_state == "GOLDEN_CONVERGING"
                        else "50D vs. 250D Trend Cross Gate"
                    )
                ),
                "title_zh": (
                    "牛末破位警戒（50日滞后金叉 · 20日已下穿年线）"
                    if cross_state == "LATE_BULL_BREAKDOWN"
                    else (
                        "金叉收口警戒（50日均线陡峭下压逼近250日年线）"
                        if cross_state == "GOLDEN_CONVERGING"
                        else "50日 vs 250日均线牛熊门禁"
                    )
                ),
                "metric_value": f"20D ${sma_20:,.0f} | 50D ${sma_50:,.0f} {'>' if is_golden_cross else '<='} 250D ${sma_250:,.0f}",
                "why_en": (
                    f"Warning: Price (${c:,.0f}) and 20D SMA (${sma_20:,.0f}) have broken below 250D SMA (${sma_250:,.0f}) while lagging 50D SMA (${sma_50:,.0f}) is still +${sma_50 - sma_250:,.0f} above 250D and falling. "
                    f"Long exposure stays shielded in {cash_sym} (0% {long_sym}); {short_sym} stays locked at 0% until 50D <= 250D confirms Death Cross (40Y Golden-Cross short win rate is 46.4%)."
                    if cross_state == "LATE_BULL_BREAKDOWN"
                    else (
                        f"Caution: 50D SMA (${sma_50:,.0f}) is only +${sma_50 - sma_250:,.0f} (<1.5%) above 250D SMA (${sma_250:,.0f}) and still declining, risking a Death Cross. "
                        f"{short_sym} remains locked at 0% until 50D <= 250D confirms, while 50D slope hardening defers aggressive momentum adds."
                        if cross_state == "GOLDEN_CONVERGING"
                        else (
                            f"50D SMA is +${sma_50 - sma_250:,.0f} above 250D SMA (Golden Cross intact). "
                            f"Across 40 years (1986–2026), shorting with {short_sym} during a Golden Cross has a 46.4% win rate (negative expectancy), so {short_sym} is strictly locked at 0%."
                            if is_golden_cross
                            else "50D SMA is below 250D SMA (Death Cross), enabling defensive shield or confirmed downtrend rules."
                        )
                    )
                ),
                "why_zh": (
                    f"破位警示：现价 (${c:,.0f}) 与 20日线 (${sma_20:,.0f}) 均已跌破 250日年线 (${sma_250:,.0f})，但慢速 50日线 (${sma_50:,.0f}) 仍滞后高出年线 +${sma_50 - sma_250:,.0f} 且正在下行。"
                    f"多头已切换至 {cash_sym} 现金避险；做空 {short_sym} 需等待 50日线正式下穿 250日线确认死叉后解锁（防 46.4% 低胜率轧空）。"
                    if cross_state == "LATE_BULL_BREAKDOWN"
                    else (
                        f"收口警示：50日线 (${sma_50:,.0f}) 仅高出 250日年线 (${sma_250:,.0f}) +${sma_50 - sma_250:,.0f}（<1.5%）且持续下行，警惕死叉确认。"
                        f"50日斜率保护已暂缓激进加速仓位；{short_sym} 在确认死叉前维持 0%。"
                        if cross_state == "GOLDEN_CONVERGING"
                        else (
                            f"50日线高于250日线 +${sma_50 - sma_250:,.0f}（宏观牛市金叉完好）。"
                            f"40年回测 (1986–2026) 证明在金叉结构下做空 {short_sym} 胜率仅 46.4%（负期望值），因此系统严禁做空 ({short_sym} = 0%)。"
                            if is_golden_cross
                            else "50日线已跌破250日线（死叉确认），自动切换至熊市防御或顺势规则。"
                        )
                    )
                ),
            },
            {
                "id": "driver_velocity",
                "badge_en": "2. VELOCITY & RSI CEILING (S3 / S4)",
                "badge_zh": "2. 动量加速度与 RSI 止盈线 (S3 / S4)",
                "title_en": (
                    f"S3 Profit Ceiling Reached -> {alloc_str}"
                    if s3_profit_reached
                    else f"Velocity & Discount Rule -> {alloc_str}"
                ),
                "title_zh": (
                    f"S3 反弹触及止盈线 -> {alloc_str}"
                    if s3_profit_reached
                    else f"动量与折扣定位 -> {alloc_str}"
                ),
                "metric_value": f"dROC(5): {d_roc_5:+.2f}% | EMA(10): ${ema_10:,.0f} | RVol(10): {rvol_10:.1f}% | RSI(10): {rsi_10:.1f}",
                "why_en": (
                    f"S4 Vol-Gated Rebound Bridge Active ({alloc_str}): With Golden Cross intact, ^NDX (${c:,.2f}) reclaimed above 10D EMA (${ema_10:,.0f})"
                    f"{' and 20D SMA ($' + f'{sma_20:,.0f})' if c > sma_20 else ''} while 10D realized volatility calmed to {rvol_10:.1f}% (<= 52.0% guardrail). "
                    f"Instead of dropping to 0% {long_sym} in the 20D→250D air pocket, the bridge deploys {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym}."
                    if is_rebound_bridge
                    else (
                        f"Vol Guardrail Blocked Bridge ({alloc_str}): Price/momentum cleared 10D EMA (${ema_10:,.0f}), but 10D realized volatility is {rvol_10:.1f}% (> 52.0% crash ceiling), keeping 100% {cash_sym} safety."
                        if vol_blocked
                        else (
                            f"S3 Overextension Lock ({alloc_str}): After a {roc_5:+.2f}% 5-day move (dROC_5 {d_roc_5:+.2f}%), Wilder RSI(10) reached {rsi_10:.1f} (>= 48.0 S3 ceiling) "
                            f"underneath 20D SMA (${sma_20:,.0f}) and 250D SMA (${sma_250:,.0f}). Capital shifts cleanly to defensive reserves."
                            if s3_profit_reached
                            else (
                                f"Active rules [{active_ids}] set {alloc_str}: ^NDX is {ext_50:+.2f}% vs 50D SMA (${sma_50:,.0f}) and {ext_250:+.2f}% vs 250D SMA (${sma_250:,.0f}) "
                                f"with 5D velocity acceleration at {d_roc_5:+.2f}%, EMA_10 at ${ema_10:,.0f}, RVol_10 at {rvol_10:.1f}%, and RSI(10) at {rsi_10:.1f}."
                            )
                        )
                    )
                ),
                "why_zh": (
                    f"S4 金叉低波修复过渡桥激活 ({alloc_str})：宏观金叉下 ^NDX (${c:,.2f}) 站上 10日EMA (${ema_10:,.0f})"
                    f"{' 与 20日线 ($' + f'{sma_20:,.0f})' if c > sma_20 else ''}，且 10日波动率回落至 {rvol_10:.1f}% (<= 52.0%)。平滑配置 {int(long_pct)}% {long_sym} + {int(cash_pct)}% {cash_sym} 避免踏空。"
                    if is_rebound_bridge
                    else (
                        f"高波动门禁拦截 ({alloc_str})：虽已站上 10日EMA (${ema_10:,.0f})，但 RVol_10 达 {rvol_10:.1f}% (> 52.0% 防暴跌上限)，维持 100% {cash_sym} 避险。"
                        if vol_blocked
                        else (
                            f"S3 反弹止盈已触发 ({alloc_str})：经历强势反弹后 (dROC_5 {d_roc_5:+.2f}%)，Wilder RSI(10) 升至 {rsi_10:.1f}（>= 48.0 止盈上限），"
                            f"紧贴 20日线 (${sma_20:,.0f}) 与 250日线 (${sma_250:,.0f})，先落袋 100% {cash_sym}。"
                            if s3_profit_reached
                            else (
                                f"当前规则 [{active_ids}] 设定目标为 {alloc_str}：指数距50日线 {ext_50:+.2f}%、距250日线 {ext_250:+.2f}%，"
                                f"10日EMA ${ema_10:,.0f}，10日波动率 {rvol_10:.1f}%，dROC_5 {d_roc_5:+.2f}%，RSI(10) 为 {rsi_10:.1f}。"
                            )
                        )
                    )
                ),
            },
            {
                "id": "driver_seasonality",
                "badge_en": "3. TREND & VOLATILITY ALIGNMENT",
                "badge_zh": "3. 趋势结构与波动率共振校准",
                "title_en": "Multi-Regime Drawdown & Vol Gate",
                "title_zh": "回撤风险门控与波动缩放校准",
                "metric_value": f"Cross: {cross_state} | RVol10: {rvol_10:.1f}% | ^VXN: {vxn_lvl if vxn_lvl is not None else '--'}",
                "why_en": (
                    f"Live evaluation enforces {cross_state} trend gates and continuous volatility scaling against 250D (${sma_250:,.0f}) & 50D (${sma_50:,.0f}) baselines, pinning target weights cleanly at {alloc_str}."
                ),
                "why_zh": (
                    f"系统实时以 250日年线 (${sma_250:,.0f}) 与 50日均线 (${sma_50:,.0f}) 校验 {cross_state} 结构及波动率阈值，严格锁定当前方案 {alloc_str}。"
                ),
            },
            {
                "id": "driver_futures",
                "badge_en": "4. OVERNIGHT FUTURES TAPE (NQ=F)",
                "badge_zh": "4. 盘后/夜盘纳指期货验证 (NQ=F)",
                "title_en": "Live NQ=F vs. 20D/250D Breakout Watch",
                "title_zh": "实时 NQ=F 期货与 20/250日线突破监测",
                "metric_value": f"NQ=F {fut_price:,.2f} ({fut_chg:+.2f}% vs prior settle)",
                "why_en": (
                    f"Live NQ=F futures ({fut_price:,.2f}, {fut_chg:+.2f}%) are currently testing the 20D SMA (${sma_20:,.0f}). "
                    f"Current target remains {alloc_str}; if tomorrow's 15:50 EST cash index holds above 250D SMA (${sma_250:,.0f}), S1+S4 will upgrade to 60% {long_sym} + 40% {cash_sym}."
                ),
                "why_zh": (
                    f"纳指100期货 (NQ=F 现报 {fut_price:,.2f}, {fut_chg:+.2f}%) 正测试 20日均线 (${sma_20:,.0f}) 压力。"
                    f"当前标准目标保持 {alloc_str}；若明日 15:50 EST 纳指现货站稳 250日线 (${sma_250:,.0f}) 上方，S1+S4 将立即升级为 60% {long_sym} + 40% {cash_sym}。"
                ),
            },
        ],
        "news_note_en": (
            f"How News Fits Our Proposal: Today's allocation ({alloc_str}) is 100% governed by ^NDX price & RSI/SMA math so headlines never override risk guardrails. "
            f"The headlines below reflect current macro & sector catalysts:"
        ),
        "news_note_zh": (
            f"新闻与量化建议的关系：今日目标仓位（{alloc_str}）100% 由 ^NDX 价格、均线与 RSI 数学规则决定，确保全页建议绝对一致；"
            f"下方为实时拉取的宏观与纳指核心催化新闻摘要："
        ),
        "news_items": list(market_news or []),
    }


def build_beginner_decision_guide(
    regime: Dict[str, Any],
    market_news: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Assembles the complete Beginner Decision Guide payload from a regime evaluation."""
    mode = regime["strategy_mode"]
    v = regime["vehicles"]
    long_pct = float(regime["target_long_pct"])
    cash_pct = float(regime["target_cash_pct"])
    would_short = float(regime.get("would_allocate_short_pct", regime["target_short_pct"]))
    dual_cash_in_bear = max(0.0, 100.0 - would_short)
    mkt = str(regime.get("market") or "US").upper()
    etf_1x = "HXQ.TO / QQC.TO" if mkt == "CA" else "QQQ"
    cash_1x = "CASH.TO / CBIL.TO" if mkt == "CA" else "SGOV"

    dual_today_en = (
        f"{int(would_short)}% {v['short_etf']} + {int(dual_cash_in_bear)}% {v['cash_etf']}"
        if (long_pct == 0.0 and would_short > 0)
        else f"{int(long_pct)}% {v['long_etf']} + {int(cash_pct)}% {v['cash_etf']}"
    )
    gold_pct = float(regime.get("target_gold_pct") or 0.0)
    gold_sym = str(v.get("gold_etf") or ("CGL.TO" if mkt == "CA" else "GLD"))
    long_only_today_en = (
        f"{int(long_pct)}% {v['long_etf']} + {int(gold_pct)}% {gold_sym} + {int(cash_pct)}% {v['cash_etf']}"
        if gold_pct > 0
        else f"{int(long_pct)}% {v['long_etf']} + {int(cash_pct)}% {v['cash_etf']}"
    )
    core_1x_today_en = f"{int(long_pct)}% {etf_1x} + {int(cash_pct)}% {cash_1x}"

    return {
        "recommended_strategy": {
            "mode": mode,
            "badge_en": "DUAL ATTACK VS BALANCED SHIELD TRACKS" if mode == "TOO_BUSY_DUAL" else "SIDE-BY-SIDE STRATEGY TRACKS",
            "badge_zh": "激进双向 vs 稳健护盾双路线对比" if mode == "TOO_BUSY_DUAL" else "核心策略路线清晰对比",
            "title_en": (
                f"Aggressive Dual Attack ({v['long_etf']} + {v['short_etf']} + {v['cash_etf']}) — Bear Profit Enabled"
                if mode == "TOO_BUSY_DUAL"
                else (
                    f"Sleep-Well 1x Core ({etf_1x} + {cash_1x}) — Zero Leverage Decay"
                    if mode == "CORE_1X"
                    else f"Balanced Long-Only Shield ({v['long_etf']} + {v['cash_etf']}) — Zero Short-Squeeze Risk"
                )
            ),
            "title_zh": (
                f"激进双向攻击 ({v['long_etf']} + {v['short_etf']} + {v['cash_etf']}) — 允许熊市顺势做空"
                if mode == "TOO_BUSY_DUAL"
                else (
                    f"稳健 1倍基石 ({etf_1x} + {cash_1x}) — 零杠杆融资损耗"
                    if mode == "CORE_1X"
                    else f"稳健长多护盾 ({v['long_etf']} + {v['cash_etf']}) — 默认免轧空护航"
                )
            ),
            "why_en": f"Right now in Dual mode your plan is {dual_today_en}; in Long-Only Shield your plan is {long_only_today_en}.",
            "why_zh": f"按今日真实行情，激进双向模式建议 {dual_today_en}；稳健长多护盾建议 {long_only_today_en}。",
            "analogy_en": "Long-Only is a sailboat anchored in harbor (T-Bills) during storms; Dual Attack flips into reverse turbines to ride downhill waves too.",
            "analogy_zh": "稳健长多护盾是暴风雨时停进国债避风港收租；激进双向模式则是装上反推引擎，下坡浪头也能赚差价，但颠簸更大。",
            "aggressive_dual_track": {
                "mode": "TOO_BUSY_DUAL",
                "badge_en": "HIGHER RISK / HIGH UPSIDE",
                "badge_zh": "高风险 / 高弹性收益",
                "title_en": f"Dual Attack: {v['long_etf']} + {v['short_etf']} + {v['cash_etf']}",
                "title_zh": f"激进双向引擎：{v['long_etf']} + {v['short_etf']} + {v['cash_etf']}",
                "why_en": f"Includes {v['short_etf']} (3x inverse) in confirmed bear downtrends while keeping an RSI_10 >= 30 anti-squeeze floor.",
                "why_zh": f"在确诊熊市下跌时派出 {v['short_etf']} 反手做空获利，并内置 RSI_10 >= 30 防暴弹安全刹车。",
                "today_target_en": f"Today Target: {dual_today_en}",
                "today_target_zh": f"今日目标：{dual_today_en}",
            },
            "balanced_long_only_track": {
                "mode": "TOO_BUSY_LONG_ONLY",
                "badge_en": "DEFAULT RECOMMENDED",
                "badge_zh": "默认稳健首选",
                "title_en": f"Long-Only Shield: {v['long_etf']} + {v['cash_etf']}",
                "title_zh": f"稳健长多护盾：{v['long_etf']} + {v['cash_etf']}",
                "why_en": f"Never shorts! Parks in interest-earning {v['cash_etf']} during bear seasons to eliminate violent bear-rally whipsaws.",
                "why_zh": f"绝不做空！熊市全额躲进生息安全垫 {v['cash_etf']}，零轧空爆仓风险，省心度最高。",
                "today_target_en": f"Today Target: {long_only_today_en}",
                "today_target_zh": f"今日目标：{long_only_today_en}",
            },
            "core_1x_track": {
                "mode": "CORE_1X",
                "badge_en": "1X UNLEVERAGED",
                "badge_zh": "1倍无杠杆对照基准",
                "title_en": f"Sleep-Well 1x: {etf_1x} + {cash_1x}",
                "title_zh": f"稳健 1倍: {etf_1x} + {cash_1x}",
                "why_en": "Same 5-rule trend timing with zero 3x leverage swap drag or daily volatility compounding decay.",
                "why_zh": "相同 5 个信号引擎，但零借贷融资损耗，适合不想承受每日 3倍净值波动的资金。",
                "today_target_en": f"Today Target: {core_1x_today_en}",
                "today_target_zh": f"今日目标：{core_1x_today_en}",
            },
        },
        "execution_timeline_explainer": build_execution_timeline_explainer(),
        "action_verdict": _build_action_verdict(regime),
        "proposal_rationale": build_proposal_rationale(regime, market_news=market_news),
        "key_signals_checklist": _build_key_signals_checklist(regime["features"]),
    }
