"""PL-760 (Epic 46): Pre-Market Precision, EOD 5-Signal Regime Checklist, No Fake Dates & Macro ^IRX Tests."""

from datetime import date, datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from backend.data_sources.fred_client import MacroDataClient
from backend.data_sources.news_client import parse_published_date
from backend.engines.macro_engine import MacroEngine
from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.too_busy_engine import TooBusyEngine
from backend.main import app
from backend.models.db_models import PreMarketSnapshotDB
from backend.services.market_prewarmer import MarketPreWarmer
from backend.services.pre_market_scorecard import (
    _fetch_realized_daily_ohlc_for_symbol,
    capture_premarket_snapshots,
    get_scorecard_summary,
)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def isolated_db():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(eng)
    with Session(eng) as s:
        yield s


def test_tc_760_01_nq_1600_et_anchor_and_asia_in_progress():
    """TC-760-01: NQ=F slice anchors on 16:00 ET cash close (not 17:45) and emits ASIA_IN_PROGRESS pre-03:00."""
    ny_tz = ZoneInfo("America/New_York")
    # Day 1 16:00 bar = 21000.0; Day 1 17:45 Globex bar = 21150.0; Day 1 20:00 Asia bar = 21040.0
    bars = [
        {"dt_et": datetime(2026, 12, 9, 16, 0, tzinfo=ny_tz), "open": 20990.0, "high": 21010.0, "low": 20985.0, "close": 21000.0, "volume": 5000.0},
        {"dt_et": datetime(2026, 12, 9, 17, 45, tzinfo=ny_tz), "open": 21140.0, "high": 21160.0, "low": 21130.0, "close": 21150.0, "volume": 1200.0},
        {"dt_et": datetime(2026, 12, 9, 20, 0, tzinfo=ny_tz), "open": 21030.0, "high": 21060.0, "low": 21020.0, "close": 21040.0, "volume": 1500.0},
    ]
    res = PreMarketEngine.slice_nq_sessions_and_profile(bars, ref_now_et=datetime(2026, 12, 9, 22, 0, tzinfo=ny_tz))
    assert res["prior_cash_close"] == 21000.0
    assert res["sweep_status"] == "ASIA_IN_PROGRESS"


def test_tc_760_02_tuple_aligned_atr_vwap2d_intraday_scale_and_earnings_iv_flag():
    """TC-760-02: ranges.py tuple-aligns OHLC for ATR, exposes vwap_2d, scales IV by sqrt(0.65), flags earnings IV."""
    ny_tz = ZoneInfo("America/New_York")
    daily_mock = {
        "meta": {"currency": "USD", "shortName": "NVIDIA Corp", "regularMarketPrice": 140.0},
        "indicators": {
            "quote": [
                {
                    # Unequal None patterns should align safely via zip
                    "high": [132.0, None] + [138.0 + 0.2 * i for i in range(25)],
                    "low": [128.0, 129.0] + [134.0 + 0.2 * i for i in range(25)],
                    "close": [130.0, 131.0] + [136.0 + 0.2 * i for i in range(25)],
                }
            ]
        },
    }
    ts_base = int(datetime(2026, 12, 9, 9, 30, tzinfo=ny_tz).timestamp())
    prepost_mock = {
        "timestamp": [ts_base + 300 * k for k in range(10)],
        "indicators": {
            "quote": [
                {
                    "open": [140.0] * 10,
                    "high": [141.0] * 10,
                    "low": [139.0] * 10,
                    "close": [140.2] * 10,
                    "volume": [1000.0] * 10,
                }
            ]
        },
    }

    def fake_chart(sym, q, timeout=5.0, force_refresh=False):
        return prepost_mock if "interval=5m" in q else daily_mock

    with patch.object(PreMarketEngine, "_fetch_yahoo_chart", side_effect=fake_chart), patch.object(
        PreMarketEngine, "_fetch_next_earnings_date", return_value="2026-12-11"
    ):
        rng = PreMarketEngine.predict_asset_range(
            "NVDA",
            is_leveraged_index=False,
            vxn_price=24.0,
            use_live=True,
            now_override=datetime(2026, 12, 10, 8, 30, tzinfo=ny_tz),
        )
    assert rng["atr_14"] > 0
    assert rng["vwap_2d"] == rng["vwap_5d"] is not None
    assert rng["days_to_earnings"] == 1
    assert rng["earnings_iv_warning"] is True
    assert rng["status_flag"] == "EARNINGS_HOT_ZONE"


