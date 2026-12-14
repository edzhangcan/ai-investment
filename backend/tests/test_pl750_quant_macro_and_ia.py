"""
Automated Pytest Regression Suite for PL-750 (Epic 36: 5-Tab Quant-First IA & Cross-Asset Macro Regime):
  TC-750-01 .. TC-750-06
Covers:
  - GET /api/macro/quant-regime schema (5 cross-asset rows, vol_credit_stress, rates_and_drag) & Cache-Control
  - Deterministic 1x/2x/3x volatility + financing drag math (3x > 2x > 1x & >25%/yr warning)
  - Live chart SMA/RVol computation + BoundedTTLCache 180s hit & force_refresh bypass
  - Vol term structure (CONTANGO vs BACKWARDATION) & HYG credit stress level classification
  - Backward compatibility of /api/macro/dashboard & /api/macro/speeches
  - Frontend 5-Tab Quant-First IA, legacy redirects, MacroDashboard simplification & EquityLab consolidation
"""

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.engines.macro_engine import MacroEngine, _QUANT_REGIME_CACHE
from backend.main import app

client = TestClient(app)


def test_tc_750_01_quant_regime_endpoint_schema_and_headers():
    """TC-750-01: /api/macro/quant-regime returns 5 cross-asset rows, vol stress, & drag table with no-store."""
    res = client.get("/api/macro/quant-regime?use_live=false")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"

    data = res.json()
    matrix = data["cross_asset_matrix"]
    assert len(matrix) == 5
    symbols = [r["symbol"] for r in matrix]
    assert symbols == ["^NDX", "GLD", "CBIL.TO / SGOV", "TLT", "CAD=X"]
    for row in matrix:
        assert row["regime_signal"] in ("ON", "CAUTION", "OFF")
        for key in ("price", "change_pct", "vs_50d_pct", "vs_100d_pct", "vs_250d_pct", "rvol_10_pct"):
            assert key in row

    assert "vol_credit_stress" in data
    assert "rates_and_drag" in data
    assert "leverage_drag_estimate" in data["rates_and_drag"]


def test_tc_750_02_leverage_drag_formula_ordering_and_excess_warning():
    """TC-750-02: Annualized drag strictly satisfies 3x > 2x > 1x and flags 3x > 25%/yr."""
    calm_drag = MacroEngine._compute_drag_tiers(eff_vol_pct=16.0, fed_funds_pct=4.5)
    assert calm_drag["drag_3x_pct"] > calm_drag["drag_2x_pct"] > calm_drag["drag_1x_pct"]
    assert calm_drag["excess_drag_warning"] is False

    # At 30% annualized vol + 5.25% Fed Funds: 3x drag = 0.5*3*2*0.09 + 2*0.0575 + 0.0095 = 27% + 11.5% + 0.95% = 39.45%
    stress_drag = MacroEngine._compute_drag_tiers(eff_vol_pct=30.0, fed_funds_pct=5.25)
    assert stress_drag["drag_3x_pct"] > 25.0
    assert stress_drag["excess_drag_warning"] is True
    assert stress_drag["drag_3x_pct"] > stress_drag["drag_2x_pct"] > stress_drag["drag_1x_pct"]


