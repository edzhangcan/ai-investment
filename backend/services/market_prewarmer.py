"""
==============================================================================
Market-Phase-Aware Background Cache Pre-Warmer (PL-745.1)
==============================================================================
Keeps high-traffic market endpoints (`PreMarketBriefing`, `TooBusyRegime`,
`NQ=F` futures gap, and `MacroEngine`) warm during active trading windows so
interactive user requests achieve near-zero cold misses (`< 50 ms` p95).

Guardrails:
  1. Never blocks the FastAPI asyncio event loop (`asyncio.to_thread`).
  2. Skips upstream warming whenever `CircuitBreaker("yahoo_chart")` is OPEN.
  3. Respects `>= 30s` minimum active cadence and disables automatically in pytest.
==============================================================================
"""

from __future__ import annotations

import asyncio
import datetime
import logging
import time
from typing import Any, Callable, Dict, List, Optional
from zoneinfo import ZoneInfo

from backend.config import settings
from backend.core.resilience import get_circuit_breaker, register_diagnostics_provider

logger = logging.getLogger(__name__)
_ET_TZ = ZoneInfo("America/New_York")


class MarketPreWarmer:
    """Async market-phase-aware background cache pre-warmer."""

    def __init__(
        self,
        markets: Optional[List[str]] = None,
        active_interval_sec: Optional[int] = None,
        offhours_interval_sec: Optional[int] = None,
        loaders: Optional[Dict[str, Callable[..., Any]]] = None,
    ) -> None:
        self.markets = list(markets or settings.PREWARMER_MARKETS or ["US"])
        self.active_interval_sec = max(30, int(active_interval_sec or settings.PREWARMER_ACTIVE_INTERVAL_SEC))
        self.offhours_interval_sec = max(60, int(offhours_interval_sec or settings.PREWARMER_OFFHOURS_INTERVAL_SEC))
        self._loaders = loaders or {}
        self.cycles_completed = 0
        self.skipped_breaker_open = 0
        self.last_phase = "OFF_HOURS"
        self.last_run_at: Optional[str] = None
        self.last_duration_ms: float = 0.0
        self.last_error: Optional[str] = None
        self._last_macro_warm_ts: float = 0.0

    @staticmethod
    def determine_market_phase(now_et: Optional[datetime.datetime] = None) -> str:
        """Return `PRE_MARKET`, `REGULAR_HOURS`, or `OFF_HOURS` in America/New_York."""
        dt = now_et.astimezone(_ET_TZ) if now_et else datetime.datetime.now(_ET_TZ)
        if dt.weekday() >= 5:
            return "OFF_HOURS"
        try:
            from backend.engines.pre_market_engine import is_us_market_holiday
            if is_us_market_holiday(dt.date()):
                return "OFF_HOURS"
        except Exception:
            pass

        hhmm = dt.hour * 60 + dt.minute
        if (7 * 60) <= hhmm < (9 * 60 + 30):
            return "PRE_MARKET"
        if (9 * 60 + 30) <= hhmm <= (16 * 60 + 15):
            return "REGULAR_HOURS"
        return "OFF_HOURS"

    @staticmethod
    def _resolve_active_strategy_profile() -> str:
        try:
            from sqlmodel import Session, select
            from backend.database import engine
            from backend.models.db_models import PushAlertConfigDB

            with Session(engine) as session:
                cfg = session.exec(select(PushAlertConfigDB)).first()
                if cfg and getattr(cfg, "active_strategy_profile", None):
                    return str(cfg.active_strategy_profile)
        except Exception:
            pass
        return "PRISM_SHIELD_2X"

    def _warm_premarket(self, market: str) -> None:
        fn = self._loaders.get("premarket")
        if fn is not None:
            fn(market)
            return
        from backend.engines.pre_market_engine import PreMarketEngine
        PreMarketEngine.generate_pre_market_briefing(
            market=market, lang="en", strategy_profile=self._resolve_active_strategy_profile()
        )

    def _warm_eod_regime(self, market: str) -> None:
        fn = self._loaders.get("regime")
        if fn is not None:
            fn(market)
            return
        from backend.engines.too_busy_engine import TooBusyEngine
        TooBusyEngine.evaluate_live_regime(
            market=market,
            lang="en",
            use_live=True,
            force_refresh=False,
            strategy_profile=self._resolve_active_strategy_profile(),
        )

    def _warm_futures_gap(self) -> None:
        fn = self._loaders.get("futures_gap")
        if fn is not None:
            fn()
            return
        from backend.engines.too_busy_engine import TooBusyEngine
        bars = TooBusyEngine.get_ndx_daily_bars(use_live=True, force_refresh=False)
        last_close = float(bars[-1][1]) if bars else 0.0
        if last_close > 0:
            TooBusyEngine.fetch_live_futures_gap(last_ndx_close=last_close, use_live=True, force_refresh=False)

    def _warm_macro(self, market: str) -> None:
        fn = self._loaders.get("macro")
        if fn is not None:
            fn(market)
            return
        from backend.engines.macro_engine import MacroEngine
        MacroEngine.analyze_macro_environment(country=market, lang="en", force_refresh=False)

    async def run_once(self, now_et: Optional[datetime.datetime] = None) -> Dict[str, Any]:
        """Execute a single phase-aware warm cycle in worker threads."""
        dt = now_et.astimezone(_ET_TZ) if now_et else datetime.datetime.now(_ET_TZ)
        phase = self.determine_market_phase(dt)
        self.last_phase = phase

        breaker = get_circuit_breaker("yahoo_chart")
        if breaker.state() == "OPEN":
            self.skipped_breaker_open += 1
            return {"status": "skipped_breaker_open", "phase": phase}

        t0 = time.perf_counter()
        errors: List[str] = []

        async def _safe_run(label: str, fn: Callable[..., Any], *args: Any) -> None:
            try:
                await asyncio.to_thread(fn, *args)
            except Exception as exc:
                errors.append(f"{label}:{exc}")
                logger.debug("MarketPreWarmer target %s failed: %s", label, exc)

        if phase == "PRE_MARKET":
            for m in self.markets:
                await _safe_run(f"premarket:{m}", self._warm_premarket, m)
            await _safe_run("futures_gap", self._warm_futures_gap)
        elif phase == "REGULAR_HOURS":
            for m in self.markets:
                await _safe_run(f"regime:{m}", self._warm_eod_regime, m)
            now_mono = time.monotonic()
            if (now_mono - self._last_macro_warm_ts) >= 300.0 or self._last_macro_warm_ts == 0.0:
                for m in self.markets:
                    await _safe_run(f"macro:{m}", self._warm_macro, m)
                self._last_macro_warm_ts = now_mono
        else:
            await _safe_run("futures_gap", self._warm_futures_gap)

        self.cycles_completed += 1
        self.last_run_at = dt.isoformat()
        self.last_duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        self.last_error = errors[-1] if errors else None
        return {
            "status": "ok" if not errors else "partial",
            "phase": phase,
            "duration_ms": self.last_duration_ms,
            "errors": errors,
        }

    def stats(self) -> Dict[str, Any]:
        return {
            "enabled": bool(settings.ENABLE_MARKET_PREWARMER),
            "phase": self.last_phase,
            "cycles_completed": self.cycles_completed,
            "last_run_at": self.last_run_at,
            "last_duration_ms": self.last_duration_ms,
            "skipped_breaker_open": self.skipped_breaker_open,
            "last_error": self.last_error,
        }

    async def run_forever(self) -> None:
        await asyncio.sleep(15)
        while True:
            try:
                await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.last_error = str(exc)
                logger.debug("MarketPreWarmer loop error: %s", exc)
            interval = (
                self.active_interval_sec
                if self.last_phase in ("PRE_MARKET", "REGULAR_HOURS")
                else self.offhours_interval_sec
            )
            await asyncio.sleep(interval)


market_prewarmer = MarketPreWarmer()
register_diagnostics_provider("prewarmer", market_prewarmer.stats)