def test_tc_760_03_strategy_profile_capture_prewarmer_and_regime_hint(client: TestClient):
    """TC-760-03: /scorecard/capture honors strategy_profile and eod_regime_hint carries bond/lock fields."""
    cap = client.post("/api/pre-market/scorecard/capture?market=US&strategy_profile=PRISM_SHIELD_2X&use_live=false")
    assert cap.status_code == 200
    body = cap.json()
    syms = {r["symbol"] for r in body["scorecard"]["snapshots"]}
    assert "QLD" in syms

    briefing = PreMarketEngine.generate_pre_market_briefing(
        market="US", use_live=False, strategy_profile="MULTI_ASSET_1X_CONSERVATIVE"
    )
    hint = briefing["eod_regime_hint"]
    assert hint is not None
    assert "target_bond_pct" in hint
    assert "rebalance_locked" in hint
    assert MarketPreWarmer._resolve_active_strategy_profile() == "PRISM_SHIELD_2X"


def test_tc_760_04_late_manual_ungraded_and_6mo_lookback(isolated_db: Session):
    """TC-760-04: Post-10:00 manual capture tags LATE_MANUAL_UNGRADED (excluded from KPI rate) & OHLC fetches 6mo."""
    ny_tz = ZoneInfo("America/New_York")
    t_1115 = datetime(2026, 12, 8, 11, 15, tzinfo=ny_tz)
    brief = PreMarketEngine.generate_pre_market_briefing(market="US", use_live=False, now_override=t_1115)
    res = capture_premarket_snapshots(isolated_db, brief, capture_source="MANUAL", now_et=t_1115)
    assert res["capture_source"] == "LATE_MANUAL_UNGRADED"

    # Even if realized bar arrives, LATE_MANUAL_UNGRADED stays excluded from graded KPI scored_count
    row = isolated_db.query(PreMarketSnapshotDB).first()
    row.scored_at = datetime.now(timezone.utc)
    row.realized_close = row.ref_price
    row.close_in_expected_range = True
    row.close_in_stress_range = True
    isolated_db.add(row)
    isolated_db.commit()

    summary = get_scorecard_summary(isolated_db, market="US", days=30)
    assert summary["summary"]["total_snapshots"] == 1
    assert summary["summary"]["scored_count"] == 0

    with patch("backend.services.pre_market_scorecard.MarketDataGateway.fetch_chart", return_value=None) as m_fetch:
        _fetch_realized_daily_ohlc_for_symbol("QQQ")
        assert m_fetch.call_args.kwargs["range_str"] == "6mo"


def test_tc_760_05_news_force_refresh_and_iso_rfc_dates():
    """TC-760-05: parse_published_date handles fractional ISO & RFC-2822; news honors force_refresh."""
    d_iso = parse_published_date("2026-12-14T08:15:30.123456Z")
    d_rfc = parse_published_date("Mon, 14 Dec 2026 13:30:00 GMT")
    assert d_iso is not None and d_iso.year == 2026 and d_iso.hour == 8
    assert d_rfc is not None and d_rfc.year == 2026 and d_rfc.hour == 13

    with patch("backend.data_sources.news_client.NewsClient.fetch_batch_stock_news", return_value={}) as m_news:
        PreMarketEngine._fetch_overnight_news(["QQQ"], use_live=True, force_refresh=True)
        assert m_news.call_args.kwargs["force_refresh"] is True


