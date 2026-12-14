"""
Zero-Dependency CI Quality Gate Runner (PL-744.2 & PL-757.4)
Enforces:
  1. Main frontend entry bundle gzip budget (< 40.0 KB) and zero recharts / vendor-charts chunks.
  2. Paper & Vermilion v2.0 Craft-Floor regex scan across non-comment frontend/src/ code.
  3. Zero user-facing internal ticket tags (PL-*, RFC-*, Issue #*) in frontend/src/ & frontend/data/.
  4. Zero raw :8000/api/ fetches or orphaned .tsx files in frontend/src/components/.
  5. 100% EN / ZH / HYBRID i18n key parity in frontend/src/i18n/.

Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import gzip
import pathlib
import re
import sys
from typing import Dict, List, Tuple

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent

MAX_INDEX_GZIP_KB = 40.0

# Compiled Craft-Floor regex rules (applied after stripping // and /* */ comments)
CRAFT_RULES: List[Tuple[str, re.Pattern[str]]] = [
    ("sub_12px_px", re.compile(r"text-\[(?:[0-9]|1[01])px\]")),
    ("sub_12px_rem", re.compile(r"text-\[0\.[0-6]\d*rem\]")),
    ("forbidden_palette", re.compile(r"\b(?:violet|purple|indigo)-\d{2,3}\b")),
    ("forbidden_slate9_dark", re.compile(r"dark:bg-slate-9\d*")),
    ("forbidden_backdrop_blur", re.compile(r"\bbackdrop-blur(?:-[a-z0-9]+)?\b")),
    ("forbidden_border_l4", re.compile(r"\bborder-l-4\b")),
]

TICKET_TAG_PATTERN = re.compile(r"\bPL-\d{3,4}\b|\bRFC-\d+\b|Issue\s+#\d+")
RAW_FETCH_8000_PATTERN = re.compile(r":8000/api/|fetch\(\s*['\"]http://")
RECHARTS_IMPORT_PATTERN = re.compile(r"""from\s+['"]recharts['"]""")

_BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
_LINE_COMMENT_RE = re.compile(r"(^|[^:])//.*$", re.MULTILINE)


def strip_js_comments(source: str) -> str:
    """Strip /* */ block comments and // line comments (preserving https:// URLs)."""
    no_block = _BLOCK_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), source)
    return _LINE_COMMENT_RE.sub(lambda m: m.group(1), no_block)


def check_bundle_budget(
    dist_dir: pathlib.Path, max_gzip_kb: float = MAX_INDEX_GZIP_KB
) -> Tuple[bool, Dict[str, object]]:
    """Verify main index-*.js gzip size < max_gzip_kb and zero vendor-charts bundles exist."""
    assets_dir = dist_dir / "assets"
    if not dist_dir.exists() or not assets_dir.exists():
        return False, {"error": f"Build output missing at {assets_dir}"}

    index_bundles = sorted(assets_dir.glob("index-*.js"))
    if not index_bundles:
        return False, {"error": f"No index-*.js bundle found in {assets_dir}"}

    bundles_info: List[Dict[str, object]] = []
    oversized: List[str] = []
    for bundle in index_bundles:
        raw_bytes = bundle.read_bytes()
        gz_kb = round(len(gzip.compress(raw_bytes, compresslevel=9)) / 1024.0, 2)
        raw_kb = round(len(raw_bytes) / 1024.0, 2)
        bundles_info.append({"file": bundle.name, "raw_kb": raw_kb, "gzip_kb": gz_kb})
        if gz_kb >= max_gzip_kb:
            oversized.append(f"{bundle.name} ({gz_kb} KB >= {max_gzip_kb} KB)")

    index_html = dist_dir / "index.html"
    eager_charts = False
    if index_html.exists():
        html_text = index_html.read_text(encoding="utf-8", errors="ignore")
        if "vendor-charts" in html_text:
            eager_charts = True

    vendor_chart_chunks = [p.name for p in sorted(assets_dir.glob("vendor-charts*"))]

    ok = (len(oversized) == 0) and (not eager_charts) and (len(vendor_chart_chunks) == 0)
    return ok, {
        "bundles": bundles_info,
        "oversized": oversized,
        "eager_vendor_charts": eager_charts,
        "vendor_chart_chunks": vendor_chart_chunks,
        "budget_kb": max_gzip_kb,
    }


