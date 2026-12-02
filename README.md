# Prism Loop: Multi-Spectrum Equity & Systematic Index Intelligence Workstation

[English](README.md) | [简体中文](README.zh-CN.md)

[![Release](https://img.shields.io/badge/release-v15.0.0-B84A27.svg)](https://github.com/edzhangcan/ai-investment/tags)
[![Tests](https://img.shields.io/badge/pytest-263_automated_cases-3D6B58.svg)](backend/tests)
[![Design System](https://img.shields.io/badge/UI-Paper_%26_Vermilion_v2.0-B84A27.svg)](#)
[![License](https://img.shields.io/badge/license-MIT-161514.svg)](LICENSE)
[![Accessibility](https://img.shields.io/badge/accessibility-WCAG%20AAA-3D6B58.svg)](#)
[![Markets](https://img.shields.io/badge/markets-US%20%26%20Canada-B57C14.svg)](#)

Prism Loop is a desktop-grade equity research and systematic portfolio workstation built for self-directed investors across US (NYSE/NASDAQ) and Canadian (TSX/TSXV) markets, styled with the **`Paper & Vermilion` (`纸墨朱砂`) Editorial Design System v2.0**. It combines fundamental valuation, 5-year SEC 10-K / SEDAR+ text mining, real-time FOMC & Bank of Canada speech streaming, multi-agent adversarial debates, 3-bucket portfolio tracking, and a **100% decoupled 10-Minute End-of-Day Index Navigator (`Too Busy`)** designed for busy schedules and small accounts (`<$10K`).

Rather than reading hundreds of pages of boilerplate filings or relying on ungrounded AI summaries that invent metrics, investors use Prism Loop to compute mathematical buy zones, surface 5-business-day portfolio catalysts, enforce clear holding discipline, and manage systematic `15:50 EST` index allocations in under 10 minutes a day.

---

## Workstation Previews (`Paper & Vermilion` v2.0)

### Tab 1: Macro Dashboard & On-Demand Central Bank Speech Streamer
Live macroeconomic cycle classification, Big Picture systemic metrics (Modified Buffett Indicator, AIAE, ERP), 4-layer gold topology, and on-demand FOMC / Bank of Canada policy speech NLP streaming.

![Macro Economic Scanner and Central Bank Streamer](docs/screenshots/workstation-full.png)

### Tab 2: News & 5-Day Portfolio Intelligence Briefing (`PL-732`)
Full-width editorial action advice (`HOLD CORE`, `WATCH PULLBACK`, `DEFEND FLOOR`, `SCALE IN READY`, `TRIM EXTENDED`), 5-business-day catalyst/risk filtering, and 18 North American superinvestor commentary letters.

![News and Portfolio Intelligence Briefing](docs/screenshots/workstation-news.png)

### Tab 3: 3-Bucket Stock Tracking & Dynamic Portfolio Valuation
Unified single-accent editorial ledger across **Sector Champions**, **Core Leaders**, and **Gold Nuggets**, paired with **Holdings**, **Watchlist**, and **Regular Discoveries** drawers supporting integer & fractional shares.

![Top Stock Recommendations and 3-Bucket Management](docs/screenshots/workstation-picks.png)

### Tab 4: Technical Overlay, Reverse-DCF & Multi-Agent Debate Arena
3-color CSS-tokenized Recharts curves overlaying 50D / 200D SMAs, DCF fair value brackets, adaptive stop floors, Reverse-DCF implied 10-year CAGRs, and Bull/Bear/CIO research essays.

![Single Stock Deep-Dive and Valuation Overlay](docs/screenshots/workstation-deepdive.png)

### Tab 5: Standalone "Too Busy" 10-Min EOD Index Navigator (`PL-733`–`PL-735`)
Beginner-first decision cockpit featuring an App-Launch Daily Signal Banner, side-by-side **Balanced Long-Only (`TQQQ + SGOV` / `QQC.TO + CBIL.TO`)** vs. **Aggressive Dual Attack (`TQQQ + SQQQ + SGOV`)** tracks, **Live Market News & Dynamic Proposal Rationale**, weekend closing-settlement buffer (`S3`), Plain-Talk analogies, and a 4-Key-Signal checklist synced to live Yahoo Finance quotes.

![Too Busy Standalone 10-Min EOD Decision Cockpit](docs/screenshots/workstation-too-busy.png)

### Cross-Border Two-Account Barbell, Interactive `S1–S7` Attribution & ETF Matrix
Interactive **`S1–S7`** sub-strategy attribution badges (`SHIELD ON → 100% SGOV`, `PROFIT LOCKED → SGOV`, `SAFE BLOCK → 0% SQQQ`, `LONG-ONLY (SHORTS OFF)`), dual-account US (`USD 3x Dual`) + Canada (`CAD 2x Long-Only`) allocation modeling, and `<$10K` SELL-before-BUY whole-share ticket solver.

![Cross-Border Two-Account Barbell and S1-S7 Breakdown](docs/screenshots/workstation-too-busy-duet.png)

### Dark Mode (Warm Obsidian Ink `#161514`) & Bilingual `Noto Serif SC` Editorial View
Warm Obsidian Ink dark canvas (`0%` dark purple-blue) paired with `Noto Serif SC` (`400–600`) across both Chinese headings and narrative prose and `IBM Plex Mono` tabular telemetry.

![Warm Obsidian Dark Mode and Chinese Editorial Typography](docs/screenshots/workstation-dark.png)

---

## Core Architecture (5-Tab Workstation)

### 1. Macro Cycle Scanner & On-Demand Central Bank Policy Streamer (Tab 1)
- **On-Demand Central Bank Speech Streaming**: Streams Federal Reserve (FOMC) and Bank of Canada (BoC) policy remarks via Server-Sent Events (SSE) on request with sentence-level NLP sentiment scoring.
- **Business Cycle Classification**: Maps CPI inflation, policy rates, and 10Y–2Y spreads into Expansion, Slowdown, Contraction, or Recovery.
- **Systemic & Gold Telemetry**: Tracks the Modified Buffett Indicator, AIAE, ERP, and 4-layer Gold Topology (spot momentum, TIPS decoupling, sovereign central bank reserve buying, geopolitical risk).

### 2. News & Portfolio Intelligence Briefing (`PL-732` — Tab 2)
- **5-Business-Day Portfolio Catalysts & Risks**: Filters actionable catalysts and risks strictly within `<= 5` business days tied to `HOLDING` and `WATCHLIST` positions across US and Canadian markets.
- **18 US & Canadian Institutional Investor Desks**: Curated coverage including major Canadian (Giverny, Mawer, EdgePoint, CPPIB, OTPP, Burgundy) and US fundamental managers, with clickable source attribution links.
- **Full-Width Hero Action Advice**: Consolidates per-position pulse cards (`HOLD CORE`, `WATCH PULLBACK`, `DEFEND FLOOR`, `SCALE IN READY`, `TRIM EXTENDED`) across English, Simplified Chinese, and Hybrid views.

### 3. 3-Bucket Stock Lifecycle & Dynamic Portfolio Valuation (Tab 3)
- **Holdings**: Supports both integer and fractional share counts, calculating live market value, unrealized P&L, and real-time portfolio weights without arbitrary allocation ceilings.
- **Watchlist & Regular Discoveries**: Alerts at 95% proximity for Watchlist targets and 90% fair-value discount with moving-average stabilization guards to prevent falling-knife entries.
- **Holdings-Only Adaptive Kill-Switch (`PL-730`)**: Enforces adaptive falsification stops (`COST_BASIS_ATR_STOP`, `RECOVERY_SUPPORT_STOP`, `STRUCTURAL_200D_STOP`) and pre-trade commitment checks.

### 4. Universal Valuation Engine 2.0, Multi-Agent Debate & Filing Miner (Tab 4)
- **Business-Model-Matched Valuation**: Tailors DCF, PB-ROE, Excess Return, Normalized Mid-Cycle FCF, and Regulated Utility DDM formulas by corporate archetype, plus 24h fundamentals caching (`PL-731`).
- **Reverse-DCF Penetration**: Derives the 10-year implied earnings multiple and required CAGR baked into current share prices.
- **Multi-Agent Debate & 5-Year Text Miner**: Runs structured Bull vs. Bear vs. CIO verdicts and compares 5 years of SEC EDGAR / SEDAR+ MD&A disclosures for hidden guidance deletions or litigation risks.

### 5. Standalone "Too Busy" 10-Min EOD Systematic Tool (`PL-733`–`PL-735` — Tab 5)
Built **100% outside and decoupled from core single-stock engines** (`too_busy_engine.py`, `too_busy_guide.py`, `too_busy.py`):
- **Single-Source `S1`–`S7` Engine**: Evaluates `^NDX` daily price-action across trend (`50D/250D SMA`), momentum velocity (`ROC/dROC`), `S3` weekend closing-settlement protection (`Ext_50 <= -6.0% & RSI_10 < 48.0`), 20D reclaim pivots, parabolic deceleration trims (`S5`), and tactical bear shorts (`S6`/`S7` with `RSI(10) >= 30` anti-squeeze floor) with interactive `S1–S7` strategy badges.
- **Live Proposal Rationale & News Context (`PL-735`)**: Dynamically links today's `NQ=F` overnight futures gap, `^VXN` volatility, and live Yahoo `QQQ` headlines directly to the active target allocation (`TQQQ + SGOV` or Canadian `QQC.TO + CBIL.TO`).
- **Beginner Explanation Mode**: Toggleable **`Beginner Plain-Talk Guide: ON / OFF`** with `<BilingualHoverCard>` tooltips and daily-life analogies across 16 entries in `frontend/data/jargon_dictionary.json`.
- **Real-Time Feeds & No-Cache Refresh**: `30s`/`60s` live quote TTLs, `Cache-Control: no-store` headers, one-click **Refresh Live Prices** (on both Tab 5 and the App-Launch Daily Signal Banner), and `60s` open-market auto-polling.
- **Small-Account (`<$10K`) Whole-Share Solver**: Sequences `SELL` orders before `BUY` orders, applies a `10%` hysteresis filter to curb churn, verifies `$25K` PDT exemption (all trades occur once daily at `15:50 EST` and hold overnight), and audits US Taxable wash-sale and Canadian `1.5%` FX conversion traps.
- **US + Canada Cross-Border Barbell & Honest Backtester**: Models dual-account exposure (`USD 3x Dual` + `CAD 2x Long-Only`) and runs multi-decade `^NDX` backtests deducting `2x` historical Fed Funds borrowing drag, `0.95%` expense ratio, and `5 bps` turnover slippage.

---

## Editorial Design System & Capabilities

- **`Paper & Vermilion` Design System v2.0 (`PL-736`)**: Strict `<= 3-color` palette (`90%` Archival Paper `#F4F2EC` / Warm Obsidian Ink `#161514` with `0%` purple-blue, `6%` Terracotta Vermilion `#B84A27`/`#D96B43`, `4%` Muted Celadon Sage `#3D6B58`/`#6FA38B`), `2px` ink masthead rules, crisp `4px–6px` corners, `100%` solid `.prism-modal-content` dialogs, and WCAG AAA contrast.
- **Trilingual Typography Engine (`EN` / `中` / `中/EN`)**: Automatically applies **`Noto Serif SC`** (`400–600`, `line-height: 1.72–1.75`) across both Chinese headings and narrative prose, **`IBM Plex Mono`** (`tabular-nums`) for prices/ratios/tickers, and **`Archivo`** for English UI controls at a strict `>= 12px` floor.
- **App-Launch Daily Signal Banner**: Surfaces today's `15:50 EST` action signal, exact order preview, live market freshness stamp, and inline refresh trigger immediately on app startup.
- **Discord Webhooks & A4 Print Memos**: Push daily macro briefs and valuation triggers directly to Discord, or export clean archival white-background A4 research memos.
- **Lazy Code-Splitting (`PL-731`)**: Tab-level `React.lazy` bundles keep initial entry chunks small and responsive.

---

## Quick Start

### Prerequisites
- **Python**: 3.11 or newer
- **Node.js**: 18.0 or newer
- **Operating Systems**: Windows, macOS, or Linux

### Option 1: 1-Click Launch (Recommended)

#### Windows
1. Double-click `install.bat` once to install backend and frontend dependencies.
2. Double-click `start.bat` to launch both backend and frontend servers. Open `http://localhost:3000`.

#### macOS / Linux
```bash
chmod +x install.sh start.sh
./install.sh
./start.sh
```

### Option 2: Manual Terminal Setup

```powershell
# 1. Start the FastAPI backend server (http://127.0.0.1:8000)
python -m venv backend/venv
.\backend\venv\Scripts\pip install -r backend/requirements.txt
$env:PYTHONPATH="."
.\backend\venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# 2. In a second terminal window, start the Vite React dev server (http://localhost:3000)
cd frontend
npm install
npx vite --port 3000 --host
```

---

## Project Structure

```text
ai-investment/
├── backend/
│   ├── agents/               # Multi-Agent Debate Arena (Bull, Bear, CIO)
│   ├── data_sources/         # Live market feeds, news/investor feeds, SEC EDGAR, SEDAR+
│   ├── engines/              # Macro, DCF Pricing, News Portfolio, TooBusyEngine & TooBusyGuide
│   ├── routers/              # REST & SSE endpoints (macro, news_portfolio, stock, debate, too_busy, alerts)
│   └── tests/                # 263 automated pytest cases across core & standalone suites
├── frontend/
│   ├── data/                 # Bilingual glossary & everyday analogies (jargon_dictionary.json)
│   ├── src/
│   │   ├── components/       # Workstation tabs, TooBusyView + too-busy/*, Launch Banner, Charts, Modals
│   │   ├── api/              # Typed no-store API clients
│   │   ├── i18n/             # EN / ZH / Hybrid translations
│   │   ├── utils/            # Memo printing, formatters, math helpers
│   │   └── types/            # TypeScript contracts
│   └── vite.config.ts
├── docs/
│   ├── too_busy_analysis/    # Standalone "Too Busy" analysis, PRD, and roadmap suite
│   └── screenshots/          # Workstation interface screenshots
├── install.bat / install.sh
└── start.bat / start.sh
```

---

## Automated Verification

Run backend verification suites:
```powershell
$env:PYTHONPATH="."
.\backend\venv\Scripts\python.exe -m pytest backend/tests/test_pl733_too_busy_engine.py -v
.\backend\venv\Scripts\python.exe -m pytest backend/tests/ -v
```

Validate frontend TypeScript types and build production bundles:
```powershell
cd frontend
node .\node_modules\typescript\bin\tsc --noEmit
npm run build
```

---

## Methodology Acknowledgments

Core value-investing principles and valuation guardrails in Prism Loop draw inspiration from:
- **《面基》 (Mianji Podcast)**: Concepts for the Qualified Holder framework (*只做合格持有人*), Bayesian updating (*贝叶斯更新*), the Three-Part Equity Taxonomy (*树/粮/菜*), and pre-trade rules (*《纪律.md》*).
- **老钱日日谈 & Open Research Repositories**: Reverse-DCF narrative penetration (*穿透叙事*), systemic macro indicator boards (*美股看板*), and 4-layer gold topology (*黄金看板*).

---

## License

Distributed under the MIT License. See [LICENSE](LICENSE) for full details.
