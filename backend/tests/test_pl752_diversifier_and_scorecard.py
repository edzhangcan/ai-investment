"""
Automated Pytest Regression Suite for PL-752 (Epic 38: Equity Lab Diversifier Correlation Filter
& 30D / 90D / 180D Forward-Return Alpha Scorecard vs QQQ & SPY):
  TC-752-01 .. TC-752-06
"""

import asyncio
from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool

from backend.database import ensure_schema_migrations, get_session
from backend.engines.recommendation_engine import RecommendationEngine
from backend.main import app
from backend.models.db_models import StockPickSnapshotDB
from backend.services.alert_engine import PriceAlertEngine
from backend.services.stock_pick_scorecard import (
    capture_daily_sniper_picks,
    classify_diversifier_tier,
    compute_daily_return_correlation,
    enrich_recommendation_correlation,
    get_stock_pick_scorecard_summary,
    score_due_stock_picks,
)


@pytest.fixture(name="session")
def session_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session):
    def get_session_override():
        return session

    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def test_tc_752_01_correlation_math_and_diversifier_classification():
    """TC-752-01: Rolling 1Y daily return correlation & <0.55 TRUE_DIVERSIFIER / >=0.75 HIGH_NDX_OVERLAP."""
    base_date = date(2025, 1, 1)
    ndx_series = []
    high_corr_series = []
    low_corr_series = []

    p_ndx = 100.0
    p_hi = 100.0
    p_lo = 100.0
    for i in range(40):
        d = (base_date + timedelta(days=i)).isoformat()
        # Alternating positive/negative waves on ^NDX
        r_ndx = 0.015 if i % 2 == 0 else -0.010
        r_hi = r_ndx * 1.1
        # Orthogonal phase-shifted / inverse return on low-corr asset
        r_lo = 0.008 if (i % 4 < 2) else -0.006
        p_ndx *= (1.0 + r_ndx)
        p_hi *= (1.0 + r_hi)
        p_lo *= (1.0 + r_lo)
        ndx_series.append((d, round(p_ndx, 4)))
        high_corr_series.append((d, round(p_hi, 4)))
        low_corr_series.append((d, round(p_lo, 4)))

    corr_hi = compute_daily_return_correlation(high_corr_series, ndx_series, min_obs=20)
    corr_lo = compute_daily_return_correlation(low_corr_series, ndx_series, min_obs=20)

    assert corr_hi is not None and corr_hi >= 0.95
    assert corr_lo is not None and abs(corr_lo) < 0.55

    t_hi = classify_diversifier_tier(corr_hi)
    t_mid = classify_diversifier_tier(0.64)
    t_lo = classify_diversifier_tier(corr_lo)

    assert t_hi["diversifier_tag"] == "HIGH_NDX_OVERLAP"
    assert t_mid["diversifier_tag"] == "MODERATE_CORR"
    assert t_lo["diversifier_tag"] == "TRUE_DIVERSIFIER"


def test_tc_752_02_recommendation_enrichment_and_hydration():
    """TC-752-02: Enriches NVDA as HIGH_NDX_OVERLAP and XOM as TRUE_DIVERSIFIER during hydration."""
    raw_items = [
        {"symbol": "NVDA", "company_name": "NVIDIA", "current_price": 135.0, "key_metrics": {}},
        {"symbol": "XOM", "company_name": "Exxon Mobil", "current_price": 112.0, "key_metrics": {}},
    ]
    mock_quote = {
        "is_valid": True,
        "current_price": 120.0,
        "previous_close": 119.0,
        "currency": "USD",
        "fifty_day_sma": 115.0,
        "two_hundred_day_sma": 110.0,
    }
    mock_pricing = {
        "is_valid": True,
        "dcf_fair_value": 140.0,
        "ideal_buy_range_min": 110.0,
        "ideal_buy_range_max": 125.0,
        "action_status": "IN_BUY_ZONE",
        "batting_zone": "RIGHT_SIDE",
        "trend_temperature": "WARM",
    }
    with (
        patch("backend.engines.recommendation_engine.DataProviderManager.get_stock_data", return_value=mock_quote),
        patch("backend.engines.recommendation_engine.PricingEngine.evaluate_pricing_and_entry_zone", return_value=mock_pricing),
    ):
        hydrated = RecommendationEngine._hydrate_live_pricing_for_stocks(raw_items, lang="en")

    by_sym = {s["symbol"]: s for s in hydrated}
    assert by_sym["NVDA"]["diversifier_tag"] == "HIGH_NDX_OVERLAP"
    assert by_sym["NVDA"]["ndx_correlation_1y"] >= 0.75
    assert by_sym["XOM"]["diversifier_tag"] == "TRUE_DIVERSIFIER"
    assert by_sym["XOM"]["ndx_correlation_1y"] < 0.55

    # Direct enrichment with sector hint fallback
    custom = {"symbol": "CUSTOMGOLD", "sector": "Gold Mining"}
    enrich_recommendation_correlation(custom, use_live=False)
    assert custom["diversifier_tag"] == "TRUE_DIVERSIFIER"
    assert custom["ndx_correlation_1y"] < 0.55


