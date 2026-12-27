"""
PL-762 Regression & Forensic Test Suite: Enhanced High-Risk Catalyst Guardrail.

Covers:
- TC-762-01: Dec 17 -> Dec 18, 2026 forensic replay (NDX Annual Reconstitution + Quad Witching + BoJ + MU advisory)
             defers below-250D tactical bridge from 20% -> 0% (100% SGOV) with EVENT_BRIDGE_DEFERRED.
- TC-762-02: Same-session 15:50 ET check on Dec 18, 2026 still flags active closing-bell MOC Reconstitution/Witching.
- TC-762-03: US holiday shift (Good Friday on 3rd Friday of April 2025 -> OPEX shifts to Thursday April 17).
- TC-762-04: Zero sizing drag in healthy bull regime (>50D & >250D, calm vol) -> EVENT_WATCH_ADVISORY at 100%.
- TC-762-05: Fail-closed outage preservation (ForexFactory outage on quiet day -> UNVERIFIED_CALENDAR;
             on structural day -> flags algorithmic event while keeping calendar_verified=False).
- TC-762-06: Bellwether earnings ET timezone conversion (no UTC date shift) & escalation (NVDA solo or >=2 Mega-Caps vs MU solo).
- TC-762-07: DailyAdvice narrative honesty (never says "Trend velocity is overextended" when S5 is CLEAR).
"""

from datetime import date, datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from backend.core import market_time
from backend.data_sources import yahoo_direct
from backend.engines.pre_market_engine import PreMarketEngine
from backend.engines.too_busy_engine import TooBusyEngine


NY_TZ = ZoneInfo("America/New_York")


def _dec17_2026_bridge_features(**overrides):
    """Exact Dec 17, 2026 telemetry where ^NDX surged +4.39% above 20D SMA while still below 50D & 250D SMAs."""
    feat = {
        "current_close": 27406.29,
        "previous_close": 26252.68,
        "day_change_pts": 1153.61,
        "ema_10": 26547.81,
        "sma_20": 26568.64,
        "sma_50": 27927.43,
        "sma_250": 27642.94,
        "sma_50_slope_5d_pct": -1.63,
        "prev_above_250": False,
        "ext_50_pct": -1.87,
        "ext_250_pct": -0.86,
        "roc_1_pct": 4.39,
        "roc_5_pct": 5.49,
        "roc_10_pct": -0.74,
        "roc_20_pct": 1.07,
        "d_roc_5_pct": 11.40,
        "z_bb_20": 1.31,
        "rsi_5": 68.73,
        "rsi_10": 56.86,
        "rvol_10_pct": 35.08,
        "vxn_level": 27.11,
        "vix_level": 20.38,
    }
    feat.update(overrides)
    return feat


