"""
SQLModel Database Entities for Local SQLite Persistence
"""

from sqlalchemy import UniqueConstraint
from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime, timezone

def get_utc_now() -> datetime:
    return datetime.now(timezone.utc)

class CompanyDB(SQLModel, table=True):
    __tablename__ = "companies"
    symbol: str = Field(primary_key=True, index=True)
    company_name: str
    market: str  # "US" or "CA"
    currency: str  # "USD" or "CAD"
    industry_sector: str = "Technology"
    last_price: float = 0.0
    updated_at: datetime = Field(default_factory=get_utc_now)

class MacroSnapshotDB(SQLModel, table=True):
    __tablename__ = "macro_snapshots"
    id: Optional[int] = Field(default=None, primary_key=True)
    cycle_stage: str
    cycle_code: str
    fed_tone: str
    boc_tone: str
    cpi_yoy: float
    yield_spread: float
    created_at: datetime = Field(default_factory=get_utc_now)

class GuidanceShiftDB(SQLModel, table=True):
    __tablename__ = "guidance_shifts"
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    year_pair: str
    disclaimer: str
    severity: str
    source_mode: Optional[str] = Field(default="LIVE")
    created_at: datetime = Field(default_factory=get_utc_now)

class UserWatchlistDB(SQLModel, table=True):
    __tablename__ = "user_watchlists"
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(unique=True, index=True)
    company_name: str
    bucket: str = Field(default="WATCHLIST", index=True)  # "HOLDING", "WATCHLIST", "REGULAR"
    target_buy_price: Optional[float] = None
    target_sell_price: Optional[float] = None
    portfolio_allocation_pct: float = 0.0
    buy_in_price: Optional[float] = None
    buy_in_date: Optional[str] = None
    shares_held: Optional[float] = None
    last_sell_price: Optional[float] = None
    last_sell_date: Optional[str] = None
    realized_pnl_pct: Optional[float] = None
    created_at: datetime = Field(default_factory=get_utc_now)
    updated_at: datetime = Field(default_factory=get_utc_now)


class DebateTranscriptDB(SQLModel, table=True):
    __tablename__ = "debate_transcripts"
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    bull_summary: str
    bear_summary: str
    cio_verdict: str
    risk_reward_ratio: float
    judge_summary: str
    bull_rebuttal: Optional[str] = Field(default=None)
    bear_rebuttal: Optional[str] = Field(default=None)
    falsification_price_level: Optional[float] = Field(default=None)
    falsification_trigger_condition: Optional[str] = Field(default=None)
    source_mode: Optional[str] = Field(default="LIVE")
    created_at: datetime = Field(default_factory=get_utc_now)

class PriceAlertLogDB(SQLModel, table=True):
    __tablename__ = "price_alert_logs"
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    company_name: str
    current_price: float
    target_buy_price: float
    notification_channel: str = "IN_APP"  # "IN_APP", "DISCORD", "TELEGRAM"
    status: str = "TRIGGERED"
    message: str = ""
    triggered_at: datetime = Field(default_factory=get_utc_now)

class PushAlertConfigDB(SQLModel, table=True):
    __tablename__ = "push_alert_configs"
    id: Optional[int] = Field(default=None, primary_key=True)
    discord_webhook_url: Optional[str] = Field(default=None)
    is_discord_enabled: bool = Field(default=False)
    enable_buy_alerts: bool = Field(default=True)
    enable_exit_alerts: bool = Field(default=True)
    enable_eod_kanban_alerts: bool = Field(default=True)
    eod_kanban_mode: str = Field(default="DAILY_1550")      # "DAILY_1550" | "CHANGE_ONLY"
    eod_kanban_market: str = Field(default="US")            # "US" | "CA" | "BOTH"
    last_eod_regime_hash: Optional[str] = Field(default=None)
    enable_premarket_alerts: bool = Field(default=True)
    premarket_mode: str = Field(default="DAILY_0920")       # "DAILY_0920" | "HIGH_RISK_ONLY"
    premarket_market: str = Field(default="US")             # "US" | "CA" | "BOTH"
    last_premarket_dispatch_date: Optional[str] = Field(default=None)
    active_strategy_profile: str = Field(default="PRISM_SHIELD_2X")
    updated_at: datetime = Field(default_factory=get_utc_now)

class RecommendationSnapshotDB(SQLModel, table=True):
    __tablename__ = "recommendation_snapshots"
    id: Optional[int] = Field(default=None, primary_key=True)
    country: str = Field(default="US", index=True)  # "US" or "CA"
    category: str = Field(index=True)  # "SECTOR", "OVERALL", "GOLD"
    symbol: str = Field(index=True)
    company_name: str
    category_badge: str
    total_recommendation_score: float
    financial_payload_json: str  # Serialized JSON of recommendation item
    lang: str = Field(default="en", index=True)
    updated_at: datetime = Field(default_factory=get_utc_now)

class ValuationAlertSettingsDB(SQLModel, table=True):
    __tablename__ = "valuation_alert_settings"
    id: Optional[int] = Field(default=None, primary_key=True)
    global_mos_pct: float = Field(default=15.0)  # 10.0 to 30.0%
    technical_anchor_mode: str = Field(default="adaptive_balanced")  # "adaptive_balanced", "strict_200d", "tactical_pullback"
    ticker_overrides_json: str = Field(default="{}")  # JSON string mapping symbol -> {"target_buy": float, "target_sell": float}
    updated_at: datetime = Field(default_factory=get_utc_now)

