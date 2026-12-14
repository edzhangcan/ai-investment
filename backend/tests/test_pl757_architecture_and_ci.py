"""
Monolith Decomposition, Strict Typing & Automated CI Guardrail Verification Tests (`PL-757`).
Covers Issues #184-#187 (TC-757-01 through TC-757-06).
"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile

from backend.engines.pre_market import calendar, ranges, sweeps, thesis
from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.too_busy import backtest, indicators, profiles, rebalance, regime
from backend.engines.too_busy_engine import TooBusyEngine
from scripts.ci_quality_gates import (
    MAX_INDEX_GZIP_KB,
    check_bundle_budget,
    run_frontend_gates,
    scan_frontend_craft_and_tickets,
)

ROOT = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = ROOT / "frontend"
SRC_DIR = FRONTEND_DIR / "src"


def test_tc_757_01_domain_split_types_and_api_barrels():
    """TC-757-01: Domain-split types/ and api/ modules keep index.ts and client.ts barrels < 25 LOC."""
    types_dir = SRC_DIR / "types"
    api_dir = SRC_DIR / "api"

    for mod in ("common.ts", "macro.ts", "equity.ts", "portfolio.ts", "quant.ts", "premarket.ts"):
        assert (types_dir / mod).exists(), f"Missing domain type module: {mod}"
    for mod in ("http.ts", "macro.ts", "equity.ts", "portfolio.ts", "quant.ts", "premarket.ts"):
        assert (api_dir / mod).exists(), f"Missing domain API module: {mod}"

    index_lines = (types_dir / "index.ts").read_text(encoding="utf-8").splitlines()
    client_lines = (api_dir / "client.ts").read_text(encoding="utf-8").splitlines()
    assert len(index_lines) < 25, f"types/index.ts barrel exceeded 25 LOC ({len(index_lines)})"
    assert len(client_lines) < 25, f"api/client.ts barrel exceeded 25 LOC ({len(client_lines)})"


def test_tc_757_02_ui_monoliths_under_450_loc():
    """TC-757-02: Refactored parent components are < 450 LOC with modular child files."""
    for comp in (
        "WatchlistAlertsView.tsx",
        "TooBusyView.tsx",
        "RecommendedStocksGrid.tsx",
        "PricingChart.tsx",
        "PositionSizingView.tsx",
    ):
        loc = len((SRC_DIR / "components" / comp).read_text(encoding="utf-8").splitlines())
        assert loc < 450, f"Component {comp} exceeded 450 LOC budget ({loc} LOC)"

    expected_children = [
        SRC_DIR / "components" / "portfolio" / "PortfolioKpiMasthead.tsx",
        SRC_DIR / "components" / "portfolio" / "QuickAddPositionForm.tsx",
        SRC_DIR / "components" / "portfolio" / "HoldingsLedgerTable.tsx",
        SRC_DIR / "components" / "portfolio" / "WatchlistTable.tsx",
        SRC_DIR / "components" / "portfolio" / "DiscoveryAlertsPanel.tsx",
        SRC_DIR / "components" / "portfolio" / "useWatchlistWorkspace.ts",
        SRC_DIR / "components" / "too-busy" / "TooBusyHeaderAndControls.tsx",
        SRC_DIR / "components" / "too-busy" / "TooBusySignalMatrix.tsx",
        SRC_DIR / "components" / "too-busy" / "useTooBusyWorkspace.ts",
        SRC_DIR / "components" / "equity" / "SniperScorecardStrip.tsx",
        SRC_DIR / "components" / "equity" / "StockRecommendationCard.tsx",
        SRC_DIR / "components" / "equity" / "RecommendedFilterBar.tsx",
        SRC_DIR / "components" / "equity" / "ReverseDcfPanel.tsx",
        SRC_DIR / "components" / "equity" / "ValuationBridgeMatrix.tsx",
        SRC_DIR / "components" / "equity" / "PricingChartHeader.tsx",
        SRC_DIR / "components" / "equity" / "SizingInputsPanel.tsx",
        SRC_DIR / "components" / "equity" / "SizingTicketPanel.tsx",
        SRC_DIR / "components" / "equity" / "SleepTestGuardrailPanel.tsx",
    ]
    for path in expected_children:
        assert path.exists(), f"Missing extracted modular component/hook: {path}"


def test_tc_757_03_backend_engine_submodules_and_facade_parity():
    """TC-757-03: TooBusyEngine & PreMarketEngine decomposed into domain packages preserving public facades."""
    assert len((ROOT / "backend" / "engines" / "too_busy_engine.py").read_text(encoding="utf-8").splitlines()) < 300
    assert len((ROOT / "backend" / "engines" / "pre_market_engine.py").read_text(encoding="utf-8").splitlines()) < 300

    for sub in (profiles, indicators, regime, rebalance, backtest, calendar, sweeps, ranges, thesis):
        assert sub is not None

    for attr in (
        "resolve_strategy_profile",
        "get_vehicle_map",
        "compute_index_features",
        "evaluate_from_features",
        "evaluate_live_regime",
        "compute_rebalance_ticket",
        "run_backtest",
    ):
        assert callable(getattr(TooBusyEngine, attr)), f"TooBusyEngine missing facade method {attr}"

    for attr in (
        "fetch_economic_calendar",
        "get_next_session_macro_events",
        "slice_nq_sessions_and_profile",
        "compute_temperature",
        "predict_asset_range",
        "evaluate_stand_down",
        "generate_pre_market_briefing",
    ):
        assert callable(getattr(PreMarketEngine, attr)), f"PreMarketEngine missing facade method {attr}"


def test_tc_757_04_strict_typescript_unused_checks_enabled():
    """TC-757-04: frontend/tsconfig.json enforces noUnusedLocals and noUnusedParameters."""
    tsconfig_raw = (FRONTEND_DIR / "tsconfig.json").read_text(encoding="utf-8")
    # Strip /* */ block comments cleanly before json parsing
    import re

    clean = re.sub(r"/\*[\s\S]*?\*/", "", tsconfig_raw)
    cfg = json.loads(clean)
    opts = cfg["compilerOptions"]
    assert opts["noUnusedLocals"] is True
    assert opts["noUnusedParameters"] is True


def test_tc_757_05_upgraded_ci_quality_gates_pass(tmp_path: Path):
    """TC-757-05: CI quality gate script enforces <= 40 KB budget and architecture rules cleanly."""
    assert MAX_INDEX_GZIP_KB <= 40.0
    craft_ok, violations = scan_frontend_craft_and_tickets(FRONTEND_DIR / "src", FRONTEND_DIR / "data")
    assert craft_ok is True, f"Architecture CI source gate failed: {violations}"
    assert violations == []

    # Verify synthetic vendor-charts detection even on CI runners without frontend/dist
    bad_dist = tmp_path / "bad_dist"
    (bad_dist / "assets").mkdir(parents=True)
    (bad_dist / "assets" / "index-ok.js").write_text("export {};\n", encoding="utf-8")
    (bad_dist / "assets" / "vendor-charts-abc.js").write_text("export {};\n", encoding="utf-8")
    (bad_dist / "index.html").write_text("<html></html>", encoding="utf-8")
    bad_ok, bad_info = check_bundle_budget(bad_dist, max_gzip_kb=MAX_INDEX_GZIP_KB)
    assert bad_ok is False
    assert bad_info["vendor_chart_chunks"] == ["vendor-charts-abc.js"]

    if (FRONTEND_DIR / "dist" / "assets").exists():
        ok, report = run_frontend_gates(FRONTEND_DIR, max_gzip_kb=MAX_INDEX_GZIP_KB)
        assert ok is True, f"CI quality gate failed: {report}"
        assert report["bundle"]["vendor_chart_chunks"] == []
        assert report["violations"] == []


def test_tc_757_06_ci_quality_gates_detect_synthetic_regressions():
    """TC-757-06: Upgraded CI scanner catches recharts import, raw fetch(:8000), orphans, and i18n skew."""
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        (src / "components").mkdir(parents=True)
        (src / "i18n").mkdir(parents=True)
        (src / "components" / "BadComp.tsx").write_text(
            "import { LineChart } from 'recharts';\nexport const BadComp = () => fetch('http://127.0.0.1:8000/api/x');\n",
            encoding="utf-8",
        )
        (src / "i18n" / "en.ts").write_text("export const E = {\n  hello: 'hi',\n  onlyEn: 'x',\n};\n", encoding="utf-8")
        (src / "i18n" / "zh.ts").write_text("export const Z = {\n  hello: '你好',\n};\n", encoding="utf-8")

        ok, violations = scan_frontend_craft_and_tickets(src)
        assert ok is False
        joined = "\n".join(violations)
        assert "recharts_import" in joined
        assert "raw_fetch_8000" in joined
        assert "orphaned_component" in joined
        assert "i18n_parity" in joined