def test_tc_762_01_dec17_to_dec18_forensic_replay_defers_below_250d_bridge():
    """TC-762-01: Dec 17 night preview catches Dec 18 NDX Reconstitution + Quad Witching + BoJ and defers 20% -> 0%."""
    thu_night = datetime(2026, 12, 17, 21, 19, tzinfo=NY_TZ)
    ff_payload = [
        {
            "title": "BOJ Policy Rate",
            "country": "JPY",
            "impact": "High",
            "date": "2026-12-17T22:00:00-05:00",
            "forecast": "1.50%",
            "previous": "1.25%",
        }
    ]
    mu_earnings = [
        {
            "title": "MU Earnings (After Close)",
            "event_code": "EARNINGS_MU",
            "symbol": "MU",
            "category": "BELLWETHER_EARNINGS",
            "country": "USD",
            "impact": "Medium",
            "date_et": "2026-12-17",
            "time_et": "16:30",
            "session": "AFTER_CLOSE",
            "window_scope": "AFTER_CLOSE",
            "is_today": True,
            "is_high_risk_event": False,
            "escalates_cap": False,
        }
    ]

    import backend.engines.pre_market.calendar as pm_calendar

    real_datetime_mod = pm_calendar.datetime

    class _FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return thu_night.astimezone(tz) if tz is not None else thu_night.replace(tzinfo=None)

    class _FrozenDateTimeMod:
        def __getattr__(self, name):
            if name == "datetime":
                return _FrozenDateTime
            return getattr(real_datetime_mod, name)

    with patch.object(pm_calendar, "datetime", _FrozenDateTimeMod()), \
         patch("backend.engines.pre_market_engine.fetch_json_resilient", return_value=ff_payload), \
         patch.object(PreMarketEngine, "fetch_ndx_bellwether_earnings", return_value=mu_earnings):
        ev_info = PreMarketEngine.get_next_session_macro_events(
            now_et=thu_night, use_live=True, force_refresh=True
        )

    assert ev_info["target_date_et"] == "2026-12-18"
    assert ev_info["calendar_verified"] is True
    codes = {e.get("event_code") for e in ev_info["high_risk_events"]}
    titles = {e.get("title") for e in ev_info["high_risk_events"]}
    assert "NDX_ANNUAL_RECONSTITUTION" in codes
    assert "TRIPLE_WITCHING_QUARTERLY_REBALANCE" in codes
    assert "BOJ Policy Rate" in titles
    assert set(ev_info["catalyst_categories"]) >= {"CENTRAL_BANK_G7", "MARKET_STRUCTURE"}
    assert len(ev_info["advisory_events"]) == 1
    assert ev_info["advisory_events"][0]["symbol"] == "MU"

    # Without guardrail: inverse-vol scaling maps S4 40% -> 20%
    no_guard = TooBusyEngine.evaluate_from_features(
        _dec17_2026_bridge_features(),
        strategy_profile="TOO_BUSY_3X_GROWTH",
        event_guardrail_enabled=False,
    )
    assert no_guard["target_long_pct"] == 20.0

    # With enhanced guardrail: below-250D tactical bridge defers 20% -> 0% (100% SGOV when GLD trend OFF)
    guarded = TooBusyEngine.evaluate_from_features(
        _dec17_2026_bridge_features(
            next_session_date_et=ev_info["target_date_et"],
            next_session_high_risk_events=ev_info["high_risk_events"],
            next_session_advisory_events=ev_info["advisory_events"],
            calendar_source=ev_info["calendar_source"],
            calendar_verified=ev_info["calendar_verified"],
        ),
        strategy_profile="TOO_BUSY_3X_GROWTH",
        event_guardrail_enabled=True,
        gold_trend_state={"trend_on": False, "symbol": "GLD", "reference_symbol": "GLD"},
    )
    assert guarded["target_long_pct"] == 0.0
    assert guarded["target_gold_pct"] == 0.0
    assert guarded["target_cash_pct"] == 100.0
    assert guarded["event_guardrail"]["is_triggered"] is True
    assert guarded["event_guardrail"]["status"] == "EVENT_BRIDGE_DEFERRED"
    assert guarded["event_guardrail"]["pre_event_long_pct"] == 20.0
    assert guarded["event_guardrail"]["post_event_long_pct"] == 0.0
    assert guarded["event_guardrail"]["recommended_entry_window"] == "POST_EVENT_NEXT_SESSION"
    assert len(guarded["event_guardrail"]["advisory_events"]) == 1


def test_tc_762_02_same_session_1550_et_captures_active_moc_reconstitution():
    """TC-762-02: At 15:50 ET on Friday Dec 18 (next_session=Dec 21), active closing-bell MOC events still trigger."""
    fri_1550 = datetime(2026, 12, 18, 15, 50, tzinfo=NY_TZ)
    with patch("backend.engines.pre_market_engine.fetch_json_resilient", return_value=[]):
        ev_info = PreMarketEngine.get_next_session_macro_events(
            now_et=fri_1550, use_live=True, force_refresh=True
        )
    assert ev_info["target_date_et"] == "2026-12-21"
    codes = {e.get("event_code") for e in ev_info["high_risk_events"]}
    assert "NDX_ANNUAL_RECONSTITUTION" in codes
    assert "TRIPLE_WITCHING_QUARTERLY_REBALANCE" in codes
    assert all(e["date_et"] == "2026-12-18" for e in ev_info["high_risk_events"])

    # Pre-Market stand-down on Dec 18 also surfaces Nasdaq-100 Annual Reconstitution
    quotes = {
        "^VXN": {"price": 22.0, "change_pct": 0.0, "is_live": True},
        "^VIX": {"price": 16.0, "change_pct": 0.0, "is_live": True},
        "^VIX3M": {"price": 18.0, "change_pct": 0.0, "is_live": True},
        "NQ=F": {"price": 27400.0, "change_pct": 0.1, "is_live": True},
        "^TNX": {"price": 4.3, "change_pct": 0.0, "is_live": True},
        "DX-Y.NYB": {"price": 103.0, "change_pct": 0.0, "is_live": True},
        "HYG": {"price": 79.0, "change_pct": 0.0, "is_live": True},
    }
    t_range = {"symbol": "TQQQ", "gap_sigma": 0.1, "overnight_gap_pct": 0.3}
    sd = PreMarketEngine.evaluate_stand_down(quotes, t_range, [], [], date(2026, 12, 18))
    assert sd["is_triple_witching"] is True
    assert sd["level"] == "ELEVATED_CAUTION"
    assert any("Reconstitution" in r for r in sd["reasons_en"])