class TradeDecisionJournalDB(SQLModel, table=True):
    __tablename__ = "trade_decision_journals"
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    q1_urgent_fomo: bool = Field(default=False)
    q2_trend_temperature: str = Field(default="FLAT")  # "FREEZE", "FLAT", "WARM", "HOT"
    q3_crowd_consensus: str = Field(default="")
    q4_bayesian_prior_pct: float = Field(default=60.0)  # Capped at <= 95.0%
    falsification_trigger: str = Field(default="")
    decision_action: str = Field(default="BUY")  # "BUY", "PASS", "WATCH"
    notes: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=get_utc_now)


class PreMarketSnapshotDB(SQLModel, table=True):
    __tablename__ = "pre_market_snapshots"
    __table_args__ = (
        UniqueConstraint("snapshot_date", "market", "symbol", name="uq_premarket_snapshot_day_mkt_sym"),
    )
    id: Optional[int] = Field(default=None, primary_key=True)
    snapshot_date: str = Field(index=True)
    market: str = Field(default="US", index=True)
    symbol: str = Field(index=True)
    is_leveraged_index: bool = Field(default=False)
    captured_at_et: str
    capture_source: str = Field(default="SCHEDULED_0920")
    # Predictions
    temperature_score: float = Field(default=50.0)
    temperature_state: str = Field(default="NEUTRAL")
    stand_down_level: str = Field(default="NORMAL")
    ref_price: float
    expected_low: float
    expected_high: float
    stress_low: float
    stretch_high: float
    em_1sigma_pct: float = Field(default=1.5)
    gap_sigma: float = Field(default=0.0)
    status_flag: str = Field(default="NORMAL_RANGE")
    # Realized & Scores
    realized_open: Optional[float] = Field(default=None)
    realized_high: Optional[float] = Field(default=None)
    realized_low: Optional[float] = Field(default=None)
    realized_close: Optional[float] = Field(default=None)
    close_in_expected_range: Optional[bool] = Field(default=None)
    close_in_stress_range: Optional[bool] = Field(default=None)
    intraday_contained_1sigma: Optional[bool] = Field(default=None)
    range_error_pct: Optional[float] = Field(default=None)
    realized_move_pct: Optional[float] = Field(default=None)
    scored_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=get_utc_now)


class TradeExecutionLogDB(SQLModel, table=True):
    __tablename__ = "trade_execution_logs"
    id: Optional[int] = Field(default=None, primary_key=True)
    trade_date: str = Field(index=True)
    account_bucket: str = Field(default="TFSA_SELF", index=True)  # "TFSA_SELF" | "TFSA_SPOUSE" | "RRSP"
    symbol: str = Field(index=True)
    action: str = Field(default="BUY")  # "BUY" | "SELL"
    shares: float
    fill_price: float
    currency: str = Field(default="CAD")  # "CAD" | "USD"
    fx_rate_cad: float = Field(default=1.0)
    commission_cad: float = Field(default=0.0)
    strategy_profile: str = Field(default="PRISM_SHIELD_2X")
    followed_model: bool = Field(default=True)
    override_reason: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=get_utc_now)


class StockPickSnapshotDB(SQLModel, table=True):
    __tablename__ = "stock_pick_snapshots"
    __table_args__ = (
        UniqueConstraint("pick_date", "symbol", "country", name="uq_stock_pick_day_sym_ctry"),
    )
    id: Optional[int] = Field(default=None, primary_key=True)
    pick_date: str = Field(index=True)
    symbol: str = Field(index=True)
    company_name: str = Field(default="")
    country: str = Field(default="US", index=True)
    category: str = Field(default="SECTOR")
    action_status: str = Field(default="IN_BUY_ZONE")
    batting_zone: str = Field(default="RIGHT_SIDE")
    entry_price: float
    currency: str = Field(default="USD")
    ndx_correlation_1y: Optional[float] = Field(default=None)
    diversifier_tag: str = Field(default="MODERATE_CORR")
    macro_alignment_score: Optional[float] = Field(default=None)
    fundamental_score: Optional[float] = Field(default=None)
    pricing_score: Optional[float] = Field(default=None)
    qqq_entry_price: Optional[float] = Field(default=None)
    spy_entry_price: Optional[float] = Field(default=None)
    return_30d_pct: Optional[float] = Field(default=None)
    qqq_return_30d_pct: Optional[float] = Field(default=None)
    alpha_vs_qqq_30d_pct: Optional[float] = Field(default=None)
    spy_return_30d_pct: Optional[float] = Field(default=None)
    alpha_vs_spy_30d_pct: Optional[float] = Field(default=None)
    return_90d_pct: Optional[float] = Field(default=None)
    qqq_return_90d_pct: Optional[float] = Field(default=None)
    alpha_vs_qqq_90d_pct: Optional[float] = Field(default=None)
    spy_return_90d_pct: Optional[float] = Field(default=None)
    alpha_vs_spy_90d_pct: Optional[float] = Field(default=None)
    return_180d_pct: Optional[float] = Field(default=None)
    qqq_return_180d_pct: Optional[float] = Field(default=None)
    alpha_vs_qqq_180d_pct: Optional[float] = Field(default=None)
    spy_return_180d_pct: Optional[float] = Field(default=None)
    alpha_vs_spy_180d_pct: Optional[float] = Field(default=None)
    scored_30d_at: Optional[datetime] = Field(default=None)
    scored_90d_at: Optional[datetime] = Field(default=None)
    scored_180d_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=get_utc_now)
