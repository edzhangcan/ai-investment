"""
Verification Suite for EPIC 29 / PL-743:
  - PL-743.1: Lazy indexed JSONL company_profiles (zero eager heap RAM load, O(1) lookup, BoundedTTLCache)
  - PL-743.2: Zero yfinance / pandas / numpy imports across backend/, Yahoo v10 quoteSummary normalization & 401 crumb retry
"""

import ast
import io
import json
import pathlib
import urllib.error

from backend.data_sources.company_profiles import (
    COMPANY_PROFILES_REGISTRY,
    CompanyProfileEngine,
    _RAW_PROFILE_CACHE,
)
from backend.data_sources.yahoo_direct import (
    _CRUMB_SESSION,
    _QUOTESUMMARY_CACHE,
    _normalize_quote_summary,
    fetch_yahoo_quote_summary,
)


def test_company_profiles_lazy_jsonl_footprint_and_cache():
    root = pathlib.Path(__file__).resolve().parent.parent / "data_sources"
    profiles_py = root / "company_profiles.py"
    addon_py = root / "canadian_profiles_addon.py"

    assert not addon_py.exists(), "canadian_profiles_addon.py should be retired"
    loc = len(profiles_py.read_text(encoding="utf-8").splitlines())
    assert loc < 300, f"company_profiles.py should be < 300 LOC, got {loc}"

    _RAW_PROFILE_CACHE.invalidate()
    assert _RAW_PROFILE_CACHE.stats()["size"] == 0
    assert len(COMPANY_PROFILES_REGISTRY) >= 190

    # Accessing 1 symbol loads strictly 1 entry into _RAW_PROFILE_CACHE
    nvda = COMPANY_PROFILES_REGISTRY["NVDA"]
    assert "NVIDIA" in nvda["name"]
    assert _RAW_PROFILE_CACHE.stats()["size"] == 1

    prof = CompanyProfileEngine.get_profile("NVDA", lang="en")
    assert prof["is_institutional_verified"] is True


def test_yahoo_v10_quotesummary_normalization_and_dividend_scaling():
    raw_module_payload = {
        "price": {
            "marketCap": {"raw": 500_000_000_000, "fmt": "500B"},
            "longName": "Test Corp",
            "shortName": "Test",
            "currency": "USD",
        },
        "summaryDetail": {
            "trailingPE": {"raw": 24.5},
            "dividendRate": {"raw": 1.2},
            "dividendYield": {"raw": 0.024},
            "beta": {"raw": 1.1},
        },
        "defaultKeyStatistics": {
            "sharesOutstanding": {"raw": 1_000_000_000},
            "bookValue": {"raw": 18.5},
            "priceToBook": {"raw": 4.2},
        },
        "financialData": {
            "operatingCashflow": {"raw": 25_000_000_000},
            "freeCashflow": {"raw": 20_000_000_000},
            "totalRevenue": {"raw": 80_000_000_000},
            "revenueGrowth": {"raw": 0.14},
            "totalDebt": {"raw": 10_000_000_000},
            "totalCash": {"raw": 15_000_000_000},
            "returnOnEquity": {"raw": 0.32},
            "financialCurrency": "USD",
        },
        "assetProfile": {"sector": "Technology", "industry": "Software"},
        "calendarEvents": {"earnings": {"earningsDate": [{"raw": 1800000000}]}},
    }
    norm = _normalize_quote_summary(raw_module_payload)
    assert norm["marketCap"] == 500_000_000_000
    assert norm["dividendYield"] == 0.024  # Decimal preserved for data_provider * 100.0
    assert norm["freeCashflow"] == 20_000_000_000
    assert norm["earningsTimestamp"] == 1800000000
    assert norm["sector"] == "Technology"


def test_yahoo_v10_quotesummary_401_crumb_refresh(monkeypatch):
    _QUOTESUMMARY_CACHE.invalidate()
    _CRUMB_SESSION.invalidate()

    calls = {"get_session": 0, "open": 0}

    class _FakeResp:
        def __init__(self, body: bytes):
            self._body = body

        def read(self) -> bytes:
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class _FakeOpener:
        def open(self, req, timeout=4.5):
            calls["open"] += 1
            if calls["open"] == 1:
                raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b""))
            payload = {
                "quoteSummary": {
                    "result": [{"price": {"marketCap": {"raw": 123456}, "longName": "Mock Inc."}}]
                }
            }
            return _FakeResp(json.dumps(payload).encode("utf-8"))

    def _fake_get_session(force_new: bool = False):
        calls["get_session"] += 1
        return _FakeOpener(), f"crumb-{calls['get_session']}"

    monkeypatch.setattr(_CRUMB_SESSION, "get_session", _fake_get_session)
    res = fetch_yahoo_quote_summary("MOCK401", force_refresh=True)
    assert res["marketCap"] == 123456
    assert calls["open"] == 2
    assert calls["get_session"] == 2


def test_zero_yfinance_pandas_numpy_imports_across_backend():
    backend_root = pathlib.Path(__file__).resolve().parent.parent
    forbidden = {"yfinance", "pandas", "numpy", "bs4"}
    offenders = []
    for py_file in sorted(backend_root.rglob("*.py")):
        if "venv" in py_file.parts or "__pycache__" in py_file.parts:
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top in forbidden:
                        offenders.append(f"{py_file.as_posix()}:{node.lineno} import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                if top in forbidden:
                    offenders.append(f"{py_file.as_posix()}:{node.lineno} from {node.module}")
    assert offenders == [], f"Forbidden heavy imports found: {offenders}"

    reqs = (backend_root / "requirements.txt").read_text(encoding="utf-8").lower()
    for pkg in ("yfinance", "pandas", "numpy", "beautifulsoup4"):
        for line in reqs.splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                assert not stripped.startswith(pkg), f"{pkg} still in requirements.txt"