def scan_frontend_craft_and_tickets(
    src_dir: pathlib.Path,
    data_dir: pathlib.Path | None = None,
) -> Tuple[bool, List[str]]:
    """Scan frontend/src/ and frontend/data/ for v2.0 craft, ticket tags, recharts, raw fetches, orphans & i18n parity."""
    violations: List[str] = []
    if not src_dir.exists():
        return False, [f"Missing frontend src directory: {src_dir}"]

    ts_files = sorted(list(src_dir.rglob("*.ts")) + list(src_dir.rglob("*.tsx")))
    file_texts: Dict[pathlib.Path, str] = {}
    for path in ts_files:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        file_texts[path] = raw
        cleaned = strip_js_comments(raw)
        rel = path.as_posix()
        for line_no, line in enumerate(cleaned.splitlines(), start=1):
            for rule_name, pattern in CRAFT_RULES:
                match = pattern.search(line)
                if match:
                    violations.append(f"[{rule_name}] {rel}:{line_no} -> {match.group(0)}")
            tag_match = TICKET_TAG_PATTERN.search(line)
            if tag_match:
                violations.append(f"[ticket_tag] {rel}:{line_no} -> {tag_match.group(0)}")
            if RECHARTS_IMPORT_PATTERN.search(line):
                violations.append(f"[recharts_import] {rel}:{line_no}")
            if "/components/" in rel and RAW_FETCH_8000_PATTERN.search(line):
                violations.append(f"[raw_fetch_8000] {rel}:{line_no}")

    # Orphan component detection under frontend/src/components/
    comp_dir = src_dir / "components"
    if comp_dir.exists():
        for comp in sorted(comp_dir.rglob("*.tsx")):
            stem = comp.stem
            refs = sum(1 for p, txt in file_texts.items() if p != comp and stem in txt)
            if refs == 0:
                violations.append(f"[orphaned_component] {comp.as_posix()}")

    # 100% EN / ZH / HYBRID key parity under frontend/src/i18n/
    i18n_dir = src_dir / "i18n"
    en_path = i18n_dir / "en.ts"
    zh_path = i18n_dir / "zh.ts"
    hy_path = i18n_dir / "hybrid.ts"
    if en_path.exists() and zh_path.exists():
        key_pat = re.compile(r"^\s{2}([A-Za-z0-9_]+)\s*:", re.MULTILINE)
        en_keys = set(key_pat.findall(en_path.read_text(encoding="utf-8", errors="ignore")))
        zh_keys = set(key_pat.findall(zh_path.read_text(encoding="utf-8", errors="ignore")))
        if en_keys != zh_keys:
            missing_zh = sorted(en_keys - zh_keys)
            extra_zh = sorted(zh_keys - en_keys)
            violations.append(f"[i18n_parity] missing_in_zh={missing_zh[:5]} extra_in_zh={extra_zh[:5]}")
        if hy_path.exists():
            hy_keys = set(key_pat.findall(hy_path.read_text(encoding="utf-8", errors="ignore")))
            if en_keys != hy_keys:
                violations.append(f"[i18n_parity] missing_in_hybrid={sorted(en_keys - hy_keys)[:5]}")

    if data_dir and data_dir.exists():
        for json_path in sorted(data_dir.rglob("*.json")):
            text = json_path.read_text(encoding="utf-8", errors="ignore")
            rel = json_path.as_posix()
            for line_no, line in enumerate(text.splitlines(), start=1):
                tag_match = TICKET_TAG_PATTERN.search(line)
                if tag_match:
                    violations.append(f"[ticket_tag] {rel}:{line_no} -> {tag_match.group(0)}")

    return len(violations) == 0, violations


def run_frontend_gates(
    frontend_root: pathlib.Path | None = None,
    max_gzip_kb: float = MAX_INDEX_GZIP_KB,
) -> Tuple[bool, Dict[str, object]]:
    root = frontend_root or (ROOT_DIR / "frontend")
    bundle_ok, bundle_info = check_bundle_budget(root / "dist", max_gzip_kb=max_gzip_kb)
    craft_ok, violations = scan_frontend_craft_and_tickets(root / "src", root / "data")
    overall = bundle_ok and craft_ok
    return overall, {
        "bundle_ok": bundle_ok,
        "bundle": bundle_info,
        "craft_ok": craft_ok,
        "violations": violations,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prism Loop CI Quality Gates")
    parser.add_argument("--frontend", action="store_true", help="Run frontend bundle + craft gates")
    parser.add_argument("--frontend-dir", type=pathlib.Path, default=ROOT_DIR / "frontend")
    parser.add_argument("--max-gzip-kb", type=float, default=MAX_INDEX_GZIP_KB)
    args = parser.parse_args(argv)

    run_fe = args.frontend or True
    exit_code = 0

    if run_fe:
        ok, report = run_frontend_gates(args.frontend_dir, max_gzip_kb=args.max_gzip_kb)
        print("=== Prism Loop CI Quality Gates (Frontend) ===")
        bundle_info = report["bundle"]
        if isinstance(bundle_info, dict) and "bundles" in bundle_info:
            for b in bundle_info["bundles"]:
                print(
                    f"  Bundle {b['file']}: {b['gzip_kb']} KB gzip "
                    f"({b['raw_kb']} KB raw) [budget < {bundle_info['budget_kb']} KB]"
                )
            print(f"  Eager vendor-charts in index.html: {bundle_info['eager_vendor_charts']}")
            print(f"  Obsolete vendor-charts chunks: {len(bundle_info.get('vendor_chart_chunks', []))}")
        elif isinstance(bundle_info, dict) and "error" in bundle_info:
            print(f"  Bundle check ERROR: {bundle_info['error']}")

        violations = report["violations"]
        print(f"  Paper & Vermilion v2.0 + Architecture CI violations: {len(violations)}")
        for v in violations[:25]:
            print(f"    FAIL: {v}")
        if not ok:
            exit_code = 1

    print(f"Gate Result: {'PASS' if exit_code == 0 else 'FAIL'}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
