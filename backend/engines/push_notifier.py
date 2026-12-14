"""
Discord Push Alert Dispatcher Module (PL-738 3-Channel High-Signal Action Architecture).
Dispatches 3 focused, actionable channels with live dynamic data integration:
1. Watchlist Right-Side Buy-In Alert (Live Watchlist + Custom Overrides + DCF MoS + Starter Cap)
2. Holdings Exit & Profit Guard (200D Falsification Floor, -7% Stop-Loss & Profit-Taking Target + P&L)
3. EOD Kanban 15:50 EST Signal (Daily Trading-Bell Verdict, Target Allocation & ^NDX Telemetry)
"""

import json
import logging
from typing import Dict, Any, List, Optional
import urllib.request
import urllib.error

logger = logging.getLogger(__name__)


def _serialize_config_payload(config: Any) -> Dict[str, Any]:
    """Helper used by push_alerts router to serialize PushAlertConfigDB cleanly."""
    return {
        "discord_webhook_url": config.discord_webhook_url or "",
        "is_discord_enabled": bool(config.is_discord_enabled),
        "enable_buy_alerts": bool(getattr(config, "enable_buy_alerts", True)),
        "enable_exit_alerts": bool(getattr(config, "enable_exit_alerts", True)),
        "enable_eod_kanban_alerts": bool(getattr(config, "enable_eod_kanban_alerts", True)),
        "eod_kanban_mode": getattr(config, "eod_kanban_mode", None) or "DAILY_1550",
        "eod_kanban_market": getattr(config, "eod_kanban_market", None) or "US",
        "last_eod_regime_hash": getattr(config, "last_eod_regime_hash", None),
        "enable_premarket_alerts": bool(getattr(config, "enable_premarket_alerts", True)),
        "premarket_mode": getattr(config, "premarket_mode", None) or "DAILY_0920",
        "premarket_market": getattr(config, "premarket_market", None) or "US",
        "last_premarket_dispatch_date": getattr(config, "last_premarket_dispatch_date", None),
        "active_strategy_profile": getattr(config, "active_strategy_profile", None) or "PRISM_SHIELD_2X",
        "updated_at": config.updated_at.isoformat() if config.updated_at else None,
    }


