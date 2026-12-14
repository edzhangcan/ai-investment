import { DataProvenance } from './common';
import { QuantStrategyProfile } from './quant';

export type StockBucket = 'HOLDING' | 'WATCHLIST' | 'REGULAR';

export interface StockTrackingItem {
  id?: number;
  symbol: string;
  company_name: string;
  bucket: StockBucket;
  target_buy_price?: number;
  target_sell_price?: number;
  portfolio_allocation_pct: number;
  buy_in_price?: number;
  buy_in_date?: string;
  shares_held?: number;
  last_sell_price?: number;
  last_sell_date?: string;
  realized_pnl_pct?: number;
  current_price?: number;
  total_value?: number;
  total_cost?: number;
  unrealized_pnl_dollar?: number;
  unrealized_pnl_pct?: number;
  falsification_floor?: number;
  batting_zone?: string;
  trend_state?: string;
  dcf_fair_value?: number;
  ideal_buy_range_min?: number;
  ideal_buy_range_max?: number;
  action_status?: string;
}

export interface SetBucketPayload {
  symbol: string;
  company_name?: string;
  bucket: StockBucket;
  buy_in_price?: number;
  buy_in_date?: string;
  shares_held?: number;
  target_buy_price?: number;
  target_sell_price?: number;
  portfolio_allocation_pct?: number;
  is_additional_buy?: boolean;
  record_to_ledger?: boolean;
  account_bucket?: LedgerAccountBucket;
  validate_symbol?: boolean;
}

export interface SellHoldingPayload {
  symbol: string;
  sell_off_price: number;
  sell_off_date: string;
  post_sell_bucket: 'REGULAR' | 'WATCHLIST';
  notes?: string;
}

export interface StockBucketStatusResponse {
  symbol: string;
  bucket: StockBucket;
  is_holding: boolean;
  is_watchlist: boolean;
  data?: StockTrackingItem | null;
}

// PL-722: News & Portfolio Intelligence Types
export interface PortfolioNewsItem {
  id: string;
  symbol: string;
  company_name: string;
  market: 'US' | 'CA';
  bucket: 'HOLDING' | 'WATCHLIST' | 'MARKET';
  title: string;
  summary: string;
  portfolio_impact_note: string;
  source: string;
  url: string;
  published_at: string;
  credibility_tier: string;
  sentiment: 'BULLISH' | 'BEARISH' | 'NEUTRAL' | 'RISK_ALERT';
  relevance_score: number;
  age_days?: number;
  is_recent?: boolean;
}

export interface KeyInvestorPost {
  id: string;
  investor_name: string;
  institution: string;
  market: 'US' | 'CA' | 'NORTH_AMERICA';
  title: string;
  commentary: string;
  key_takeaway: string;
  related_symbols: string[];
  matched_bucket: 'HOLDING' | 'WATCHLIST' | 'MARKET';
  stance: 'BULLISH' | 'CAUTIOUS' | 'DEFENSIVE' | 'HIGH_CONVICTION';
  published_at: string;
  source_url: string;
  age_days?: number;
  is_recent?: boolean;
}

export type ActionSignalTag = 'HOLD_CORE' | 'SCALE_IN_READY' | 'DEFEND_FLOOR' | 'WATCH_PULLBACK' | 'TRIM_EXTENDED';

export interface TacticalAdviceItem {
  symbol: string;
  bucket: 'HOLDING' | 'WATCHLIST' | 'PORTFOLIO';
  market: 'US' | 'CA';
  category: 'ACTION' | 'OPPORTUNITY' | 'RISK';
  urgency: 'HIGH' | 'MEDIUM' | 'LOW';
  headline: string;
  rationale: string;
  tactical_instruction: string;
  time_horizon: string;
  reference_price?: number | null;
  threshold_price?: number | null;
  source_url?: string;
  source_name?: string;
  action_tag?: ActionSignalTag | null;
  action_tag_explanation?: string | null;
  // PL-732: Consolidated position pulse telemetry inside Hero Action Advice
  company_name?: string | null;
  currency?: string;
  current_price?: number | null;
  buy_in_price?: number | null;
  unrealized_pnl_pct?: number | null;
  portfolio_allocation_pct?: number | null;
  falsification_floor?: number | null;
  target_buy_price?: number | null;
  distance_to_target_pct?: number | null;
  batting_zone?: string | null;
  trend_state?: string | null;
  related_news_count?: number;
}