def test_tc_762_03_opex_and_structure_holiday_shift():
    """TC-762-03: April 18, 2025 was Good Friday (3rd Friday) -> OPEX shifts back to Thursday April 17, 2025."""
    assert market_time.is_us_market_holiday(date(2025, 4, 18)) is True
    assert market_time.get_monthly_opex_date(2025, 4) == date(2025, 4, 17)
    assert market_time.is_opex_day(date(2025, 4, 17)) == (True, False)
    assert market_time.is_opex_day(date(2025, 4, 18)) == (False, False)
    # Normal Q3 2026: 3rd Friday is Sept 18, 2026 -> 1 quarterly rebalance event (no Dec annual reconstitution)
    q3_evs = market_time.get_market_structure_events(date(2026, 9, 18))
    assert len(q3_evs) == 1
    assert q3_evs[0]["event_code"] == "TRIPLE_WITCHING_QUARTERLY_REBALANCE"


def test_tc_762_04_healthy_bull_has_zero_sizing_drag():
    """TC-762-04: Healthy bull (>50D & >250D, calm vol) remains 100% invested with EVENT_WATCH_ADVISORY only."""
    struct_evs = market_time.get_market_structure_events(date(2026, 12, 18))
    healthy = {
        "current_close": 29500.0,
        "sma_20": 29000.0,
        "sma_50": 28200.0,
        "sma_250": 26500.0,
        "prev_above_250": True,
        "ext_50_pct": 4.6,
        "ext_250_pct": 11.3,
        "roc_1_pct": 0.4,
        "roc_5_pct": 1.8,
        "roc_10_pct": 3.2,
        "roc_20_pct": 5.5,
        "d_roc_5_pct": 0.6,
        "z_bb_20": 1.0,
        "rsi_5": 61.0,
        "rsi_10": 60.0,
        "rvol_10_pct": 14.5,
        "vxn_level": 18.0,
        "vix_level": 14.0,
        "next_session_date_et": "2026-12-18",
        "next_session_high_risk_events": struct_evs,
    }
    res = TooBusyEngine.evaluate_from_features(healthy, strategy_mode="TOO_BUSY_LONG_ONLY", event_guardrail_enabled=True)
    assert res["target_long_pct"] == 100.0
    assert res["event_guardrail"]["is_triggered"] is False
    assert res["event_guardrail"]["status"] == "EVENT_WATCH_ADVISORY"


def test_tc_762_05_fail_closed_outage_keeps_calendar_unverified():
    """TC-762-05: ForexFactory outage on structural day still detects algorithmic events while keeping calendar_verified=False."""
    fri_1550 = datetime(2026, 12, 18, 15, 50, tzinfo=NY_TZ)
    with patch("backend.engines.pre_market_engine.fetch_json_resilient", return_value=None):
        ev_info = PreMarketEngine.get_next_session_macro_events(
            now_et=fri_1550, use_live=True, force_refresh=True
        )
    assert ev_info["calendar_verified"] is False
    codes = {e.get("event_code") for e in ev_info["high_risk_events"]}
    assert "NDX_ANNUAL_RECONSTITUTION" in codes