def test_tc_752_03_stock_pick_snapshot_schema_and_sniper_capture(session: Session):
    """TC-752-03: StockPickSnapshotDB schema & capture filters strictly IN_BUY_ZONE + RIGHT_SIDE idempotently."""
    ensure_schema_migrations()
    ensure_schema_migrations()
    from backend.database import engine as global_engine

    with global_engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(stock_pick_snapshots)")).fetchall()}
    for required in ("pick_date", "symbol", "ndx_correlation_1y", "diversifier_tag", "alpha_vs_qqq_30d_pct", "alpha_vs_spy_180d_pct"):
        assert required in cols

    payload = {
        "sector_overweight_stocks": [
            {
                "symbol": "XOM",
                "company_name": "Exxon Mobil",
                "current_price": 110.0,
                "currency": "USD",
                "action_status": "IN_BUY_ZONE",
                "batting_zone": "RIGHT_SIDE",
            },
            {
                "symbol": "SLB",
                "company_name": "SLB",
                "current_price": 45.0,
                "currency": "USD",
                "action_status": "LEFT_SIDE_WATCH",
                "batting_zone": "LEFT_SIDE",
            },
        ],
        "overall_recommended_stocks": [
            {
                "symbol": "NVDA",
                "company_name": "NVIDIA",
                "current_price": 130.0,
                "currency": "USD",
                "action_status": "OVEREXTENDED",
                "batting_zone": "RIGHT_SIDE",
            }
        ],
        "gold_nugget_stocks": [],
    }
    with patch("backend.engines.too_busy_engine.TooBusyEngine.fetch_live_price", side_effect=[500.0, 600.0]):
        res1 = capture_daily_sniper_picks(session, recommendations_payload=payload, country="US", pick_date="2026-01-05", use_live=False)
    assert res1["captured_count"] == 1
    assert res1["skipped_existing"] == 0

    rows = session.exec(select(StockPickSnapshotDB)).all()
    assert len(rows) == 1
    assert rows[0].symbol == "XOM"
    assert rows[0].diversifier_tag == "TRUE_DIVERSIFIER"
    assert rows[0].qqq_entry_price == 500.0
    assert rows[0].spy_entry_price == 600.0

    # Re-capturing same day must skip existing cleanly
    with patch("backend.engines.too_busy_engine.TooBusyEngine.fetch_live_price", side_effect=[500.0, 600.0]):
        res2 = capture_daily_sniper_picks(session, recommendations_payload=payload, country="US", pick_date="2026-01-05", use_live=False)
    assert res2["captured_count"] == 0
    assert res2["skipped_existing"] == 1


def test_tc_752_04_forward_return_alpha_scoring_30_90_180(session: Session):
    """TC-752-04: Scores 30D / 90D / 180D stock returns & excess alpha vs QQQ & SPY deterministically."""
    pick = StockPickSnapshotDB(
        pick_date="2026-01-01",
        symbol="XOM",
        company_name="Exxon Mobil",
        country="US",
        category="SECTOR",
        action_status="IN_BUY_ZONE",
        batting_zone="RIGHT_SIDE",
        entry_price=100.0,
        currency="USD",
        ndx_correlation_1y=0.34,
        diversifier_tag="TRUE_DIVERSIFIER",
        qqq_entry_price=500.0,
        spy_entry_price=600.0,
    )
    session.add(pick)
    session.commit()

    bars = {
        "XOM": [("2026-01-31", 112.0), ("2026-04-02", 125.0), ("2026-07-01", 140.0)],
        "QQQ": [("2026-01-31", 520.0), ("2026-04-02", 525.0), ("2026-07-01", 550.0)],
        "SPY": [("2026-01-31", 606.0), ("2026-04-02", 618.0), ("2026-07-01", 630.0)],
    }

    # Score at +45 days (only 30D due)
    s1 = score_due_stock_picks(session, as_of_date="2026-02-15", use_live=False, custom_bars=bars)
    assert s1["scored_30d"] == 1
    assert s1["scored_90d"] == 0
    assert s1["scored_180d"] == 0

    session.refresh(pick)
    # XOM +12%, QQQ +4% -> alpha +8%; SPY +1% -> alpha +11%
    assert pick.return_30d_pct == pytest.approx(12.0)
    assert pick.alpha_vs_qqq_30d_pct == pytest.approx(8.0)
    assert pick.alpha_vs_spy_30d_pct == pytest.approx(11.0)
    assert pick.return_90d_pct is None

    # Score at +200 days (90D and 180D become due)
    s2 = score_due_stock_picks(session, as_of_date="2026-07-20", use_live=False, custom_bars=bars)
    assert s2["scored_30d"] == 0
    assert s2["scored_90d"] == 1
    assert s2["scored_180d"] == 1

    session.refresh(pick)
    # 90D: XOM +25%, QQQ +5% -> +20%; 180D: XOM +40%, QQQ +10% -> +30%
    assert pick.alpha_vs_qqq_90d_pct == pytest.approx(20.0)
    assert pick.alpha_vs_qqq_180d_pct == pytest.approx(30.0)


