"""
Pydantic Data Schemas & Strongly-Typed Domain Models
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Literal

class DataProvenanceSchema(BaseModel):
    source_mode: Literal["LIVE", "CACHED", "SIMULATED_FALLBACK"] = "LIVE"
    provider: str = "yfinance"
    fetched_at: str = ""
    staleness_seconds: int = 0
    warning_banner: Optional[str] = None

class EarningsQualitySchema(BaseModel):
    operating_cash_flow: float = 0.0
    net_income: float = 0.0
    stock_based_compensation: float = 0.0
    cash_conversion_ratio: float = 1.0
    sloan_accruals_ratio: float = 0.0
    sbc_pct_of_fcf: float = 0.0
    quality_rating: Literal["HIGH", "MODERATE", "LOW_ACCRUAL_RISK"] = "HIGH"
    forensic_flags: List[str] = Field(default_factory=list)

class SensitivityCellSchema(BaseModel):
    wacc: float
    terminal_growth: float
    fair_value: float
    upside_pct: float

class ValuationBridgeSchema(BaseModel):
    pv_10y_fcf: float = 0.0
    pv_terminal_value: float = 0.0
    enterprise_value: float = 0.0
    plus_cash: float = 0.0
    less_total_debt: float = 0.0
    less_sbc_annual: float = 0.0
    equity_value: float = 0.0
    implied_shares: float = 1.0
    implied_shares_effective: Optional[float] = None
    terminal_exit_multiple_used: Optional[float] = None
    net_buyback_yield_used: Optional[float] = None
    fair_value_per_share: float = 0.0
    dynamic_wacc_used: float = 0.08
    valuation_outlier_warning: bool = False
    currency_conversion_note: Optional[str] = None

from enum import Enum

class StockTaxonomyEnum(str, Enum):
    TREE = "TREE"           # 种树: High-ROIC secular FCF compounder (~5% of equities)
    GRAIN = "GRAIN"         # 种粮: Cyclical/Value/Dividend cash cow (~15% of equities)
    VEGETABLE = "VEGETABLE" # 种菜: Negative-FCF or dilutive stock (~80% of equities)

class BullArgumentSchema(BaseModel):
    agent: str
    key_points: List[str]
    upside_catalyst: str

class BearArgumentSchema(BaseModel):
    agent: str
    key_points: List[str]
    downside_risk: str

class CIOVerdictSchema(BaseModel):
    agent: str
    verdict: str
    position_sizing_advice: str
    recommended_buy_bracket: str
    risk_reward_ratio: float
    judge_summary: str
    empirical_proof_verified: bool
    discipline_audit: Optional[Dict[str, Any]] = None

class DebateSchema(BaseModel):
    symbol: str
    bull_argument: BullArgumentSchema
    bear_argument: BearArgumentSchema
    cio_verdict: CIOVerdictSchema
    bull_rebuttal: Optional[str] = None
    bear_rebuttal: Optional[str] = None
    falsification_price_level: Optional[float] = None
    falsification_trigger_condition: Optional[str] = None
    provenance: Optional[DataProvenanceSchema] = None

DebateTranscriptSchema = DebateSchema

# PL-722: News & Portfolio Analysis Schemas
class PortfolioNewsItemSchema(BaseModel):
    id: str
    symbol: str
    company_name: str = ""
    market: Literal["US", "CA"] = "US"
    bucket: Literal["HOLDING", "WATCHLIST", "MARKET"] = "MARKET"
    title: str
    summary: str
    portfolio_impact_note: str
    source: str
    url: str = "https://finance.yahoo.com"
    published_at: str
    credibility_tier: str = "Tier-1 Institutional Media"
    sentiment: Literal["BULLISH", "BEARISH", "NEUTRAL", "RISK_ALERT"] = "NEUTRAL"
    relevance_score: float = 50.0
    age_days: Optional[int] = None
    is_recent: Optional[bool] = True

class KeyInvestorPostSchema(BaseModel):
    id: str
    investor_name: str
    institution: str
    market: Literal["US", "CA", "NORTH_AMERICA"] = "US"
    title: str
    commentary: str
    key_takeaway: str
    related_symbols: List[str] = Field(default_factory=list)
    matched_bucket: Literal["HOLDING", "WATCHLIST", "MARKET"] = "MARKET"
    stance: Literal["BULLISH", "CAUTIOUS", "DEFENSIVE", "HIGH_CONVICTION"] = "HIGH_CONVICTION"
    published_at: str
    source_url: str = "https://www.sec.gov/edgar/searchedgar/companysearch"
    age_days: Optional[int] = None
    is_recent: Optional[bool] = True

class TacticalAdviceItemSchema(BaseModel):
    symbol: str
    bucket: Literal["HOLDING", "WATCHLIST", "PORTFOLIO"] = "PORTFOLIO"
    market: Literal["US", "CA"] = "US"
    category: Literal["ACTION", "OPPORTUNITY", "RISK"] = "ACTION"
    urgency: Literal["HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    headline: str
    rationale: str
    tactical_instruction: str
    time_horizon: str = "Today & Tomorrow"
    reference_price: Optional[float] = None
    threshold_price: Optional[float] = None
    source_url: str = "https://finance.yahoo.com"
    source_name: str = "Financial Media"
    action_tag: Optional[Literal["HOLD_CORE", "SCALE_IN_READY", "DEFEND_FLOOR", "WATCH_PULLBACK", "TRIM_EXTENDED"]] = None
    action_tag_explanation: Optional[str] = None
    # PL-732: Consolidated position pulse telemetry inside Hero Action Advice
    company_name: Optional[str] = None
    currency: str = "USD"
    current_price: Optional[float] = None
    buy_in_price: Optional[float] = None
    unrealized_pnl_pct: Optional[float] = None
    portfolio_allocation_pct: Optional[float] = None
    falsification_floor: Optional[float] = None
    target_buy_price: Optional[float] = None
    distance_to_target_pct: Optional[float] = None
    batting_zone: Optional[str] = None
    trend_state: Optional[str] = None
    related_news_count: int = 0

class DailyPortfolioBriefingSchema(BaseModel):
    date_label: str
    market_regime_context: str
    executive_summary: str
    action_advice: List[TacticalAdviceItemSchema] = Field(default_factory=list)
    opportunities: List[TacticalAdviceItemSchema] = Field(default_factory=list)
    risks: List[TacticalAdviceItemSchema] = Field(default_factory=list)

class TrackedPositionPulseSchema(BaseModel):
    symbol: str
    company_name: str
    market: Literal["US", "CA"] = "US"
    currency: str = "USD"
    bucket: Literal["HOLDING", "WATCHLIST"] = "WATCHLIST"
    current_price: float = 0.0
    buy_in_price: Optional[float] = None
    target_buy_price: Optional[float] = None
    falsification_floor: Optional[float] = None
    unrealized_pnl_pct: Optional[float] = None
    distance_to_target_pct: Optional[float] = None
    distance_to_floor_pct: Optional[float] = None
    portfolio_allocation_pct: float = 0.0
    batting_zone: str = "RIGHT_SIDE"
    trend_state: str = "WARM"
    related_news_count: int = 0
    latest_headline: Optional[str] = None
    latest_news_url: Optional[str] = None
    latest_news_source: Optional[str] = None
    day_signal: Literal["HOLD_CORE", "SCALE_IN_READY", "DEFEND_FLOOR", "WATCH_PULLBACK", "TRIM_EXTENDED"] = "HOLD_CORE"
    day_signal_explanation: str = ""

class PortfolioSummaryMetaSchema(BaseModel):
    holdings_count: int = 0
    watchlist_count: int = 0
    total_portfolio_value: float = 0.0
    active_catalyst_count: int = 0
    is_demo_portfolio: bool = False
    holding_symbols: List[str] = Field(default_factory=list)
    watchlist_symbols: List[str] = Field(default_factory=list)

class PortfolioNewsAnalysisResponseSchema(BaseModel):
    portfolio_summary: PortfolioSummaryMetaSchema
    briefing: DailyPortfolioBriefingSchema
    news_feed: List[PortfolioNewsItemSchema] = Field(default_factory=list)
    investor_posts: List[KeyInvestorPostSchema] = Field(default_factory=list)
    tracked_positions: List[TrackedPositionPulseSchema] = Field(default_factory=list)
    provenance: DataProvenanceSchema