def test_tc_762_06_bellwether_earnings_et_timezone_and_escalation():
    """TC-762-06: After-close ET timestamps do not shift into next UTC day; NVDA solo or >=2 Mega-Caps escalate."""
    # 2026-12-17 19:30 EST == 2026-12-18 00:30 UTC (UTC would mis-date this as Dec 18!)
    ts_730pm_et = int(datetime(2026, 12, 17, 19, 30, tzinfo=NY_TZ).astimezone(timezone.utc).timestamp())
    with patch.object(yahoo_direct, "fetch_yahoo_quote_summary", return_value={"earningsTimestamp": ts_730pm_et}):
        detail = yahoo_direct.fetch_yahoo_next_earnings_detail("MU", force_refresh=True)
    assert detail is not None
    assert detail["date_et"] == "2026-12-17"
    assert detail["session"] == "AFTER_CLOSE"

    ref_et = datetime(2026, 12, 17, 15, 50, tzinfo=NY_TZ)

    # Case A: MU solo -> advisory only (escalates_cap=False)
    def _mock_mu_only(sym, force_refresh=False):
        if sym == "MU":
            return {"symbol": "MU", "date_et": "2026-12-17", "time_et": "16:30", "session": "AFTER_CLOSE"}
        return None

    with patch("backend.data_sources.yahoo_direct.fetch_yahoo_next_earnings_detail", side_effect=_mock_mu_only):
        evs_mu = PreMarketEngine.fetch_ndx_bellwether_earnings(ref_et, "2026-12-18", use_live=True, force_refresh=True)
    assert len(evs_mu) == 1 and evs_mu[0]["escalates_cap"] is False

    # Case B: NVDA solo -> escalates to Tier-1 cap
    def _mock_nvda(sym, force_refresh=False):
        if sym == "NVDA":
            return {"symbol": "NVDA", "date_et": "2026-12-17", "time_et": "16:20", "session": "AFTER_CLOSE"}
        return None

    with patch("backend.data_sources.yahoo_direct.fetch_yahoo_next_earnings_detail", side_effect=_mock_nvda):
        evs_nvda = PreMarketEngine.fetch_ndx_bellwether_earnings(ref_et, "2026-12-18", use_live=True, force_refresh=True)
    assert len(evs_nvda) == 1 and evs_nvda[0]["escalates_cap"] is True

    # Case C: AAPL + MSFT cluster (>=2 Mega-Caps) -> both escalate
    def _mock_cluster(sym, force_refresh=False):
        if sym in ("AAPL", "MSFT"):
            return {"symbol": sym, "date_et": "2026-12-17", "time_et": "16:30", "session": "AFTER_CLOSE"}
        return None

    with patch("backend.data_sources.yahoo_direct.fetch_yahoo_next_earnings_detail", side_effect=_mock_cluster):
        evs_cluster = PreMarketEngine.fetch_ndx_bellwether_earnings(ref_et, "2026-12-18", use_live=True, force_refresh=True)
    assert len(evs_cluster) == 2 and all(e["escalates_cap"] is True for e in evs_cluster)


def test_tc_762_07_daily_advice_narrative_honesty():
    """TC-762-07: DailyAdvice never claims 'overextended & decelerating' when S5 is CLEAR."""
    bridge_regime = TooBusyEngine.evaluate_from_features(
        _dec17_2026_bridge_features(),
        strategy_profile="TOO_BUSY_3X_GROWTH",
        event_guardrail_enabled=False,
    )
    bridge_regime["as_of_date"] = "2026-12-17"
    bridge_regime["live_etf_prices"] = {"TQQQ": 51.51, "SGOV": 100.58, "SQQQ": 44.0, "GLD": 334.0}
    with patch.object(TooBusyEngine, "evaluate_live_regime", return_value=bridge_regime):
        adv = TooBusyEngine.get_daily_launch_advice(
            strategy_profile="TOO_BUSY_3X_GROWTH",
            current_long_shares=50,
            current_cash_etf_shares=20,
            cash_balance=2000.0,
            use_live=False,
        )
    assert "overextended" not in adv["daily_advice_en"].lower()
    assert adv["target_long_pct"] == 20.0

    # When EVENT_BRIDGE_DEFERRED sets target=0%, daily_advice explains the catalyst deferral
    deferred_regime = TooBusyEngine.evaluate_from_features(
        _dec17_2026_bridge_features(
            next_session_date_et="2026-12-18",
            next_session_high_risk_events=market_time.get_market_structure_events(date(2026, 12, 18)),
        ),
        strategy_profile="TOO_BUSY_3X_GROWTH",
        event_guardrail_enabled=True,
    )
    deferred_regime["as_of_date"] = "2026-12-17"
    deferred_regime["live_etf_prices"] = {"TQQQ": 51.51, "SGOV": 100.58, "SQQQ": 44.0, "GLD": 334.0}
    with patch.object(TooBusyEngine, "evaluate_live_regime", return_value=deferred_regime):
        adv_def = TooBusyEngine.get_daily_launch_advice(
            strategy_profile="TOO_BUSY_3X_GROWTH",
            current_long_shares=50,
            current_cash_etf_shares=20,
            cash_balance=2000.0,
            use_live=False,
        )
    assert adv_def["target_long_pct"] == 0.0
    assert "CATALYST SHIELD" in adv_def["signal_label_en"]
    assert "Reconstitution" in adv_def["daily_advice_en"]