def test_tc_752_05_scorecard_api_endpoints_and_cohort_stats(client: TestClient, session: Session):
    """TC-752-05: GET/POST /api/macro/recommendations/scorecard endpoints & diversifier vs overlap KPIs."""
    session.add(
        StockPickSnapshotDB(
            pick_date=date.today().isoformat(),
            symbol="XOM",
            company_name="Exxon Mobil",
            country="US",
            category="SECTOR",
            entry_price=100.0,
            ndx_correlation_1y=0.34,
            diversifier_tag="TRUE_DIVERSIFIER",
            return_30d_pct=9.0,
            alpha_vs_qqq_30d_pct=6.0,
            alpha_vs_spy_30d_pct=7.0,
        )
    )
    session.add(
        StockPickSnapshotDB(
            pick_date=date.today().isoformat(),
            symbol="NVDA",
            company_name="NVIDIA",
            country="US",
            category="OVERALL",
            entry_price=130.0,
            ndx_correlation_1y=0.84,
            diversifier_tag="HIGH_NDX_OVERLAP",
            return_30d_pct=2.0,
            alpha_vs_qqq_30d_pct=-1.0,
            alpha_vs_spy_30d_pct=0.0,
        )
    )
    session.commit()

    res = client.get("/api/macro/recommendations/scorecard?country=US&auto_score=false&use_live=false")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"
    data = res.json()
    summ = data["summary"]
    assert summ["total_picks"] == 2
    assert summ["true_diversifier_count"] == 1
    assert summ["high_ndx_overlap_count"] == 1
    assert summ["true_diversifier_avg_alpha_30d_vs_qqq_pct"] == pytest.approx(6.0)
    assert summ["high_overlap_avg_alpha_30d_vs_qqq_pct"] == pytest.approx(-1.0)
    assert summ["horizons"]["30d"]["win_rate_vs_qqq_pct"] == pytest.approx(50.0)

    # Test capture & score REST endpoints hermetically
    mock_recs = {
        "sector_overweight_stocks": [
            {
                "symbol": "ENB.TO",
                "company_name": "Enbridge",
                "current_price": 58.0,
                "currency": "CAD",
                "action_status": "IN_BUY_ZONE",
                "batting_zone": "RIGHT_SIDE",
            }
        ],
        "overall_recommended_stocks": [],
        "gold_nugget_stocks": [],
    }
    with patch("backend.engines.recommendation_engine.RecommendationEngine.get_top_recommendations", return_value=mock_recs):
        cap_res = client.post("/api/macro/recommendations/scorecard/capture?country=CA&use_live=false")
        assert cap_res.status_code == 200
        assert cap_res.json()["captured_count"] == 1

    sc_res = client.post("/api/macro/recommendations/scorecard/score?country=ALL&use_live=false")
    assert sc_res.status_code == 200
    assert "scorecard" in sc_res.json()


def test_tc_752_06_scheduler_hook_captures_and_scores_daily(session: Session):
    """TC-752-06: PriceAlertEngine scheduler invokes stock pick scorecard capture & scoring once per day."""
    engine_inst = PriceAlertEngine()
    with (
        patch.object(engine_inst, "evaluate_watchlist_alerts", new=AsyncMock(return_value=[])),
        patch.object(engine_inst, "evaluate_scheduled_triggers", return_value={"dispatched": []}),
        patch("backend.services.execution_ledger_service.evaluate_and_dispatch_barbell_alert", return_value={"status": "ok"}),
        patch("backend.services.stock_pick_scorecard.capture_daily_sniper_picks", return_value={"captured_count": 2}) as mock_cap,
        patch("backend.services.stock_pick_scorecard.score_due_stock_picks", return_value={"scored_30d": 1}) as mock_score,
    ):
        out1 = asyncio.run(engine_inst.evaluate_scheduled_and_conditional_alerts(session))
        assert out1["stock_pick_scorecard"] is not None
        assert mock_cap.call_count == 2  # US + CA
        assert mock_score.call_count == 1

        # Second call same UTC day should not duplicate scorecard capture/score
        out2 = asyncio.run(engine_inst.evaluate_scheduled_and_conditional_alerts(session))
        assert out2["stock_pick_scorecard"] is None
        assert mock_cap.call_count == 2