def test_tc_750_03_live_chart_sma_computation_and_ttl_cache():
    """TC-750-03: Live Yahoo chart response computes real SMAs/RVol and respects 180s cache vs force_refresh."""
    _QUANT_REGIME_CACHE.invalidate()
    closes = [100.0 + (i * 0.25) for i in range(260)]
    fake_chart = {
        "meta": {"regularMarketPrice": closes[-1]},
        "indicators": {"quote": [{"close": closes}]},
    }
    calls = {"n": 0}

    def fake_fetch(symbol, query_string, timeout=4.0, force_refresh=False):
        calls["n"] += 1
        return fake_chart

    with patch("backend.engines.too_busy_engine.TooBusyEngine._fetch_yahoo_chart_json", side_effect=fake_fetch):
        first = MacroEngine.get_quant_regime(use_live=True, force_refresh=False, lang="en")
        first_calls = calls["n"]
        assert first_calls > 0
        assert first["source"] == "YAHOO_FINANCE_LIVE"
        ndx_row = next(r for r in first["cross_asset_matrix"] if r["symbol"] == "^NDX")
        assert ndx_row["vs_50d_pct"] > 0
        assert ndx_row["vs_250d_pct"] > 0
        assert ndx_row["regime_signal"] == "ON"

        # Cached hit should trigger zero additional network fetches
        second = MacroEngine.get_quant_regime(use_live=True, force_refresh=False, lang="en")
        assert calls["n"] == first_calls
        assert second["generated_at_utc"] == first["generated_at_utc"]

        # force_refresh=True bypasses cache
        MacroEngine.get_quant_regime(use_live=True, force_refresh=True, lang="en")
        assert calls["n"] > first_calls


def test_tc_750_04_vol_term_structure_and_credit_stress_classification():
    """TC-750-04: VIX backwardation / elevated VXN triggers HIGH_STRESS vs calm CONTANGO."""
    calm = MacroEngine.get_quant_regime(
        use_live=False,
        vol_credit_overrides={"vxn": 18.0, "vix": 14.0, "vix3m": 17.5, "hyg_change_pct": 0.2},
    )
    assert calm["vol_credit_stress"]["term_state"] == "CONTANGO"
    assert calm["vol_credit_stress"]["stress_level"] == "CALM"

    backwardation = MacroEngine.get_quant_regime(
        use_live=False,
        vol_credit_overrides={"vxn": 31.5, "vix": 29.0, "vix3m": 25.0, "hyg_change_pct": -0.9},
    )
    assert backwardation["vol_credit_stress"]["term_state"] == "BACKWARDATION"
    assert backwardation["vol_credit_stress"]["vix_term_ratio"] > 1.0
    assert backwardation["vol_credit_stress"]["stress_level"] == "HIGH_STRESS"


def test_tc_750_05_legacy_macro_endpoints_remain_intact():
    """TC-750-05: /api/macro/dashboard remains intact & retired /api/macro/speeches returns 404."""
    dash = client.get("/api/macro/dashboard?country=US")
    assert dash.status_code == 200
    payload = dash.json()
    assert "macro_assessment" in payload
    assert "recommendations" in payload

    speeches = client.get("/api/macro/speeches")
    assert speeches.status_code == 404


def test_tc_750_06_frontend_quant_first_ia_and_simplification_structure():
    """TC-750-06: Verifies 5-tab Quant-First nav, AM/PM default router, legacy redirects & simplified Macro/Equity Lab."""
    app_txt = Path("frontend/src/App.tsx").read_text(encoding="utf-8")
    assert "export type ResearchTab = 'premarket' | 'toobusy' | 'portfolio' | 'equity' | 'macro';" in app_txt
    assert "getSmartEtDefaultTab" in app_txt
    assert "t === 'portfolio' || t === 'watchlist' || t === 'news'" in app_txt
    assert "t === 'picks'" in app_txt
    assert "t === 'stock' || t === 'deepdive'" in app_txt

    macro_txt = Path("frontend/src/components/MacroDashboard.tsx").read_text(encoding="utf-8")
    assert "CentralBankSpeechStreamer" not in macro_txt
    assert "fetchMacroQuantRegimeApi" in macro_txt

    eq_txt = Path("frontend/src/components/EquityLabView.tsx").read_text(encoding="utf-8")
    assert "Deep Forensics" in eq_txt
    assert 'defaultZoneFilter="SNIPER"' in eq_txt

    wl_txt = Path("frontend/src/components/WatchlistAlertsView.tsx").read_text(encoding="utf-8")
    portfolio_txts = wl_txt + "\n" + "\n".join(
        p.read_text(encoding="utf-8") for p in Path("frontend/src/components/portfolio").glob("*.ts*")
    )
    assert "Holdings 5-Day Catalyst & Risk Strip" in portfolio_txts
