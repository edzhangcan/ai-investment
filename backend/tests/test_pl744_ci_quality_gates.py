"""
Unit Tests for PL-744.2 CI Quality Gates (`scripts/ci_quality_gates.py`)
Verifies bundle gzip budget checks, Paper & Vermilion v2.0 craft-floor rules,
and zero user-facing ticket-tag enforcement.
"""

import pathlib
from scripts.ci_quality_gates import (
    check_bundle_budget,
    scan_frontend_craft_and_tickets,
    run_frontend_gates,
    strip_js_comments,
)


def test_strip_js_comments_preserves_urls_and_removes_comments():
    src = """
    // PL-744 comment should be ignored
    const link = "https://example.com/path";
    /* Multi-line PL-743
       text-[10px] */
    const label = "Clean Label";
    """
    cleaned = strip_js_comments(src)
    assert "PL-744" not in cleaned
    assert "PL-743" not in cleaned
    assert "text-[10px]" not in cleaned
    assert "https://example.com/path" in cleaned
    assert "Clean Label" in cleaned


def test_scan_detects_synthetic_craft_and_ticket_violations(tmp_path: pathlib.Path):
    src_dir = tmp_path / "src"
    data_dir = tmp_path / "data"
    src_dir.mkdir()
    data_dir.mkdir()

    bad_tsx = src_dir / "BadWidget.tsx"
    bad_tsx.write_text(
        """
        // Comment PL-744 is allowed
        export function BadWidget() {
          return (
            <div className="text-[10px] bg-purple-500 backdrop-blur-md border-l-4">
              Ticket PL-744 Issue #129
            </div>
          );
        }
        """,
        encoding="utf-8",
    )
    ok, violations = scan_frontend_craft_and_tickets(src_dir, data_dir)
    assert ok is False
    joined = "\n".join(violations)
    assert "sub_12px_px" in joined
    assert "forbidden_palette" in joined
    assert "forbidden_backdrop_blur" in joined
    assert "forbidden_border_l4" in joined
    assert "ticket_tag" in joined


def test_check_bundle_budget_fails_over_100kb(tmp_path: pathlib.Path):
    dist_dir = tmp_path / "dist"
    assets = dist_dir / "assets"
    assets.mkdir(parents=True)
    # Create an incompressible random-looking payload > 100 KB gzip
    import os
    (assets / "index-abc123.js").write_bytes(os.urandom(110 * 1024))
    (dist_dir / "index.html").write_text("<html></html>", encoding="utf-8")

    ok, info = check_bundle_budget(dist_dir, max_gzip_kb=100.0)
    assert ok is False
    assert len(info["oversized"]) == 1


def test_real_frontend_source_passes_craft_and_ticket_gates():
    root = pathlib.Path(__file__).resolve().parent.parent.parent / "frontend"
    ok, violations = scan_frontend_craft_and_tickets(root / "src", root / "data")
    assert ok is True, f"Frontend craft/ticket violations found: {violations}"
    if (root / "dist" / "assets").exists():
        fe_ok, report = run_frontend_gates(root)
        assert fe_ok is True, f"Frontend build gates failed: {report}"


def test_hermetic_snapshot_prevents_live_yahoo_calls(monkeypatch):
    """Verify non-@live_market tests never hit live Yahoo Finance endpoints."""
    import urllib.request
    from backend.data_sources.data_provider import DataProviderManager

    def _forbid_network(*args, **kwargs):
        raise AssertionError("Live network HTTP call attempted during hermetic test!")

    monkeypatch.setattr(urllib.request, "urlopen", _forbid_network)
    pow_data = DataProviderManager.get_stock_data("POW.TO", force_refresh=True)
    assert pow_data["is_valid"] is True
    assert pow_data["symbol"] == "POW.TO"
    # Mutating returned snapshot must not pollute subsequent calls
    pow_data["current_price"] = -999.0
    pow_data_2 = DataProviderManager.get_stock_data("POW.TO", force_refresh=True)
    assert pow_data_2["current_price"] > 0

