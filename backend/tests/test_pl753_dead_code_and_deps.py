"""
Automated Pytest Regression Suite for PL-753 (Epic 39: Dead Code Purge,
Legacy Subsystem Removal & Third-Party Dependency Slimming):
  TC-753-01 .. TC-753-06
"""

import json
import re
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlmodel import SQLModel

from backend.agents.agent_arena import MultiAgentArena
from backend.main import app

client = TestClient(app)


def test_tc_753_01_zero_forbidden_heavy_sdk_imports():
    """TC-753-01: Zero imports of google.genai, yfinance, pandas, numpy, or bs4 in backend prod code."""
    forbidden = re.compile(
        r"^\s*(?:import|from)\s+(?:google\.genai|google\s+import\s+genai|yfinance|pandas|numpy|bs4)\b",
        flags=re.M,
    )
    violations = []
    for p in Path("backend").rglob("*.py"):
        if "venv" in p.parts or "tests" in p.parts:
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if forbidden.search(txt):
            violations.append(str(p))
    assert violations == []


def test_tc_753_02_pure_stdlib_gemini_rest_and_fallback():
    """TC-753-02: MultiAgentArena._call_gemini_rest uses fetch_json_resilient and handles failure cleanly."""
    sample_gemini_json = {
        "symbol": "AAPL",
        "bull_argument": {"agent": "Bull", "key_points": ["Strong FCF"], "upside_catalyst": "$250"},
        "bear_argument": {"agent": "Bear", "key_points": ["High multiple"], "downside_risk": "$180"},
        "bull_rebuttal": "Services moat defends margins",
        "bear_rebuttal": "Valuation stretch remains",
        "falsification_price_level": 180.0,
        "falsification_trigger_condition": "Close below $180",
        "cio_verdict": {
            "agent": "CIO",
            "verdict": "BUY",
            "position_sizing_advice": "2% Pilot",
            "recommended_buy_bracket": "$190 - $205",
            "risk_reward_ratio": 2.2,
            "judge_summary": "Favorable margin of safety.",
            "empirical_proof_verified": True,
        },
    }
    mock_http_resp = {
        "candidates": [{"content": {"parts": [{"text": json.dumps(sample_gemini_json)}]}}]
    }
    with patch("backend.agents.agent_arena.fetch_json_resilient", return_value=mock_http_resp) as mock_fetch:
        parsed = MultiAgentArena._call_gemini_rest("test-key", "gemini-2.5-flash", "sys", "prompt")
        assert parsed["symbol"] == "AAPL"
        assert parsed["cio_verdict"]["verdict"] == "BUY"
        assert mock_fetch.call_count == 1
        assert mock_fetch.call_args.kwargs["host_key"] == "gemini_api"
        assert mock_fetch.call_args.kwargs["method"] == "POST"

    # Empty response raises cleanly so run_debate falls back deterministically
    with patch("backend.agents.agent_arena.fetch_json_resilient", return_value=None):
        try:
            MultiAgentArena._call_gemini_rest("test-key", "gemini-2.5-flash", "sys", "prompt")
            raised = False
        except RuntimeError:
            raised = True
        assert raised is True


def test_tc_753_03_dead_tables_and_retired_routes_removed():
    """TC-753-03: Dead DB tables and retired unreferenced routes are cleanly removed."""
    for dead_table in ("companies", "macro_snapshots", "guidance_shifts"):
        assert dead_table not in SQLModel.metadata.tables

    route_paths = {getattr(r, "path", "") for r in app.routes}
    for retired in (
        "/api/backtest/stock/{ticker}",
        "/api/backtest/run",
        "/api/events/stream",
        "/api/macro/speeches",
        "/api/macro/speech/{speech_id}/stream",
        "/api/portfolio/efficient-frontier",
        "/api/portfolio/liability-stress",
        "/api/debate/{symbol}/stream",
    ):
        assert retired not in route_paths

    assert client.get("/api/macro/speeches").status_code == 404
    assert client.get("/api/backtest/stock/AAPL").status_code == 404


def test_tc_753_04_frontend_i18n_parity_and_zero_dead_keys():
    """TC-753-04: translations.ts preserves 100% EN/ZH/HYBRID parity with zero unused keys."""
    tr_txt = Path("frontend/src/i18n/translations.ts").read_text(encoding="utf-8")
    en_idx = tr_txt.index("  en: {")
    zh_idx = tr_txt.index("  zh: {")
    hy_idx = tr_txt.index("  hybrid: {")

    en_keys = re.findall(r"^\s{4}([A-Za-z0-9_]+)\s*:", tr_txt[en_idx:zh_idx], flags=re.M)
    zh_keys = re.findall(r"^\s{4}([A-Za-z0-9_]+)\s*:", tr_txt[zh_idx:hy_idx], flags=re.M)
    hy_keys = re.findall(r"^\s{4}([A-Za-z0-9_]+)\s*:", tr_txt[hy_idx:], flags=re.M)

    assert len(en_keys) > 150
    assert set(en_keys) == set(zh_keys) == set(hy_keys)

    active_txt = "\n".join(
        p.read_text(encoding="utf-8")
        for p in list(Path("frontend/src").rglob("*.ts")) + list(Path("frontend/src").rglob("*.tsx"))
        if p.name != "translations.ts"
    )
    unused = [k for k in en_keys if not re.search(rf"\b{re.escape(k)}\b", active_txt)]
    assert unused == []


def test_tc_753_05_frontend_orphans_deleted_and_zero_raw_8000_fetch():
    """TC-753-05: Dead frontend components are deleted and zero raw fetch(:8000) calls remain."""
    for dead_comp in (
        "NewsPortfolioAnalysis.tsx",
        "CentralBankSpeechStreamer.tsx",
        "TooBusyLaunchBanner.tsx",
        "MacroScannerBar.tsx",
        "StartupLoadingOverlay.tsx",
    ):
        assert not (Path("frontend/src/components") / dead_comp).exists()

    raw_fetch_pat = re.compile(r":8000/api/")
    bad_files = []
    for p in list(Path("frontend/src/components").rglob("*.ts*")):
        if raw_fetch_pat.search(p.read_text(encoding="utf-8")):
            bad_files.append(str(p))
    assert bad_files == []


def test_tc_753_06_requirements_prod_dev_split():
    """TC-753-06: Production requirements.txt excludes test/LLM-SDK deps moved to requirements-dev.txt."""
    prod_lines = [
        ln.strip().lower()
        for ln in Path("backend/requirements.txt").read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    prod_req = "\n".join(prod_lines)
    dev_req = Path("backend/requirements-dev.txt").read_text(encoding="utf-8").lower()

    for removed in ("google-genai", "pytest", "httpx", "anyio"):
        assert removed not in prod_req
    assert "pytest" in dev_req
    assert "httpx" in dev_req
    assert "anyio" in dev_req