def test_tc_760_06_five_signal_regime_checklist_honesty():
    """TC-760-06: EOD guide builds 5 honest signals and never labels LATE_BULL_BREAKDOWN as BULL SEASON."""
    breakdown = {
        "current_close": 19300.0,
        "previous_close": 19500.0,
        "day_change_pts": -200.0,
        "ema_10": 19600.0,
        "sma_20": 19750.0,
        "sma_50": 20300.0,
        "sma_50_slope_5d_pct": -0.75,
        "sma_250": 20000.0,
        "drawdown_250d_pct": -14.5,
        "trend_cross_state": "LATE_BULL_BREAKDOWN",
        "prev_above_250": False,
        "ext_50_pct": -4.93,
        "ext_250_pct": -3.5,
        "roc_1_pct": -1.03,
        "roc_5_pct": -3.8,
        "roc_10_pct": -5.1,
        "roc_20_pct": -8.2,
        "d_roc_5_pct": -1.4,
        "z_bb_20": -1.7,
        "rsi_5": 29.0,
        "rsi_10": 32.0,
        "rvol_10_pct": 31.0,
        "vxn_level": 31.5,
        "vix_level": 25.0,
    }
    reg = TooBusyEngine.evaluate_from_features(breakdown, strategy_profile="PRISM_SHIELD_2X", market="US")
    guide = TooBusyEngine.build_beginner_decision_guide(reg, market_news=[])
    sigs = guide["key_signals_checklist"]
    assert [s["id"] for s in sigs] == [
        "sig_macro_climate",
        "sig_50d",
        "sig_velocity_dd",
        "sig_rsi",
        "sig_vol_stress",
    ]
    assert sigs[0]["traffic_light"] == "RED"
    assert "BULL SEASON" not in sigs[0]["status_badge_en"]
    assert sigs[3]["traffic_light"] != "GREEN"
    assert sigs[4]["traffic_light"] == "RED"


def test_tc_760_07_no_fabricated_december_strings_or_fake_news():
    """TC-760-07: Purged hardcoded 2026-11-27 / 45.29 / +8.14% / Dec 1st / Jobs Week & fake December news."""
    reg = TooBusyEngine.evaluate_live_regime(strategy_profile="PRISM_SHIELD_2X", use_live=False)
    news_off = TooBusyEngine.fetch_market_news(use_live=False)
    assert len(news_off) == 1
    assert "Month-End & Early-December" not in news_off[0]["title"]

    guide_blob = str(reg["beginner_decision_guide"])
    for forbidden in ("2026-11-27", "45.29", "+8.14%", "Dec 1st", "Jobs Week"):
        assert forbidden not in guide_blob, f"Hardcoded legacy string leaked: {forbidden}"

    with patch("backend.engines.too_busy.regime.fetch_json_resilient", return_value=None):
        assert TooBusyEngine.fetch_market_news(use_live=True, force_refresh=True) == []


def test_tc_760_08_macro_irx_drag_and_updated_policy_rates():
    """TC-760-08: BoC 2.75% / Fed 4.125% (2026-12-09) and live ^IRX drag feed provenance work cleanly."""
    snap = MacroDataClient.get_latest_macro_data()
    assert snap["us_macro"]["fed_funds_rate"] == 4.125
    assert snap["ca_macro"]["boc_overnight_rate"] == 2.75
    assert snap["policy_rates_meta"]["boc_rate_as_of"] == "2026-12-09"

    qr_off = MacroEngine.get_quant_regime(use_live=False)
    rd = qr_off["rates_and_drag"]
    assert rd["fed_funds_pct"] == 4.125
    assert rd["boc_rate_pct"] == 2.75
    assert rd["policy_rates_provenance"]["source_mode"] == "STATIC_POLICY_BENCHMARK"
    assert rd["irx_tbill_pct"] == 4.12