class DiscordNotifier:
    """Discord Webhook Push Notifier styled with Paper & Vermilion v2.0 signal accents."""

    DISCORD_COLOR_BUY_ZONE = 0x3D6B58       # Celadon Sage (Right-Side Entry)
    DISCORD_COLOR_DANGER_ZONE = 0xB84A27    # Terracotta Vermilion
    DISCORD_COLOR_SELL_DANGER = 0xB84A27    # Terracotta Vermilion Alias
    DISCORD_COLOR_FALSIFICATION = 0x96381B  # Deep Vermilion Seal (Cut-Loss)
    DISCORD_COLOR_EOD_KANBAN = 0xB57C14     # Warm Archival Ochre (EOD Decision)
    DISCORD_COLOR_MACRO_DIGEST = 0x24211D   # Warm Obsidian Ink (Legacy Fallback)
    DISCORD_COLOR_TEST = 0x24211D           # Warm Obsidian Ink

    @classmethod
    def send_discord_alert(
        cls,
        webhook_url: str,
        title: str,
        description: str,
        color: int = 0x3D6B58,
        fields: Optional[List[Dict[str, Any]]] = None,
        footer_text: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Dispatches a rich embed card to a Discord channel via HTTPS POST."""
        if not webhook_url or not webhook_url.startswith("https://discord.com/api/webhooks/"):
            return {"status": "error", "success": False, "error": "Invalid Discord Webhook URL format."}

        embed_payload = {
            "title": title,
            "description": description,
            "color": color,
            "fields": fields or [],
            "author": {
                "name": "Prism Loop Autonomous Workstation",
                "icon_url": "https://raw.githubusercontent.com/edzhangcan/ai-investment/main/frontend/public/favicon.svg",
            },
            "footer": {
                "text": footer_text or "Prism Loop • Multi-Spectrum Equity Intelligence",
                "icon_url": "https://raw.githubusercontent.com/edzhangcan/ai-investment/main/frontend/public/favicon.svg",
            },
            "timestamp": None,
        }

        body = json.dumps({
            "username": "Prism Loop Intelligence",
            "avatar_url": "https://raw.githubusercontent.com/edzhangcan/ai-investment/main/frontend/public/favicon.svg",
            "embeds": [embed_payload],
        }).encode("utf-8")

        req = urllib.request.Request(
            webhook_url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "PrismLoop-AlertDispatcher/3.0",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=8) as response:
                status_code = getattr(response, "status", None)
                if status_code is None and hasattr(response, "getcode"):
                    status_code = response.getcode()
                if status_code is None:
                    status_code = 200

                if status_code in (200, 204):
                    return {"status": "ok", "success": True, "status_code": status_code}
                return {"status": "error", "success": False, "status_code": status_code}
        except urllib.error.HTTPError as e:
            logger.error(f"Discord Webhook HTTP Error: {e.code} - {e.reason}")
            return {"status": "error", "success": False, "error": f"HTTP {e.code}: {e.reason}"}
        except Exception as e:
            logger.error(f"Failed to dispatch Discord webhook alert: {e}")
            return {"status": "error", "success": False, "error": str(e)}

    @staticmethod
    def _load_ticker_overrides(session: Any) -> Dict[str, Dict[str, Any]]:
        """Loads saved custom per-ticker overrides from ValuationAlertSettingsDB safely."""
        try:
            from sqlmodel import select
            from backend.models.db_models import ValuationAlertSettingsDB

            rec = session.exec(select(ValuationAlertSettingsDB)).first()
            if rec and rec.ticker_overrides_json:
                parsed = json.loads(rec.ticker_overrides_json)
                if isinstance(parsed, dict):
                    return parsed
        except Exception as exc:
            logger.debug(f"Could not load ticker overrides: {exc}")
        return {}

    @classmethod
    def send_bundled_buy_alert(
        cls,
        webhook_url: str,
        buy_stocks: Optional[List[Dict[str, Any]]] = None,
        lang: str = "en",
        is_test: bool = False,
    ) -> Dict[str, Any]:
        """
        Channel 1: Watchlist Right-Side Buy-In Alert.
        Includes live quotes, target buy price (respecting custom overrides),
        DCF Margin of Safety %, batting zone status, and 2%-4% starter sizing hint.
        Never sends fabricated sample tickers when `is_test=False`.
        """
        from backend.data_sources.data_provider import DataProviderManager
        from sqlmodel import Session, select
        from backend.database import engine
        from backend.models.db_models import UserWatchlistDB

        stocks = list(buy_stocks) if buy_stocks is not None else None

        if stocks is None:
            stocks = []
            try:
                from backend.services.alert_engine import PriceAlertEngine
                from backend.engines.pricing_engine import PricingEngine

                with Session(engine) as session:
                    overrides = cls._load_ticker_overrides(session)
                    watchlist_items = session.exec(
                        select(UserWatchlistDB).where(UserWatchlistDB.bucket == "WATCHLIST")
                    ).all()
                    for item in watchlist_items:
                        s_data = DataProviderManager.get_stock_data(item.symbol)
                        if not s_data.get("is_valid"):
                            continue
                        curr_price = float(s_data.get("current_price", 0.0))
                        pricing_eval = PricingEngine.evaluate_pricing_and_entry_zone(s_data)
                        dcf_val = float(pricing_eval.get("dcf_fair_value") or 0.0)
                        ceiling = float(pricing_eval.get("ideal_buy_range_max") or 0.0)
                        sym_key = item.symbol.upper().strip()
                        override_buy = overrides.get(sym_key, {}).get("target_buy")
                        target_buy = (
                            float(override_buy)
                            if override_buy
                            else float(item.target_buy_price)
                            if item.target_buy_price
                            else (round(ceiling * 0.95, 2) if ceiling > 0 else round(curr_price * 0.90, 2))
                        )

                        trend_eval = PriceAlertEngine.evaluate_symbol_trend_temperature(s_data)
                        is_right_side = trend_eval.get("is_right_side", False)
                        trend_state = trend_eval.get("state", "WARM")

                        if curr_price > 0 and curr_price <= target_buy and is_right_side:
                            discount = round(((target_buy - curr_price) / target_buy) * 100, 1) if target_buy > 0 else 0.0
                            mos_pct = round(((dcf_val - curr_price) / dcf_val) * 100, 1) if dcf_val > 0 else None
                            stocks.append({
                                "symbol": item.symbol,
                                "company_name": s_data.get("company_name", item.company_name),
                                "current_price": curr_price,
                                "target_buy_price": target_buy,
                                "dcf_fair_value": round(dcf_val, 2) if dcf_val > 0 else None,
                                "mos_pct": mos_pct,
                                "discount_pct": max(0.0, discount),
                                "currency": s_data.get("currency", "USD"),
                                "trend_state": trend_state,
                                "batting_zone": "RIGHT_SIDE",
                                "starter_cap": "2.0%–4.0%",
                            })
            except Exception as e:
                logger.debug(f"Error scanning watchlist for buy alert: {e}")

        if not stocks:
            if not is_test:
                return {
                    "status": "skipped",
                    "success": True,
                    "skipped": True,
                    "reason": "No watchlist stocks currently in Right-Side Buy Zone",
                }
            # Test-only labeled preview payload
            for sym, default_px in [("NVDA", 132.0), ("SHOP.TO", 118.0)]:
                s_data = DataProviderManager.get_stock_data(sym)
                p = float(s_data.get("current_price", default_px)) if s_data.get("is_valid") else default_px
                target = round(p * 1.06, 2)
                dcf = round(p * 1.22, 2)
                stocks.append({
                    "symbol": sym,
                    "company_name": s_data.get("company_name", sym),
                    "current_price": p,
                    "target_buy_price": target,
                    "dcf_fair_value": dcf,
                    "mos_pct": 18.0,
                    "discount_pct": 5.7,
                    "currency": s_data.get("currency", "USD"),
                    "trend_state": "WARM",
                    "batting_zone": "RIGHT_SIDE",
                    "starter_cap": "2.0%–4.0%",
                })

        stocks = stocks[:4]
        preview_prefix = "[TEST PREVIEW] " if is_test else ""
        preview_prefix_zh = "[测试预览] " if is_test else ""

        if lang == "zh":
            title = f"{preview_prefix_zh}🎯 自选股右侧买点通知 ({len(stocks)} 只标的)"
            description = (
                "以下自选股已进入目标买入区，且技术面确认处于**右侧安全击球区 (WARM/HOT)**，"
                "可前往工作站仓位规划页计算精确股数：\n"
            )
            fields = []
            for s in stocks:
                dcf_line = f" | DCF 公允价 `${s['dcf_fair_value']}` (安全边际 `{s['mos_pct']}%`)" if s.get("dcf_fair_value") else ""
                fields.append({
                    "name": f"{s['company_name']} (${s['symbol']})",
                    "value": (
                        f"• 现价 `${s['current_price']} {s.get('currency', '')}` vs 目标买入 `${s['target_buy_price']}` (折价 `{s['discount_pct']}%`){dcf_line}\n"
                        f"• 趋势温度: `🎯 右侧击球区 ({s.get('trend_state', 'WARM')})` · 建议试仓上限: `{s.get('starter_cap', '2.0%–4.0%')}`"
                    ),
                    "inline": False,
                })
        else:
            title = f"{preview_prefix}🎯 WATCHLIST RIGHT-SIDE BUY-IN ({len(stocks)} Stocks Ready)"
            description = (
                "Monitored Watchlist stocks have reached their **Target Buy Threshold** with **confirmed Right-Side Momentum (WARM/HOT)**. "
                "Open Portfolio & Ledger (`?tab=portfolio`) to log execution & review sizing:\n"
            )
            fields = []
            for s in stocks:
                dcf_line = f" | DCF `${s['dcf_fair_value']}` (`{s['mos_pct']}%` MoS)" if s.get("dcf_fair_value") else ""
                fields.append({
                    "name": f"{s['company_name']} (${s['symbol']})",
                    "value": (
                        f"• Live `${s['current_price']} {s.get('currency', '')}` vs Buy Target `${s['target_buy_price']}` (`-{s['discount_pct']}%`){dcf_line}\n"
                        f"• Trend: `🎯 Right-Side ({s.get('trend_state', 'WARM')})` · Starter Cap: `{s.get('starter_cap', '2.0%–4.0%')}`"
                    ),
                    "inline": False,
                })

        return cls.send_discord_alert(
            webhook_url=webhook_url,
            title=title,
            description=description,
            color=cls.DISCORD_COLOR_BUY_ZONE,
            fields=fields,
            footer_text="Prism Loop • Channel 1: Watchlist Right-Side Buy-In",
        )

    @classmethod
    def send_sell_danger_alert(
        cls,
        webhook_url: str,
        sell_stocks: Optional[List[Dict[str, Any]]] = None,
        lang: str = "en",
        is_test: bool = False,
    ) -> Dict[str, Any]:
        """
        Channel 2: Holdings Exit & Profit Guard Alert.
        Scans owned `HOLDING` items across ALL 3 exit rules:
          1. Thesis Falsification Floor breach (< 200D SMA * 0.97)
          2. Hard Stop-Loss breach (<= -7.0% from buy-in cost basis)
          3. Profit-Taking Target reached (>= custom/override target_sell)
        Includes owned shares, avg cost, and unrealized P&L. Never sends fake tickers in live mode.
        """
        from backend.data_sources.data_provider import DataProviderManager

        stocks = list(sell_stocks) if sell_stocks is not None else None

        if stocks is None:
            stocks = []
            try:
                from sqlmodel import Session, select
                from backend.database import engine
                from backend.models.db_models import UserWatchlistDB

                with Session(engine) as session:
                    overrides = cls._load_ticker_overrides(session)
                    holdings_items = session.exec(
                        select(UserWatchlistDB).where(UserWatchlistDB.bucket == "HOLDING")
                    ).all()
                    for item in holdings_items:
                        s_data = DataProviderManager.get_stock_data(item.symbol)
                        if not s_data.get("is_valid"):
                            continue
                        curr_p = float(s_data.get("current_price", 0.0))
                        if curr_p <= 0:
                            continue
                        from backend.services.alert_engine import PriceAlertEngine

                        sma200 = float(s_data.get("two_hundred_day_sma") or 0.0)
                        sma50 = float(s_data.get("fifty_day_sma") or 0.0)
                        buy_in = float(item.buy_in_price) if item.buy_in_price else None
                        adaptive = PriceAlertEngine.compute_adaptive_falsification_floor(
                            current_price=curr_p,
                            sma_50=sma50,
                            sma_200=sma200,
                            buy_in_price=buy_in,
                            atr_14=float(s_data.get("atr_14") or 0.0),
                            rsi_14=float(s_data.get("rsi_14") or 0.0),
                            vol_ratio=float(s_data.get("vol_ratio_5d_20d") or 1.0),
                        )
                        falsification_floor = float(adaptive.get("falsification_floor") or 0.0)
                        shares = float(item.shares_held) if item.shares_held else None
                        sym_key = item.symbol.upper().strip()
                        override_sell = overrides.get(sym_key, {}).get("target_sell")
                        target_sell = (
                            float(override_sell)
                            if override_sell
                            else float(item.target_sell_price)
                            if item.target_sell_price
                            else None
                        )

                        pnl_pct = round(((curr_p - buy_in) / buy_in) * 100, 2) if buy_in and buy_in > 0 else None
                        pnl_usd = round((curr_p - buy_in) * shares, 2) if (buy_in and shares) else None

                        trigger_type = None
                        trigger_price = None
                        reason_en = ""
                        reason_zh = ""
                        action_en = ""

                        is_hard_stop = bool(buy_in and pnl_pct is not None and pnl_pct <= -7.0 and (sma200 <= 0 or curr_p >= sma200 * 0.97))
                        if is_hard_stop:
                            stop_px = round(buy_in * 0.93, 2)
                            trigger_type = "STOP_LOSS"
                            trigger_price = stop_px
                            reason_en = f"Drawdown hit {pnl_pct}% (<= -7.0% hard stop floor ${stop_px})."
                            reason_zh = f"持仓回撤达 {pnl_pct}%（触及 -7.0% 硬止损线 ${stop_px}）。"
                            action_en = "⚠️ EXECUTE HARD -7% STOP-LOSS"
                        elif falsification_floor > 0 and curr_p < falsification_floor:
                            breakdown = round(((falsification_floor - curr_p) / falsification_floor) * 100, 2)
                            trigger_type = "FALSIFICATION"
                            trigger_price = falsification_floor
                            reason_en = f"Breached adaptive exit floor (${falsification_floor}, -{breakdown}%)."
                            reason_zh = f"跌破量化证伪底线 (${falsification_floor}, -{breakdown}%)。"
                            action_en = "🚨 MANDATORY CUT-LOSS EXIT (Never average down)"
                        elif target_sell and target_sell > 0 and curr_p >= target_sell:
                            gain_above = round(((curr_p - target_sell) / target_sell) * 100, 2)
                            trigger_type = "PROFIT_TARGET"
                            trigger_price = target_sell
                            reason_en = f"Reached custom Profit-Taking Target (${target_sell}, +{gain_above}%)."
                            reason_zh = f"到达预设止盈目标价 (${target_sell}, +{gain_above}%)。"
                            action_en = "💰 TRIM / TAKE PROFIT AT TARGET"

                        if trigger_type:
                            stocks.append({
                                "symbol": item.symbol,
                                "company_name": s_data.get("company_name", item.company_name),
                                "current_price": curr_p,
                                "falsification_floor": trigger_price,
                                "trigger_type": trigger_type,
                                "shares_held": shares,
                                "buy_in_price": buy_in,
                                "pnl_pct": pnl_pct,
                                "pnl_usd": pnl_usd,
                                "breakdown_pct": abs(round(((trigger_price - curr_p) / max(0.01, trigger_price)) * 100, 2)),
                                "currency": s_data.get("currency", "USD"),
                                "risk_reason_zh": reason_zh,
                                "risk_reason_en": reason_en,
                                "suggested_action": action_en,
                            })
            except Exception as e:
                logger.debug(f"Error scanning holdings for exit alert: {e}")

        if not stocks:
            if not is_test:
                return {
                    "status": "skipped",
                    "success": True,
                    "skipped": True,
                    "reason": "No owned holdings currently triggered exit, stop-loss, or profit target",
                }
            for sym, default_px, trig in [("INTC", 24.0, "FALSIFICATION"), ("NVDA", 148.0, "PROFIT_TARGET")]:
                s_data = DataProviderManager.get_stock_data(sym)
                p = float(s_data.get("current_price", default_px)) if s_data.get("is_valid") else default_px
                trig_px = round(p * (1.06 if trig == "FALSIFICATION" else 0.96), 2)
                stocks.append({
                    "symbol": sym,
                    "company_name": s_data.get("company_name", sym),
                    "current_price": p,
                    "falsification_floor": trig_px,
                    "trigger_type": trig,
                    "shares_held": 25.0,
                    "buy_in_price": round(p * 1.09, 2) if trig == "FALSIFICATION" else round(p * 0.78, 2),
                    "pnl_pct": -8.2 if trig == "FALSIFICATION" else 28.2,
                    "pnl_usd": -55.0 if trig == "FALSIFICATION" else 814.0,
                    "breakdown_pct": 5.7,
                    "currency": s_data.get("currency", "USD"),
                    "risk_reason_zh": "跌破 200日均线离场底线" if trig == "FALSIFICATION" else "到达止盈目标价位",
                    "risk_reason_en": "Breached 200D SMA exit floor" if trig == "FALSIFICATION" else "Reached profit-taking target",
                    "suggested_action": "🚨 MANDATORY CUT-LOSS EXIT" if trig == "FALSIFICATION" else "💰 TRIM / TAKE PROFIT AT TARGET",
                })

        stocks = stocks[:4]
        preview_prefix = "[TEST PREVIEW] " if is_test else ""
        preview_prefix_zh = "[测试预览] " if is_test else ""

        if lang == "zh":
            title = f"{preview_prefix_zh}🚨 持仓离场与止盈守护提醒 ({len(stocks)} 只持仓触发)"
            description = "持仓监控引擎检测到以下已持仓股票触发保护底线或止盈目标：\n"
            fields = []
            for s in stocks:
                pos_meta = ""
                if s.get("shares_held") is not None and s.get("buy_in_price") is not None:
                    pnl_str = f"{s['pnl_pct']:+.2f}%" if s.get("pnl_pct") is not None else "--"
                    usd_str = f" (${s['pnl_usd']:+,.2f})" if s.get("pnl_usd") is not None else ""
                    pos_meta = f"\n• 持仓概况: `{s['shares_held']} 股` · 成本 `${s['buy_in_price']}` · 浮盈亏 `{pnl_str}{usd_str}`"
                fields.append({
                    "name": f"{s['company_name']} (${s['symbol']}) — 现价 ${s['current_price']} {s.get('currency', '')}",
                    "value": (
                        f"• 触发阈值: `${s['falsification_floor']} {s.get('currency', '')}` (`{s.get('trigger_type', 'FALSIFICATION')}`)"
                        f"{pos_meta}\n• 触发原因: {s.get('risk_reason_zh')}\n• 执行纪律: **{s['suggested_action']}**"
                    ),
                    "inline": False,
                })
        else:
            title = f"{preview_prefix}🚨 HOLDINGS EXIT & PROFIT GUARD ({len(stocks)} Position Alerts)"
            description = "Portfolio defense monitor detected owned holdings breaching an exit guardrail or reaching a profit-taking ceiling:\n"
            fields = []
            for s in stocks:
                pos_meta = ""
                if s.get("shares_held") is not None and s.get("buy_in_price") is not None:
                    pnl_str = f"{s['pnl_pct']:+.2f}%" if s.get("pnl_pct") is not None else "--"
                    usd_str = f" (${s['pnl_usd']:+,.2f})" if s.get("pnl_usd") is not None else ""
                    pos_meta = f"\n• Position: `{s['shares_held']} sh` @ `${s['buy_in_price']}` · P&L `{pnl_str}{usd_str}`"
                fields.append({
                    "name": f"{s['company_name']} (${s['symbol']}) — Live ${s['current_price']} {s.get('currency', '')}",
                    "value": (
                        f"• Trigger Level: `${s['falsification_floor']} {s.get('currency', '')}` (`{s.get('trigger_type', 'FALSIFICATION')}`)"
                        f"{pos_meta}\n• Factor: {s.get('risk_reason_en')}\n• Required Action: **{s['suggested_action']}**"
                    ),
                    "inline": False,
                })

        has_cutloss = any(s.get("trigger_type") in ("FALSIFICATION", "STOP_LOSS") for s in stocks)
        embed_color = cls.DISCORD_COLOR_FALSIFICATION if has_cutloss else cls.DISCORD_COLOR_SELL_DANGER
        return cls.send_discord_alert(
            webhook_url=webhook_url,
            title=title,
            description=description,
            color=embed_color,
            fields=fields,
            footer_text="Prism Loop • Channel 2: Holdings Exit & Profit Guard",
        )

    @classmethod
    def send_eod_kanban_alert(
        cls,
        webhook_url: str,
        market: str = "US",
        lang: str = "en",
        is_test: bool = False,
        strategy_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Channel 3: EOD Kanban 15:50 EST Systematic Signal Alert.
        Evaluates live `^NDX` 15:50 EST state and pushes target allocation (US/CA/BOTH),
        key telemetry (`50D/250D SMA`, `10D EMA`, `RVol_10`, `RSI`), and active `S1–S7` rule(s).
        """
        from backend.engines.too_busy_engine import TooBusyEngine

        eff_profile = (strategy_profile or "PRISM_SHIELD_2X").strip().upper()
        mkt_clean = (market or "US").strip().upper()
        target_markets = ["US", "CA"] if mkt_clean == "BOTH" else (["CA"] if mkt_clean == "CA" else ["US"])

        regimes: List[Dict[str, Any]] = []
        for m in target_markets:
            regimes.append(
                TooBusyEngine.evaluate_live_regime(
                    strategy_profile=eff_profile,
                    strategy_mode="TOO_BUSY_LONG_ONLY",
                    market=m,
                    lang=lang,
                    use_live=not is_test,
                )
            )

        primary = regimes[0]
        feat = primary.get("features", {})
        guide = primary.get("beginner_decision_guide", {})
        verdict = guide.get("verdict", {})
        active_subs = [
            s for s in primary.get("sub_strategies", [])
            if s.get("status") in ("ACTIVE", "ACTIVE_TRIM")
        ]

        preview_prefix = "[TEST PREVIEW] " if is_test else ""
        preview_prefix_zh = "[测试预览] " if is_test else ""

        fields: List[Dict[str, Any]] = []
        prof_lbl = (primary.get("strategy_profile_label_zh" if lang == "zh" else "strategy_profile_label_en") or eff_profile)
        for r in regimes:
            v = r.get("vehicles", {})
            long_etf = v.get("long_etf", "QLD")
            gold_etf = v.get("gold_etf", "GLD")
            cash_etf = v.get("cash_etf", "SGOV")
            short_etf = v.get("short_etf", "SQQQ")
            gold_pct = float(r.get("target_gold_pct") or 0)
            mkt_tag = r.get("market", "US")
            dual_note = (
                f" (Dual mode short signal: `{r.get('would_allocate_short_pct', 0)}% {short_etf}`)"
                if r.get("would_allocate_short_pct", 0) > 0
                else ""
            )
            gold_part = f" · **`{gold_pct:g}%` {gold_etf}**" if gold_pct > 0 else f" · `0%` {gold_etf}"
            fields.append({
                "name": f"{'目标配置权重' if lang == 'zh' else 'Target Weights'} [{mkt_tag} · {prof_lbl}]",
                "value": (
                    f"**`{r.get('target_long_pct', 0)}%` {long_etf}**"
                    f"{gold_part} · "
                    f"**`{r.get('target_cash_pct', 100)}%` {cash_etf}**"
                    f"{dual_note}"
                ),
                "inline": False,
            })

        sma50 = feat.get("sma_50", "--")
        sma250 = feat.get("sma_250", "--")
        ema10 = feat.get("ema_10", "--")
        rvol10 = feat.get("rvol_10_pct", "--")
        rsi10 = feat.get("rsi_10", "--")
        close_px = feat.get("current_close", "--")

        fields.append({
            "name": "^NDX 实时尾盘体检 Telemetry" if lang == "zh" else "^NDX Live Telemetry",
            "value": (
                f"Close: `{close_px}` | 50D SMA: `{sma50}` | 250D SMA: `{sma250}`\n"
                f"10D EMA: `{ema10}` | RVol(10D): `{rvol10}%` | RSI(10): `{rsi10}`"
            ),
            "inline": False,
        })

        if active_subs:
            active_summary = ", ".join(
                f"{s.get('id')}: {s.get('name_zh' if lang == 'zh' else 'name_en')}"
                for s in active_subs
            )
        else:
            active_summary = (
                "100% 国债现金护盾 (今日无进攻规则触发)"
                if lang == "zh"
                else "100% T-Bill Cash Shield (No attack sub-strategy triggered)"
            )
        fields.append({
            "name": "今日生效策略 (Applicable Strategy)" if lang == "zh" else "Applicable Sub-Strategy",
            "value": active_summary,
            "inline": False,
        })

        if lang == "zh":
            title = f"{preview_prefix_zh}⏱️ 尾盘看板 15:50 EST 信号: {verdict.get('badge_zh') or primary.get('regime_label_zh')}"
            description = (
                f"**结论**: {verdict.get('headline_zh') or primary.get('regime_label_zh')}\n"
                f"**操作时段**: 美东 15:50–16:00 收盘前调仓（隔夜持有 · 100% 豁免 PDT）"
            )
        else:
            title = f"{preview_prefix}⏱️ EOD KANBAN 15:50 EST: {verdict.get('badge_en') or primary.get('regime_label_en')}"
            description = (
                f"**Verdict**: {verdict.get('headline_en') or primary.get('regime_label_en')}\n"
                f"**Execution Window**: `15:50–16:00 EST` closing bell rebalance (Overnight hold · PDT-exempt)"
            )

        color = (
            cls.DISCORD_COLOR_BUY_ZONE
            if primary.get("target_long_pct", 0) > 0
            else cls.DISCORD_COLOR_EOD_KANBAN
        )
        return cls.send_discord_alert(
            webhook_url=webhook_url,
            title=title,
            description=description,
            color=color,
            fields=fields,
            footer_text="Prism Loop • Channel 3: EOD Kanban 15:50 EST Signal",
        )

    @classmethod
    def send_premarket_briefing_alert(
        cls,
        webhook_url: str,
        market: str = "US",
        lang: str = "en",
        is_test: bool = False,
        briefing_override: Optional[Dict[str, Any]] = None,
        strategy_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Channel 4: Pre-Market Kanban 09:20 EST Briefing Alert.
        Dispatches overnight Asia/Europe/NQ=F pulse, 0-100 Pre-Market Temperature,
        TQQQ/TQQQ.TO & Holdings predicted intraday ranges, Stand-Down status, and today's calendar.
        """
        from backend.engines.pre_market_engine import PreMarketEngine

        mkt_clean = (market or "US").strip().upper()
        target_markets = ["US", "CA"] if mkt_clean == "BOTH" else (["CA"] if mkt_clean == "CA" else ["US"])

        eff_profile = (strategy_profile or "PRISM_SHIELD_2X").strip().upper()
        if briefing_override is not None:
            briefings = [briefing_override]
        else:
            briefings = [
                PreMarketEngine.generate_pre_market_briefing(
                    market=m,
                    lang=lang,
                    use_live=not is_test,
                    strategy_profile=eff_profile,
                )
                for m in target_markets
            ]

        primary = briefings[0]
        temp = primary.get("temperature", {})
        stand_down = primary.get("stand_down", {})
        thesis = primary.get("daily_thesis", {})
        nq_sess = primary.get("nq_sessions", {})
        asia_chg = nq_sess.get("asia", {}).get("change_pct", 0.0)
        eu_chg = nq_sess.get("europe", {}).get("change_pct", 0.0)
        us_pre_chg = nq_sess.get("us_pre", {}).get("change_pct", 0.0)
        vp = nq_sess.get("volume_profile", {})

        preview_prefix = "[TEST PREVIEW] " if is_test else ""
        preview_prefix_zh = "[测试预览] " if is_test else ""

        fields: List[Dict[str, Any]] = []
        fields.append({
            "name": "隔夜全球交接 & NQ=F 关键位" if lang == "zh" else "Overnight Global Handoff & NQ=F Levels",
            "value": (
                f"Asia: `{asia_chg:+.2f}%` · Europe: `{eu_chg:+.2f}%` · US Pre: `{us_pre_chg:+.2f}%`\n"
                f"Sweep: `{nq_sess.get('sweep_status', 'N/A')}`\n"
                f"POC: `{vp.get('poc')}` · VAH: `{vp.get('vah')}` · VAL: `{vp.get('val')}` · VWAP: `{vp.get('vwap_5d')}`"
            ),
            "inline": False,
        })

        for br in briefings:
            ranges = br.get("asset_ranges", [])
            if not ranges:
                continue
            tqqq_r = ranges[0]
            lines = [
                f"**`{tqqq_r['symbol']}`** `{tqqq_r['ref_price']}` ({tqqq_r['overnight_gap_pct']:+.2f}% | `{tqqq_r['gap_sigma']}σ`) → "
                f"Range **`{tqqq_r['expected_low']} – {tqqq_r['expected_high']}`** (Stress `{tqqq_r['stress_low']}..{tqqq_r['stretch_high']}`)"
            ]
            for h in ranges[1:5]:
                flag_txt = f" · ⚠️ `{h['status_flag']}`" if h.get("status_flag") != "NORMAL_RANGE" else ""
                floor_txt = f" | Floor `{h['falsification_floor']}`" if h.get("falsification_floor") else ""
                earn_txt = f" | Earn `{h['days_to_earnings']}d`" if h.get("days_to_earnings") is not None and h["days_to_earnings"] <= 5 else ""
                lines.append(
                    f"• **`{h['symbol']}`** `{h['ref_price']}` ({h['overnight_gap_pct']:+.2f}%) → "
                    f"`{h['expected_low']}–{h['expected_high']}`{floor_txt}{earn_txt}{flag_txt}"
                )
            gold_st = br.get("gold_trend_status") or {}
            if gold_st:
                g_txt = (
                    f"Gold Gate (`{gold_st.get('symbol', 'GLD')}`): "
                    f"`{'ON' if gold_st.get('trend_on') else 'OFF'}` "
                    f"(Target `{gold_st.get('target_gold_pct', 0)}%`)"
                )
                lines.append(g_txt)
            fields.append({
                "name": f"{'盘前波幅预测' if lang == 'zh' else 'Predicted Intraday Ranges'} [{br.get('market', 'US')} · {br.get('strategy_profile') or eff_profile}]",
                "value": "\n".join(lines),
                "inline": False,
            })

        today_evs = [e for e in primary.get("calendar_events", []) if e.get("is_today")]
        if today_evs:
            ev_lines = [
                f"• `{e['time_et']} ET` [{e['country']}/{e['impact']}] {e['title']}"
                for e in today_evs[:4]
            ]
            cal_val = "\n".join(ev_lines)
        else:
            cal_val = "今日无高/中风险宏观数据发布" if lang == "zh" else "No High/Medium USD/CAD macro releases today"
        fields.append({
            "name": "今日宏观日程 (ET)" if lang == "zh" else "Today's Macro Calendar (ET)",
            "value": cal_val,
            "inline": False,
        })

        risks = primary.get("risks", [])
        if risks:
            r_lines = [
                f"• {r.get('title_zh' if lang == 'zh' else 'title_en', '')}"
                for r in risks[:3]
            ]
            fields.append({
                "name": "核心盘前风险提醒" if lang == "zh" else "Key Pre-Market Risks",
                "value": "\n".join(r_lines),
                "inline": False,
            })

        score = temp.get("score", 50.0)
        sd_level = stand_down.get("level", "NORMAL")
        if lang == "zh":
            title = f"{preview_prefix_zh}🌅 盘前汇总 09:20 EST · 温度 {score}/100 ({temp.get('label_zh', '')})"
            description = (
                f"**今日剧本**: {thesis.get('bias_zh', '')}\n"
                f"**警戒等级**: `{sd_level}` — {stand_down.get('reasons_zh', [''])[0]}\n"
                f"**证伪底线**: {thesis.get('invalidation_rule_zh', '')}"
            )
        else:
            title = f"{preview_prefix}🌅 PRE-MARKET KANBAN 09:20 EST · Temp {score}/100 ({temp.get('label_en', '')})"
            description = (
                f"**Daily Bias**: {thesis.get('bias_en', '')}\n"
                f"**Stand-Down Gate**: `{sd_level}` — {stand_down.get('reasons_en', [''])[0]}\n"
                f"**Invalidation**: {thesis.get('invalidation_rule_en', '')}"
            )

        if sd_level == "STAND_DOWN" or temp.get("state") in ("FREEZE", "HOT"):
            color = cls.DISCORD_COLOR_DANGER_ZONE
        elif temp.get("state") == "WARM" and sd_level == "NORMAL":
            color = cls.DISCORD_COLOR_BUY_ZONE
        else:
            color = cls.DISCORD_COLOR_EOD_KANBAN

        return cls.send_discord_alert(
            webhook_url=webhook_url,
            title=title,
            description=description,
            color=color,
            fields=fields,
            footer_text="Prism Loop • Channel 4: Pre-Market Kanban 09:20 EST Briefing",
        )

    @classmethod
    def test_discord_connection(cls, webhook_url: str, lang: str = "en") -> Dict[str, Any]:
        """Sends an instant test embed verifying Discord connectivity and the 4 active alert channels."""
        if lang == "zh":
            title = "Discord Webhook 通道关联成功!"
            description = (
                "您的 Discord 频道已成功关联 **Prism Loop 智能投研工作站**。\n\n"
                "系统将为您精准推送 4 大高信噪比决策提醒：\n"
                "1. **自选股右侧买点汇总**（价格落入买入区 + 右侧趋势确认 + DCF 安全边际）\n"
                "2. **持仓离场与止盈守护**（200D 证伪底线 / -7% 硬止损 / 止盈目标 + 盈亏明细）\n"
                "3. **尾盘看板 15:50 EST 信号**（美股/加股目标仓位 + `^NDX` 波动与均线体检）\n"
                "4. **盘前汇总 09:20 EST 简报**（全球隔夜温度 + TQQQ/持仓日内预测区间 + 日历风控）"
            )
            fields = [
                {"name": "通道状态", "value": "已激活就绪", "inline": True},
                {"name": "通道类型", "value": "Discord Webhook", "inline": True},
                {"name": "推送架构", "value": "4 通道高信噪比执行", "inline": True},
            ]
        else:
            title = "Discord Webhook Connected Successfully!"
            description = (
                "Your Discord channel is connected to **Prism Loop Autonomous Workstation**.\n\n"
                "Configured for 4 high-signal action alerts:\n"
                "1. **Watchlist Right-Side Buy-In** (Buy Zone + Right-Side Trend + DCF Margin of Safety)\n"
                "2. **Holdings Exit & Profit Guard** (200D Falsification Floor, -7% Stop-Loss & Profit Targets)\n"
                "3. **EOD Kanban 15:50 EST Signal** (Target US/CA Allocations & `^NDX` Telemetry)\n"
                "4. **Pre-Market Kanban 09:20 EST** (Global Temp, TQQQ & Holdings Ranges & Calendar Risks)"
            )
            fields = [
                {"name": "Status", "value": "Active & Ready", "inline": True},
                {"name": "Channel Type", "value": "Discord Webhook", "inline": True},
                {"name": "Alert Suite", "value": "4 Action Channels", "inline": True},
            ]

        return cls.send_discord_alert(
            webhook_url=webhook_url,
            title=title,
            description=description,
            color=cls.DISCORD_COLOR_TEST,
            fields=fields,
            footer_text="Prism Loop • Multi-Spectrum Equity Intelligence",
        )


    @classmethod
    def send_portfolio_risk_alert(
        cls,
        webhook_url: str,
        budget: Dict[str, Any],
        lang: str = "en",
    ) -> Dict[str, Any]:
        """Dispatches Unified Family Barbell & Effective Beta Risk Guardrail breach alert."""
        breaches = budget.get("breaches") or []
        if not breaches:
            return {"status": "skipped", "success": True, "skipped": True}

        lines = [f"• {b.get('message_zh' if lang == 'zh' else 'message_en', '')}" for b in breaches[:5]]
        title = (
            f"🚨 家族组合杠铃风控超限预警 ({len(breaches)} 项)"
            if lang == "zh"
            else f"🚨 Family Barbell & Beta Guardrail Breach ({len(breaches)})"
        )
        fields = [
            {
                "name": "有效纳指 Beta" if lang == "zh" else "Effective ^NDX Beta",
                "value": f"`{budget.get('effective_ndx_beta', 0)}x` (Cap `{budget.get('beta_cap', 2.0)}x`)",
                "inline": True,
            },
            {
                "name": "卫星个股总占比" if lang == "zh" else "Satellite Share",
                "value": f"`{budget.get('satellite_weight_pct', 0)}%` (Cap `{budget.get('satellite_cap_pct', 20)}%`)",
                "inline": True,
            },
            {
                "name": "1.5σ 日波动预算" if lang == "zh" else "1.5σ Daily CAD Risk",
                "value": f"`${budget.get('projected_1_5sigma_cad', 0):,.2f}` (`{budget.get('projected_1_5sigma_pct', 0)}%`)",
                "inline": True,
            },
        ]
        return cls.send_discord_alert(
            webhook_url=webhook_url,
            title=title,
            description="\n".join(lines),
            color=cls.DISCORD_COLOR_DANGER_ZONE,
            fields=fields,
            footer_text="Prism Loop • Unified Family Barbell Risk Guardrail",
        )


# Backward Compatibility Alias
PushNotifier = DiscordNotifier