export interface DailyPortfolioBriefing {
  date_label: string;
  market_regime_context: string;
  executive_summary: string;
  action_advice: TacticalAdviceItem[];
  opportunities: TacticalAdviceItem[];
  risks: TacticalAdviceItem[];
}

export interface TrackedPositionPulse {
  symbol: string;
  company_name: string;
  market: 'US' | 'CA';
  currency: string;
  bucket: 'HOLDING' | 'WATCHLIST';
  current_price: number;
  buy_in_price?: number | null;
  target_buy_price?: number | null;
  falsification_floor?: number | null;
  unrealized_pnl_pct?: number | null;
  distance_to_target_pct?: number | null;
  distance_to_floor_pct?: number | null;
  portfolio_allocation_pct: number;
  batting_zone: string;
  trend_state: string;
  related_news_count: number;
  latest_headline?: string | null;
  latest_news_url?: string | null;
  latest_news_source?: string | null;
  day_signal: ActionSignalTag;
  day_signal_explanation?: string;
}

export interface PortfolioSummaryMeta {
  holdings_count: number;
  watchlist_count: number;
  total_portfolio_value: number;
  active_catalyst_count: number;
  is_demo_portfolio: boolean;
  holding_symbols: string[];
  watchlist_symbols: string[];
}

export interface PortfolioNewsAnalysisResponse {
  portfolio_summary: PortfolioSummaryMeta;
  briefing: DailyPortfolioBriefing;
  news_feed: PortfolioNewsItem[];
  investor_posts: KeyInvestorPost[];
  tracked_positions: TrackedPositionPulse[];
  provenance: DataProvenance;
}



// PL-731.4.2: Typed API Request / Response Contracts

export interface AddWatchlistPayload {
  symbol: string;
  company_name?: string;
  target_buy_price?: number | null;
  target_sell_price?: number | null;
  portfolio_allocation_pct?: number;
  bucket?: StockBucket;
}

export interface PushAlertConfigResponse {
  discord_webhook_url?: string | null;
  is_discord_enabled: boolean;
  enable_buy_alerts?: boolean;
  enable_exit_alerts?: boolean;
  enable_eod_kanban_alerts?: boolean;
  eod_kanban_mode?: 'DAILY_1550' | 'CHANGE_ONLY' | string;
  eod_kanban_market?: 'US' | 'CA' | 'BOTH' | string;
  last_eod_regime_hash?: string | null;
  enable_premarket_alerts?: boolean;
  premarket_mode?: 'DAILY_0920' | 'HIGH_RISK_ONLY' | string;
  premarket_market?: 'US' | 'CA' | 'BOTH' | string;
  last_premarket_dispatch_date?: string | null;
  active_strategy_profile?: QuantStrategyProfile | string;
  status?: string;
}

export interface DiscordAlertDispatchResponse {
  status?: string;
  success?: boolean;
  details?: { success?: boolean; [key: string]: unknown };
  error?: string;
  detail?: string;
  message?: string;
}

export interface ValuationTickerOverride {
  target_buy?: number | null;
  target_sell?: number | null;
}

export interface ValuationAlertSettings {
  global_mos_pct: number;
  technical_anchor_mode: string;
  ticker_overrides: Record<string, ValuationTickerOverride>;
}

export interface ResetValuationSettingsResponse {
  status?: string;
  settings?: ValuationAlertSettings;
}

export interface PriceAlertHistoryItem {
  id: number;
  symbol: string;
  company_name: string;
  current_price: number;
  target_buy_price: number;
  status?: string;
  message?: string;
  triggered_at?: string;
  notification_channel?: string;
}

