"""
Frontend Bundle Surgery, Zero-Recharts Editorial SVG Charts & Polling Discipline Tests (`PL-756`).
Covers Issues #180-#183 (TC-756-01 through TC-756-06).
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
import re

from scripts.ci_quality_gates import check_bundle_budget, run_frontend_gates, scan_frontend_craft_and_tickets

ROOT = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = ROOT / "frontend"
SRC_DIR = FRONTEND_DIR / "src"
DIST_ASSETS = FRONTEND_DIR / "dist" / "assets"


def test_tc_756_01_zero_recharts_and_no_vendor_charts_chunk():
    """TC-756-01: recharts is uninstalled and zero vendor-charts bundles or imports exist."""
    pkg = json.loads((FRONTEND_DIR / "package.json").read_text(encoding="utf-8"))
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    assert "recharts" not in deps, f"recharts still present in package.json: {deps}"

    for ts_file in list(SRC_DIR.rglob("*.ts")) + list(SRC_DIR.rglob("*.tsx")):
        text = ts_file.read_text(encoding="utf-8")
        assert "from 'recharts'" not in text and 'from "recharts"' not in text, (
            f"Unexpected recharts import in {ts_file}"
        )

    if DIST_ASSETS.exists():
        vendor_charts = list(DIST_ASSETS.glob("vendor-charts*"))
        assert not vendor_charts, f"Obsolete vendor-charts bundles found: {vendor_charts}"


def test_tc_756_02_main_entry_bundle_under_30kb_gzip():
    """TC-756-02: Entry bundle stays < 30.0 KB gzip when built, and vite config has no vendor-charts chunk."""
    vite_txt = (FRONTEND_DIR / "vite.config.ts").read_text(encoding="utf-8")
    assert "vendor-charts" not in vite_txt
    if DIST_ASSETS.exists():
        index_bundles = sorted(DIST_ASSETS.glob("index-*.js"))
        assert len(index_bundles) >= 1
        for bundle in index_bundles:
            gz_kb = len(gzip.compress(bundle.read_bytes(), compresslevel=9)) / 1024.0
            assert gz_kb < 30.0, f"Entry bundle {bundle.name} is {gz_kb:.2f} KB gzip (expected < 30.0 KB)"


def test_tc_756_03_jargon_dictionary_not_inlined_in_entry_bundle():
    """TC-756-03: jargon_dictionary.json is dynamically loaded, never bundled into index-*.js."""
    for ts_file in list(SRC_DIR.rglob("*.ts")) + list(SRC_DIR.rglob("*.tsx")):
        if ts_file.name == "jargonLoader.ts":
            continue
        text = ts_file.read_text(encoding="utf-8")
        assert "from '../../data/jargon_dictionary.json'" not in text and 'from "../../data/jargon_dictionary.json"' not in text, (
            f"Static jargon_dictionary.json import found in {ts_file}"
        )

    loader_text = (SRC_DIR / "utils" / "jargonLoader.ts").read_text(encoding="utf-8")
    assert "import(" in loader_text and "jargon_dictionary.json" in loader_text

    if DIST_ASSETS.exists():
        for bundle in DIST_ASSETS.glob("index-*.js"):
            js_text = bundle.read_text(encoding="utf-8", errors="ignore")
            assert "Vol_Regime_Throttle" not in js_text and "Profit_Lock_T1_T2" not in js_text, (
                f"jargon_dictionary.json appears inlined in {bundle.name}"
            )


def test_tc_756_04_svg_charts_no_synthetic_generators_and_rolling_smas():
    """TC-756-04: PricingChart, BacktestViewer & TooBusy use PrismSvgChart without synthetic Math.sin/cos."""
    pricing_txt = (SRC_DIR / "components" / "PricingChart.tsx").read_text(encoding="utf-8")
    assert "Math.sin" not in pricing_txt and "Math.cos" not in pricing_txt
    assert "rollingSma" in pricing_txt
    assert "PrismSvgChart" in pricing_txt

    bt_txt = (SRC_DIR / "components" / "BacktestViewer.tsx").read_text(encoding="utf-8")
    assert "PrismSvgChart" in bt_txt

    tb_bt_txt = (SRC_DIR / "components" / "too-busy" / "TooBusyRebalanceAndBacktest.tsx").read_text(
        encoding="utf-8"
    )
    assert "PrismSvgChart" in tb_bt_txt

    svg_txt = (SRC_DIR / "components" / "charts" / "PrismSvgChart.tsx").read_text(encoding="utf-8")
    assert "ResizeObserver" in svg_txt and "<svg" in svg_txt


def test_tc_756_05_conditional_modals_and_visibility_polling_discipline():
    """TC-756-05: Lazy modals conditionally mounted, Escape closes SoulCheck, and dirty drafts preserved."""
    app_txt = (SRC_DIR / "App.tsx").read_text(encoding="utf-8")
    for flag in [
        "isNavDrawerOpen &&",
        "isCommandPaletteOpen &&",
        "isDiscordModalOpen &&",
        "isValuationSettingsOpen &&",
        "isExportMemoModalOpen &&",
        "isSoulCheckOpen &&",
    ]:
        assert flag in app_txt, f"Modal missing conditional open gate: {flag}"
    assert "setIsSoulCheckOpen(false)" in app_txt
    assert "lazy(() => import('./components/MacroDashboard')" in app_txt

    wl_txt = (
        (SRC_DIR / "components" / "WatchlistAlertsView.tsx").read_text(encoding="utf-8")
        + "\n"
        + (SRC_DIR / "components" / "portfolio" / "useWatchlistWorkspace.ts").read_text(encoding="utf-8")
    )
    assert "dirtyDraftSymbolsRef" in wl_txt
    assert "useVisibilityPolling" in wl_txt
    assert "activeBucketTab === 'DISCOVERY'" in wl_txt

    hook_txt = (SRC_DIR / "hooks" / "useVisibilityPolling.ts").read_text(encoding="utf-8")
    assert "visibilityState" in hook_txt and "AbortController" in hook_txt


def test_tc_756_06_frontend_ci_quality_gates_pass_at_tight_budget(tmp_path: Path):
    """TC-756-06: Source craft/ticket gates pass everywhere; built dist passes <40.0 KB budget cleanly."""
    craft_ok, violations = scan_frontend_craft_and_tickets(FRONTEND_DIR / "src", FRONTEND_DIR / "data")
    assert craft_ok is True, f"Frontend source CI violations: {violations}"
    assert violations == []

    # Synthetic dist validation so CI runner tests budget check even when dist/ isn't built in Python job
    syn_dist = tmp_path / "dist"
    (syn_dist / "assets").mkdir(parents=True)
    (syn_dist / "assets" / "index-syn123.js").write_text("console.log('prism-loop');\n", encoding="utf-8")
    (syn_dist / "index.html").write_text("<html></html>", encoding="utf-8")
    syn_ok, _ = check_bundle_budget(syn_dist, max_gzip_kb=40.0)
    assert syn_ok is True

    if DIST_ASSETS.exists():
        ok, report = run_frontend_gates(FRONTEND_DIR, max_gzip_kb=40.0)
        assert ok is True, f"Frontend CI quality gate failed: {report}"
        assert report["bundle_ok"] is True
