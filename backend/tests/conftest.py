"""
Pytest global fixtures and initialization for Prism Loop test suite.
1. Ensures an isolated SQLite test database is used so production database remains pristine.
2. Enforces hermetic offline quote snapshots under TESTING=true unless a test is
   explicitly decorated with @pytest.mark.live_market (or RUN_LIVE_MARKET_TESTS=true).
"""

import copy
import json
import os
import pathlib
import time
from typing import Any, Dict

# Ensure testing database is completely isolated from production investment_platform.db
TEST_DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_investment.db"))
os.environ["TESTING"] = "true"
os.environ["DB_FILE"] = TEST_DB_PATH
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"

import pytest
from backend.database import init_db, engine

_SNAPSHOT_PATH = pathlib.Path(__file__).resolve().parent / "fixtures" / "dcf_quote_snapshots.json"
_SNAPSHOT_CACHE: Dict[str, Dict[str, Any]] | None = None

_SYMBOL_ALIASES = {
    "TECK.B.TO": "TECK-B.TO",
    "TECK.B": "TECK-B.TO",
    "TECH.B.TO": "TECK-B.TO",
    "TECK.TO": "TECK-B.TO",
    "TECK": "TECK-B.TO",
    "GIB.A.TO": "GIB-A.TO",
    "CCL.B.TO": "CCL-B.TO",
    "EMP.A.TO": "EMP-A.TO",
    "BRK.B": "BRK-B",
    "BRK.A": "BRK-A",
    "BF.B": "BF-B",
}


def _load_quote_snapshots() -> Dict[str, Dict[str, Any]]:
    global _SNAPSHOT_CACHE
    if _SNAPSHOT_CACHE is None:
        if _SNAPSHOT_PATH.exists():
            _SNAPSHOT_CACHE = json.loads(_SNAPSHOT_PATH.read_text(encoding="utf-8"))
        else:
            _SNAPSHOT_CACHE = {}
    return _SNAPSHOT_CACHE


@pytest.fixture(autouse=True, scope="session")
def setup_test_suite_database():
    """Initializes SQLite database tables on the isolated test database for the test session."""
    init_db()
    yield
    # Cleanup test database file after test run if desired
    try:
        engine.dispose()
        if os.path.exists(TEST_DB_PATH):
            os.remove(TEST_DB_PATH)
    except Exception:
        pass


@pytest.fixture(autouse=True)
def hermetic_market_snapshots(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch):
    """
    PL-744.1: Serve pinned quote snapshots during TESTING=true for all non-@live_market tests
    so daily market-cap drift or Yahoo 429s never cause flaky CI runs.
    """
    if os.getenv("TESTING") != "true" or os.getenv("RUN_LIVE_MARKET_TESTS") == "true":
        return
    if request.node.get_closest_marker("live_market") is not None:
        return

    from backend.data_sources.data_provider import (
        DataProviderManager,
        FALLBACK_STOCK_DATA,
        REAL_UNIVERSE_FINANCIALS,
    )

    snapshots = _load_quote_snapshots()

    @classmethod  # type: ignore[misc]
    def _hermetic_get_stock_data(cls, symbol: str, force_refresh: bool = False) -> Dict[str, Any]:
        if not symbol or len(symbol.strip()) == 0:
            return {"is_valid": False, "error": "Symbol cannot be empty"}

        norm = symbol.upper().strip()
        norm = _SYMBOL_ALIASES.get(norm, norm)

        if not force_refresh:
            with cls._LOCK:
                if norm in cls._CACHE:
                    cached_time = cls._CACHE_TIMESTAMPS.get(norm)
                    if cached_time is None or (time.time() - cached_time < cls._CACHE_TTL_SECONDS):
                        cached_item = copy.deepcopy(cls._CACHE[norm])
                        cached_item["source_mode"] = "CACHED"
                        cached_item["warning_banner"] = None
                        return cached_item

        if norm in snapshots:
            return copy.deepcopy(snapshots[norm])

        if norm in FALLBACK_STOCK_DATA:
            return cls._enrich_with_taxonomy_and_yield(copy.deepcopy(FALLBACK_STOCK_DATA[norm]))

        fin_info = REAL_UNIVERSE_FINANCIALS.get(norm)
        if fin_info:
            is_ca = norm.endswith(".TO") or norm.endswith(".V")
            fcf_val = fin_info.get("fcf")
            pe_val = fin_info.get("pe")
            company_name = fin_info.get("name") or norm
            fallback_price = round(25.0 + abs(hash(norm) % 150), 2)
            res = {
                "is_valid": True,
                "symbol": norm,
                "company_name": company_name,
                "market": "CA" if is_ca else "US",
                "currency": "CAD" if is_ca else "USD",
                "financial_currency": fin_info.get("financial_currency") or ("USD" if not is_ca else "CAD"),
                "current_price": fallback_price,
                "previous_close": fallback_price,
                "fifty_day_sma": round(fallback_price * 0.98, 2),
                "two_hundred_day_sma": round(fallback_price * 0.95, 2),
                "pe_ratio": pe_val,
                "ps_ratio": 3.0,
                "ev_ebitda": 12.0,
                "free_cash_flow": fcf_val,
                "operating_cash_flow": fcf_val * 1.15 if fcf_val else None,
                "net_income": fcf_val * 0.90 if fcf_val else None,
                "capex": fcf_val * 0.20 if fcf_val else None,
                "total_revenue": 10000000000,
                "revenue_growth": 0.10,
                "rsi_14": 50.0,
                "source_mode": "CACHED",
                "source": f"Official Filing Snapshot ({norm})",
            }
            return cls._enrich_with_taxonomy_and_yield(res)

        if "XYZ_UNMAPPED" in norm or norm == "HIGH_VAL_STOCK" or norm.startswith("MOCK_"):
            is_ca = norm.endswith(".TO") or norm.endswith(".V")
            mock_res = {
                "is_valid": True,
                "symbol": norm,
                "company_name": norm,
                "market": "CA" if is_ca else "US",
                "currency": "CAD" if is_ca else "USD",
                "current_price": 100.0,
                "previous_close": 99.0,
                "fifty_day_sma": 98.0,
                "two_hundred_day_sma": 95.0,
                "pe_ratio": 20.0,
                "ps_ratio": 3.0,
                "ev_ebitda": 12.0,
                "free_cash_flow": 1000000000,
                "operating_cash_flow": 1200000000,
                "net_income": 800000000,
                "capex": 200000000,
                "total_revenue": 10000000000,
                "revenue_growth": 0.10,
                "rsi_14": 50.0,
                "source": f"Mock Fallback ({norm})",
            }
            return cls._enrich_with_taxonomy_and_yield(mock_res)

        return {
            "is_valid": False,
            "symbol": norm,
            "error": f"No active market data feed found for symbol '{norm}'.",
        }

    monkeypatch.setattr(DataProviderManager, "get_stock_data", _hermetic_get_stock_data)
    from backend.services import fx_service
    fx_service._FX_CACHE.invalidate()
    with DataProviderManager._LOCK:
        DataProviderManager._CACHE.clear()
        DataProviderManager._CACHE_TIMESTAMPS.clear()
    yield
    fx_service._FX_CACHE.invalidate()
    with DataProviderManager._LOCK:
        DataProviderManager._CACHE.clear()
        DataProviderManager._CACHE_TIMESTAMPS.clear()