// PL-733 & PL-734: Standalone "Too Busy" 10-Min EOD Systematic Tool & Beginner Decision Clarity Types

export type LedgerAccountBucket = 'TFSA_SELF' | 'TFSA_SPOUSE' | 'RRSP';

export interface TradeExecutionLogItem {
  id: number;
  trade_date: string;
  account_bucket: LedgerAccountBucket | string;
  symbol: string;
  action: 'BUY' | 'SELL' | string;
  shares: number;
  fill_price: number;
  currency: 'CAD' | 'USD' | string;
  fx_rate_cad: number;
  commission_cad: number;
  notional_cad: number;
  strategy_profile: QuantStrategyProfile | string;
  followed_model: boolean;
  override_reason?: string | null;
  created_at?: string | null;
}

export interface CreateExecutionPayload {
  trade_date?: string;
  account_bucket: LedgerAccountBucket;
  symbol: string;
  action: 'BUY' | 'SELL';
  shares: number;
  fill_price: number;
  currency?: 'CAD' | 'USD';
  fx_rate_cad?: number;
  commission_cad?: number;
  strategy_profile?: QuantStrategyProfile;
  followed_model: boolean;
  override_reason?: string | null;
}

export interface LedgerAttributionResponse {
  year: number;
  account_bucket: string;
  initial_capital_cad: number;
  current_cad_nav: number;
  cash_cad: number;
  holdings_value_cad: number;
  total_realized_pnl_cad: number;
  total_unrealized_pnl_cad: number;
  total_commissions_cad: number;
  cra_tfsa_counter: {
    year: number;
    tfsa_trade_count_ytd: number;
    tfsa_self_ytd: number;
    tfsa_spouse_ytd: number;
    rrsp_ytd: number;
    zone: 'GREEN' | 'CAUTION' | 'HIGH_CHURN_WARNING' | string;
    soft_green_max: number;
    caution_max: number;
    label_en: string;
    label_zh: string;
  };
  behavioral_attribution: {
    followed_trades: number;
    override_trades: number;
    model_followed_pnl_cad: number;
    override_pnl_cad: number;
    override_alpha_cad: number;
  };
  open_positions: Array<{
    account_bucket: string;
    symbol: string;
    shares: number;
    avg_cost_cad: number;
    mark_price_cad: number;
    market_value_cad: number;
    unrealized_pnl_cad: number;
  }>;
  monthly_retro: Array<{
    month: string;
    trade_count: number;
    tfsa_trades: number;
    followed_count: number;
    override_count: number;
    gross_turnover_cad: number;
    commissions_cad: number;
    realized_pnl_cad: number;
  }>;
  equity_curve: Array<{
    date: string;
    real_cad_nav: number;
    model_cad_nav: number;
  }>;
}

export interface UnifiedRiskBudgetResponse {
  strategy_profile: string;
  total_portfolio_cad: number;
  index_sleeve_cad: number;
  index_target_long_pct: number;
  index_leverage: number;
  satellite_total_cad: number;
  satellite_weight_pct: number;
  satellite_cap_pct: number;
  single_stock_cap_pct: number;
  effective_ndx_beta: number;
  index_beta_contribution: number;
  satellite_beta_contribution: number;
  beta_cap: number;
  projected_1_5sigma_pct: number;
  projected_1_5sigma_cad: number;
  rvol_ndx_10_pct: number;
  is_barbell_compliant: boolean;
  single_stock_breaches: Array<{ symbol: string; weight_pct: number; cap_pct: number }>;
  satellite_cap_breached: boolean;
  beta_cap_breached: boolean;
  breaches: Array<{ code: string; message_en: string; message_zh: string }>;
  satellites: Array<{
    symbol: string;
    company_name: string;
    shares: number;
    value_cad: number;
    weight_pct: number;
    beta_vs_ndx: number;
    breaches_4pct_cap: boolean;
  }>;
}

