export interface HistoricalPricePoint {
  date: string;
  close: number;
  volume?: number | null;
}

export interface StockData {
  is_valid?: boolean;
  error?: string;
  symbol: string;
  company_name: string;
  market: 'US' | 'CA';
  currency: 'USD' | 'CAD' | string;
  current_price?: number | null;
  previous_close?: number | null;
  fifty_day_sma?: number | null;
  two_hundred_day_sma?: number | null;
  pe_ratio?: number | null;
  ps_ratio?: number | null;
  ev_ebitda?: number | null;
  free_cash_flow?: number | null;
  operating_cash_flow?: number | null;
  net_income?: number | null;
  total_revenue?: number | null;
  revenue_growth?: number | null;
  volume?: number | null;
  average_volume?: number | null;
  historical_series?: HistoricalPricePoint[] | null;
  rsi_14?: number | null;
  dividend_yield_pct?: number | null;
  net_buyback_yield_pct?: number | null;
  total_shareholder_yield_pct?: number | null;
  roic?: number | null;
  dilution_3y_pct?: number | null;
  source: string;
}

export type StockTaxonomyType = 'TREE' | 'GRAIN' | 'VEGETABLE';

export interface TaxonomyResult {
  taxonomy: StockTaxonomyType;
  badge_en: string;
  badge_zh: string;
  holding_rule_en: string;
  holding_rule_zh: string;
  total_shareholder_yield_pct: number;
  net_buyback_yield_pct: number;
  dilution_3y_pct: number;
}

export interface ReverseDcfCell {
  discount_rate_pct: number;
  ceiling_multiple: number;
  fair_pe: number;
}

export interface ReverseDcfResult {
  current_pe: number;
  implied_10y_ceiling_multiple: number;
  implied_10y_profit_usd?: number | null;
  is_prosperity_trap: boolean;
  prosperity_trap_note?: string | null;
  matrix: ReverseDcfCell[];
}

export interface SentimentData {
  score: number;
  tone: string;
  hawkish_signals_detected: number;
  dovish_signals_detected: number;
}

export interface GoldBoardData {
  gold_price_usd?: number;
  gold_price_cad?: number;
  gold_log_yoy_pct: number;
  tips_10y_real_yield_pct: number;
  is_fiscal_dominance_decoupled: boolean;
  regime_en: string;
  regime_zh: string;
}

export interface BigPictureMacro {
  country?: string;
  country_name?: string;
  currency?: string;
  modified_buffett_ratio: number;
  modified_buffett_pct: number;
  aiae_allocation_pct: number;
  equity_risk_premium_pct: number;
  dgs10_yield_pct?: number;
  dfii10_tips_real_yield_pct?: number;
  fed_walcl_trillion?: number;
  us_debt_trillion?: number;
  money_market_trillion?: number;
  goc_10y_yield_pct?: number;
  goc_real_return_yield_pct?: number;
  boc_assets_billion_cad?: number;
  ca_debt_trillion_cad?: number;
  money_market_trillion_cad?: number;
  cad_usd_rate?: number;
  usd_cad_rate?: number;
  household_debt_to_income_pct?: number;
  gold_board: GoldBoardData;
}

export interface MacroCrossAssetRow {
  symbol: string;
  name_en: string;
  name_zh: string;
  role_en: string;
  role_zh: string;
  price: number;
  change_pct: number;
  vs_50d_pct: number;
  vs_100d_pct: number;
  vs_250d_pct: number;
  rvol_10_pct: number;
  regime_signal: 'ON' | 'CAUTION' | 'OFF' | string;
  is_live: boolean;
}

export interface MacroVolCreditStress {
  vxn: number;
  vix: number;
  vix3m: number;
  vix_term_ratio: number;
  term_state: 'CONTANGO' | 'BACKWARDATION' | string;
  hyg_change_pct: number;
  stress_level: 'CALM' | 'ELEVATED' | 'HIGH_STRESS' | string;
}

export interface LeverageDragTier {
  leverage: number;
  label: string;
  vol_drag_pct: number;
  financing_drag_pct: number;
  expense_ratio_pct: number;
  total_annual_drag_pct: number;
  is_excess_drag: boolean;
}

export interface MacroRatesAndDrag {
  fed_funds_pct: number;
  boc_rate_pct: number;
  us_10y_pct: number;
  yield_spread_10y_2y: number;
  dxy_price: number;
  usdcad_rate: number;
  leverage_drag_estimate: {
    sigma_pct_used: number;
    rf_pct_used: number;
    drag_3x_pct: number;
    drag_2x_pct: number;
    drag_1x_pct: number;
    excess_drag_warning: boolean;
    tiers: LeverageDragTier[];
  };
}

export interface MacroQuantRegimeResponse {
  generated_at_utc: string;
  source: string;
  cross_asset_matrix: MacroCrossAssetRow[];
  vol_credit_stress: MacroVolCreditStress;
  rates_and_drag: MacroRatesAndDrag;
}

export interface MacroData {
  country?: string;
  country_name?: string;
  country_flag?: string;
  cycle_stage: string;
  cycle_code: string;
  plain_explanation: string;
  us_indicators?: Record<string, any>;
  ca_indicators?: Record<string, any>;
  active_indicators?: Record<string, any>;
  fed_sentiment?: SentimentData;
  boc_sentiment?: SentimentData;
  central_bank_sentiment?: SentimentData;
  recommended_overweights: string[];
  recommended_underweights: string[];
  empirical_supporting_facts?: Array<{
    indicator: string;
    value: string;
    source: string;
    impact: string;
  }>;
  policy_news?: Array<{
    title: string;
    source: string;
    url: string;
    published_at: string;
    summary: string;
    credibility_tier: string;
    relevance: string;
  }>;
  credible_sources?: Array<{
    name: string;
    domain: string;
    type: string;
  }>;
  big_picture?: BigPictureMacro;
}

export interface GuidanceDelta {
  year: string;
  added_disclaimer: string;
  severity: string;
}

export interface MoatFactorScore {
  factor_name: string;
  score: number;
  status: string;
}

export interface FundamentalData {
  symbol: string;
  free_cash_flow?: number | null;
  fcf_yield_pct: number;
  cash_conversion_ratio: number;
  fcf_quality: string;
  moat_rating: string;
  moat_sources: string[];
  moat_scores?: MoatFactorScore[];
  guidance_shift_deltas: GuidanceDelta[];
  arr_nrr_metrics: Record<string, any>;
  taxonomy?: TaxonomyResult;
  total_shareholder_yield_pct?: number;
}

export interface DataProvenance {
  source_mode?: 'LIVE' | 'CACHED' | 'SIMULATED_FALLBACK' | string;
  provider?: string;
  fetched_at?: string;
  staleness_seconds?: number;
  warning_banner?: string | null;
  is_real_time?: boolean;
}

export interface EarningsQuality {
  operating_cash_flow: number;
  net_income: number;
  stock_based_compensation: number;
  cash_conversion_ratio: number;
  sloan_accruals_ratio: number;
  sbc_pct_of_fcf: number;
  quality_rating: 'HIGH' | 'MODERATE' | 'LOW_ACCRUAL_RISK' | string;
  forensic_flags: string[];
}

export interface SensitivityCell {
  wacc: number;
  terminal_growth: number;
  fair_value: number;
  upside_pct: number;
}

export interface ValuationBridge {
  pv_10y_fcf: number;
  pv_terminal_value: number;
  enterprise_value: number;
  plus_cash: number;
  less_total_debt: number;
  less_sbc_annual: number;
  equity_value: number;
  implied_shares: number;
  implied_shares_effective?: number | null;
  terminal_exit_multiple_used?: number | null;
  net_buyback_yield_used?: number | null;
  fair_value_per_share: number;
  dynamic_wacc_used: number;
  valuation_outlier_warning?: boolean;
  currency_conversion_note?: string | null;
}

export interface PricingData {
  symbol: string;
  current_price: number;
  currency: string;
  fifty_day_sma: number;
  two_hundred_day_sma: number;
  volume?: number | null;
  average_volume?: number | null;
  historical_series?: HistoricalPricePoint[] | null;
  pe_ratio?: number | null;
  valuation_status: string;
  valuation_percentile: number;
  dcf_fair_value: number;
  ideal_buy_range_min?: number | null;
  ideal_buy_range_max?: number | null;
  ideal_sell_range_min?: number | null;
  ideal_sell_range_max?: number | null;
  dcf_applicable?: boolean;
  action_status: string;
  timing_advice: string;
  rsi_14: number;
  trend_temperature?: string;
  batting_zone?: string;
  is_right_side?: boolean;
  is_recently_falling?: boolean;
  ret_5d_pct?: number;
  ret_20d_pct?: number;
  reverse_dcf?: ReverseDcfResult;
  taxonomy?: TaxonomyResult;
  total_shareholder_yield_pct?: number;
  bridge?: ValuationBridge;
  sensitivity_matrix?: SensitivityCell[][];
  earnings_quality?: EarningsQuality;
  provenance?: DataProvenance;
}

export interface BullArgument {
  agent: string;
  key_points: string[];
  upside_catalyst: string;
}

export interface BearArgument {
  agent: string;
  key_points: string[];
  downside_risk: string;
}

export interface CIOVerdict {
  agent: string;
  verdict: string;
  position_sizing_advice: string;
  recommended_buy_bracket: string;
  risk_reward_ratio: number;
  judge_summary: string;
  empirical_proof_verified: boolean;
  falsification_price_level?: number;
  falsification_trigger_condition?: string;
  kill_switch_active?: boolean;
  discipline_audit?: {
    is_compliant: boolean;
    audit_verdict: string;
    veto_count: number;
    veto_reasons: string[];
    veto_reasons_zh: string[];
    audit_summary_en: string;
    audit_summary_zh: string;
  };
  mianji_framework?: {
    taxonomy?: string;
    taxonomy_label?: string;
    taxonomy_diagnosis?: string;
    soul_check?: {
      urgency_fomo_check?: string;
      trend_temperature?: string;
      hitting_zone?: string;
      variant_view_penetration?: string;
      bayesian_prior?: string;
      mandatory_falsification_trigger?: string;
      bottom_threshold?: number;
      is_falsified?: boolean;
      threshold_currency?: string;
      implied_ceiling_mult?: number;
      is_prosperity_trap?: boolean;
    };
    barbell_allocation?: string;
    qualified_holder_creed?: string;
  };
}

export interface DebateData {
  symbol: string;
  bull_argument: BullArgument;
  bear_argument: BearArgument;
  cio_verdict: CIOVerdict;
  bull_rebuttal?: string;
  bear_rebuttal?: string;
  falsification_price_level?: number;
  falsification_trigger_condition?: string;
  provenance?: DataProvenance;
}

export interface PolicyNewsItem {
  title: string;
  source: string;
  date: string;
  url: string;
  summary: string;
}

export interface SupportingFact {
  indicator: string;
  value: string;
  source: string;
  impact: string;
}

export interface StockRecommendation {
  symbol: string;
  company_name: string;
  market: 'US' | 'CA';
  currency: 'USD' | 'CAD';
  current_price: number;
  previous_close: number;
  company_background: string;
  why_recommend_rationale: string;
  macro_alignment_tag: string;
  category_badge?: string;
  total_recommendation_score: number;
  key_catalysts: string[];
  key_metrics: {
    pe_ratio: number | string;
    free_cash_flow?: string;
    free_cash_flow_b?: number | string;
    fcf_quality?: string;
    moat_rating: string;
    two_hundred_day_sma: number;
    dcf_fair_value: number;
    ideal_buy_range_min?: number;
    ideal_buy_range_max?: number;
    ideal_buy_range: string;
  };
  downside_risk_summary: string;
  action_status: string;
  batting_zone?: string;
  trend_temperature?: string;
  timing_path?: string;
  pilot_tranche_size?: string;
  dcf_fair_value?: number;
  ideal_buy_range_min?: number;
  ideal_buy_range_max?: number;
  taxonomy?: TaxonomyResult;
  taxonomy_badge?: string;
  ndx_correlation_1y?: number;
  diversifier_tag?: 'TRUE_DIVERSIFIER' | 'MODERATE_CORR' | 'HIGH_NDX_OVERLAP';
  diversifier_badge_en?: string;
  diversifier_badge_zh?: string;
}

export interface CategorizedRecommendationsPayload {
  country?: 'US' | 'CA';
  macro_context: {
    cycle_stage: string;
    cycle_code: string;
    plain_explanation: string;
    country?: string;
    country_name?: string;
    country_flag?: string;
  };
  sector_overweight_stocks?: StockRecommendation[];
  overall_recommended_stocks?: StockRecommendation[];
  gold_nugget_stocks?: StockRecommendation[];
  recommended_stocks?: StockRecommendation[];
}

export interface MacroDashboardResponse {
  macro_assessment: MacroData;
  policy_news: PolicyNewsItem[];
  empirical_supporting_facts: SupportingFact[];
  credible_sources: (string | { name: string; domain?: string; type?: string })[];
  recommendations: CategorizedRecommendationsPayload;
}

export interface CompanyProfile {
  symbol: string;
  company_name: string;
  sector: string;
  company_background: string;
  growth_catalysts: string[];
  key_catalysts: string[];
  revenue_drivers: string[];
  is_institutional_verified?: boolean;
}

export interface StockAnalysisResponse {
  stock: StockData;
  profile?: CompanyProfile;
  macro: MacroData;
  fundamentals: FundamentalData;
  pricing: PricingData;
  debate: DebateData;
  news: any[];
}

// Phase 2: Kelly, Frontier & Liability
export interface KellyResult {
  win_prob: number;
  calibrated_win_prob?: number;
  correlation_penalty_factor?: number;
  same_sector_count?: number;
  upside_pct: number;
  stop_loss_pct: number;
  payoff_ratio_b: number;
  full_kelly_pct: number;
  quarter_kelly_pct: number;
  recommended_weight_pct: number;
  is_positive_edge: boolean;
}

export interface CorrelationAlert {
  pair: [string, string];
  rho_3y: number;
  rho_60d: number;
  diff: number;
  alert_en: string;
  alert_zh: string;
}

export interface FrontierPoint {
  return_pct: number;
  volatility_pct: number;
  sharpe_ratio: number;
  weights: Record<string, number>;
}

export interface EfficientFrontierResponse {
  symbols: string[];
  correlation_matrix_3y: Record<string, Record<string, number>>;
  correlation_matrix_60d: Record<string, Record<string, number>>;
  correlation_decoupling_alerts: CorrelationAlert[];
  frontier_points: FrontierPoint[];
  max_sharpe_portfolio: FrontierPoint;
  min_variance_portfolio: FrontierPoint;
  equal_weight_portfolio: FrontierPoint;
}

export interface LiabilityStressResponse {
  total_capital: number;
  est_max_drawdown_pct: number;
  max_drawdown_usd: number;
  monthly_living_expense: number;
  drawdown_months_of_living_expenses: number;
  annual_passive_income: number;
  passive_income_coverage_pct: number;
  remaining_capital: number;
  runway_months: number;
  is_runway_secure: boolean;
  verdict_en: string;
  verdict_zh: string;
}

export interface PositionBreakdownItem {
  symbol: string;
  company_name: string;
  market: string;
  currency: string;
  current_price: number;
  target_weight_pct: number;
  actual_weight_pct: number;
  target_dollar_amount: number;
  actual_allocated_amount: number;
  executable_shares: number;
  is_ca: boolean;
  allocation_tier?: string;
  action_status?: string;
  batting_zone?: string;
  readiness_status?: 'BUY_READY' | 'WAIT_PULLBACK' | 'LEFT_SIDE_AWAIT' | string;
  execution_advice?: string;
  ideal_buy_range_min?: number | null;
  ideal_buy_range_max?: number | null;
}

export interface PortfolioCalculateResponse {
  cash_balance: number;
  currency: string;
  base_currency?: 'USD' | 'CAD' | string;
  active_macro_regime?: string;
  risk_profile: string;
  risk_profile_label: string;
  equity_allocation_pct: number;
  cash_buffer_pct: number;
  max_per_stock_pct: number;
  is_barbell?: boolean;
  total_allocated_dollars: number;
  residual_unallocated_cash: number;
  strategy_summary: string;
  position_breakdown: PositionBreakdownItem[];
  provenance?: DataProvenance;
}

// Phase 3: Ergodicity Backtest
export interface DrawdownEvent {
  peak_date: string;
  trough_date: string;
  recovery_date?: string | null;
  depth_pct: number;
  drawdown_days: number;
  recovery_days?: number | null;
}

export interface UnderwaterPoint {
  date: string;
  year: string;
  drawdown_pct: number;
  portfolio_value: number;
  peak_value: number;
}

export interface RebalanceComparison {
  drift_cagr_pct: number;
  quarterly_rebalanced_cagr_pct: number;
  rebalancing_bonus_bps: number;
  explanation_en: string;
  explanation_zh: string;
}

export interface BacktestResultData {
  cagr_pct: number;
  benchmark_cagr_pct: number;
  alpha_cagr_pct: number;
  sharpe_ratio: number;
  sortino_ratio?: number;
  benchmark_alpha?: number;
  benchmark_beta?: number;
  calmar_ratio: number;
  robust_3y_calmar_ratio: number;
  max_drawdown_pct: number;
  win_rate_pct: number;
  slippage_bps_applied?: number;
  survivorship_bias_notice?: string;
  total_return_pct: number;
  benchmark_total_return_pct: number;
  summary_note: string;
  equity_curve: Array<{
    year: string;
    value: number;
    benchmark_value: number;
    portfolio_return_pct?: number;
    benchmark_return_pct?: number;
  }>;
  annual_breakdown: Array<{
    year: string;
    portfolio_return_pct: number;
    benchmark_return_pct: number;
    alpha_pct: number;
  }>;
  underwater_curve: UnderwaterPoint[];
  drawdown_events: DrawdownEvent[];
  rebalancing_simulation: RebalanceComparison;
  yearly_returns?: Record<string, number>;
  yearly_risk_free_rates?: Record<string, number>;
}

// PL-705: Central Bank Speech Streaming Types
export interface SpeechSegment {
  index: number;
  speaker: string;
  text: string;
  timestamp?: string;
  hawkish_terms: string[];
  dovish_terms: string[];
  segment_sentiment: number;
  cumulative_score: number;
  stance: string;
}

export interface CentralBankSpeechMetadata {
  id: string;
  title: string;
  central_bank: string;
  country: 'US' | 'CA' | string;
  speaker: string;
  date: string;
  baseline_score: number;
  total_segments: number;
  event_type: string;
}

export interface CentralBankSpeechStreamEvent {
  event_type: 'init' | 'chunk' | 'complete' | 'error' | 'heartbeat';
  metadata?: CentralBankSpeechMetadata;
  segment?: SpeechSegment;
  total_segments?: number;
  progress_pct?: number;
  final_score?: number;
  baseline_score?: number;
  stance_delta?: number;
  final_stance?: string;
  market_implications?: {
    treasury_yields?: string;
    equity_multiples?: string;
    fx_impact?: string;
    barbell_strategy?: string;
  };
  error?: string;
}

// PL-721: Three-Bucket Stock Lifecycle & Tiered Alert Types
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
export interface ApiStatusResponse {
  status?: string;
  success?: boolean;
  message?: string;
  symbol?: string;
  [key: string]: unknown;
}

export interface RefreshRecommendationsResponse extends CategorizedRecommendationsPayload {
  stocks?: StockRecommendation[];
  recommendations?: StockRecommendation[];
  category?: string;
  offset?: number;
}

export interface SecFilingTimelineEntry {
  year: string;
  similarity_score: number;
  severity: string;
  added_disclaimer: string;
  removed_disclaimer: string;
  keywords_trend: Array<{ keyword: string; count: number; trend: string }>;
}

export interface SecFilingsResponse {
  symbol: string;
  filing_repository: string;
  historical_years_parsed: number;
  summary_note: string;
  text_mining_timeline: SecFilingTimelineEntry[];
  source_mode?: string;
  provenance?: DataProvenance;
  earnings_quality?: EarningsQuality;
}

export interface PortfolioCalculatePayload {
  cash_balance: number;
  risk_profile: string;
  currency?: string;
  lang?: string;
  [key: string]: unknown;
}

export interface KellySizePayload {
  win_prob: number;
  upside_pct: number;
  stop_loss_pct: number;
  same_sector_count?: number;
  [key: string]: unknown;
}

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
export type QuantStrategyProfile = 'PRISM_SHIELD_2X' | 'TOO_BUSY_3X_GROWTH' | 'CORE_1X_DEFENSIVE';
export type TooBusyStrategyMode = 'TOO_BUSY_LONG_ONLY' | 'CORE_1X' | 'TOO_BUSY_DUAL';
export type TooBusyVolThrottleMode = 'OFF' | 'CAP_60' | 'CAP_50';
export type TooBusyProfitLockMode = 'OFF' | 'BALANCED' | 'CONSERVATIVE';

export interface TooBusyProfitLockInfo {
  mode: TooBusyProfitLockMode;
  leverage_tier: number;
  t1_trigger_pct?: number | null;
  t2_trigger_pct?: number | null;
  t1_cap_pct?: number | null;
  t2_cap_pct?: number | null;
  stage: 'OFF' | 'STANDBY' | 'T1_ACTIVE' | 'T2_ACTIVE' | 'FLOOR_STOP_TRIGGERED' | string;
  anchor_source: 'USER_AVG_ENTRY' | 'REGIME_ENTRY' | 'NONE' | string;
  entry_date?: string | null;
  current_gain_pct?: number | null;
  peak_gain_pct?: number | null;
  floor_stop_pct?: number | null;
  is_triggered: boolean;
  pre_lock_long_pct: number;
  post_lock_long_pct: number;
  note_en: string;
  note_zh: string;
}

export interface TooBusyProfitLockComparisonRow {
  profit_lock_mode: TooBusyProfitLockMode;
  label_en: string;
  label_zh: string;
  realistic_net_cagr_pct: number;
  max_drawdown_pct: number;
  calmar_ratio: number;
  sharpe_ratio: number;
  trades_per_year: number;
  payoff_ratio: number;
  profit_factor: number;
  win_rate_pct: number;
  is_selected: boolean;
}

export interface TooBusyDailyRiskWarning {
  level: 'NORMAL' | 'ELEVATED' | 'HIGH_RISK' | string;
  is_triggered: boolean;
  display_only: boolean;
  projected_1_5sigma_account_risk_pct: number;
  projected_1_5sigma_dollar_risk?: number | null;
  risk_budget_pct: number;
  rvol_10_pct: number;
  leverage_tier: number;
  implied_4pct_budget_weight_pct: number;
  note_en: string;
  note_zh: string;
}

export interface TooBusyMentalResetGuard {
  is_triggered: boolean;
  severity: 'CLEAR' | 'COOLDOWN' | string;
  trigger_reason: string;
  roc_1_pct: number;
  roc_5_pct: number;
  note_en: string;
  note_zh: string;
}

export interface TooBusyVolThrottleInfo {
  mode: TooBusyVolThrottleMode;
  vxn_level?: number | null;
  vix_level?: number | null;
  vxn_threshold: number;
  vix_threshold: number;
  cap_pct?: number | null;
  is_triggered: boolean;
  pre_throttle_long_pct: number;
  post_throttle_long_pct: number;
  note_en: string;
  note_zh: string;
}

export interface TooBusyRiskHardeningInfo {
  is_triggered: boolean;
  buffer_250d_triggered: boolean;
  rvol_cap_triggered: boolean;
  vxn_stress_cap_triggered?: boolean;
  rvol_10_pct?: number | null;
  rvol_cap_pct?: number | null;
  pre_hardening_long_pct: number;
  post_hardening_long_pct: number;
  note_en: string;
  note_zh: string;
}

export interface TooBusyEventGuardrailInfo {
  enabled: boolean;
  status: 'CLEAR' | 'UNVERIFIED_CALENDAR' | 'EVENT_WATCH_ADVISORY' | 'BINARY_EVENT_CAP_ACTIVE' | string;
  is_triggered: boolean;
  calendar_source?: string;
  calendar_verified?: boolean;
  target_date_et?: string | null;
  events: Array<{
    title: string;
    country?: string;
    impact?: string;
    date_et?: string;
    time_et?: string;
    forecast?: string;
    previous?: string;
  }>;
  cap_pct?: number | null;
  pre_event_long_pct: number;
  post_event_long_pct: number;
  recommended_entry_window: 'STANDARD_1550_ET' | 'POST_EVENT_0945_ET' | string;
  note_en: string;
  note_zh: string;
}

export interface TooBusyVolThrottleComparisonRow {
  vol_throttle_mode: TooBusyVolThrottleMode;
  label_en: string;
  label_zh: string;
  realistic_net_cagr_pct: number;
  max_drawdown_pct: number;
  calmar_ratio: number;
  days_throttled_pct: number;
  is_selected: boolean;
}

export interface TooBusyExecutionClock {
  window_state: 'PRE_WINDOW' | 'ACTION_WINDOW_OPEN' | 'MARKET_CLOSED' | string;
  current_time_est: string;
  is_action_window_live: boolean;
  label_en: string;
  label_zh: string;
}

export interface TooBusyDataFreshness {
  source?: string;
  is_live_intraday?: boolean;
  last_updated_est?: string;
  latest_bar_date?: string;
  signal_basis_en?: string;
  signal_basis_zh?: string;
  timing_why_1550_en?: string;
  timing_why_1550_zh?: string;
}

export interface TooBusyKeySignalItem {
  id: string;
  term_key: string;
  title_en: string;
  title_zh: string;
  traffic_light: 'GREEN' | 'AMBER' | 'RED' | 'NEUTRAL' | string;
  status_badge_en: string;
  status_badge_zh: string;
  current_reading: string;
  plain_explanation_en: string;
  plain_explanation_zh: string;
  analogy_en: string;
  analogy_zh: string;
}

export interface TooBusyExecutionTimelineStep {
  step?: string;
  time_est?: string;
  title_en: string;
  title_zh: string;
  detail_en: string;
  detail_zh: string;
}

export interface TooBusyExecutionTimelineReason {
  title_en: string;
  title_zh: string;
  detail_en: string;
  detail_zh: string;
}

export interface TooBusyExecutionTimelineExplainer {
  headline_en?: string;
  headline_zh?: string;
  steps?: TooBusyExecutionTimelineStep[];
  why_today_predicts_tomorrow?: TooBusyExecutionTimelineReason[];
  honest_lag_note_en?: string;
  honest_lag_note_zh?: string;
}

export interface TooBusyMarketNewsItem {
  title: string;
  publisher: string;
  published_at_est: string;
  sentiment: 'BULLISH' | 'CAUTION' | 'NEUTRAL' | string;
  catalyst_en: string;
  catalyst_zh: string;
  link: string;
}

export interface TooBusyProposalMetricDriver {
  id: string;
  badge_en: string;
  badge_zh: string;
  title_en: string;
  title_zh: string;
  metric_value: string;
  why_en: string;
  why_zh: string;
}

export interface TooBusyProposalRationale {
  headline_en: string;
  headline_zh: string;
  executive_summary_en: string;
  executive_summary_zh: string;
  weekend_settlement_explainer_en: string;
  weekend_settlement_explainer_zh: string;
  metric_drivers: TooBusyProposalMetricDriver[];
  news_note_en: string;
  news_note_zh: string;
  news_items: TooBusyMarketNewsItem[];
}

export interface TooBusyBeginnerDecisionGuide {
  recommended_strategy?: {
    mode?: string;
    badge_en?: string;
    badge_zh?: string;
    title_en?: string;
    title_zh?: string;
    why_en?: string;
    why_zh?: string;
    analogy_en?: string;
    analogy_zh?: string;
    aggressive_dual_track?: {
      mode?: string;
      badge_en?: string;
      badge_zh?: string;
      title_en?: string;
      title_zh?: string;
      why_en?: string;
      why_zh?: string;
      today_target_en?: string;
      today_target_zh?: string;
    };
    balanced_long_only_track?: {
      mode?: string;
      badge_en?: string;
      badge_zh?: string;
      title_en?: string;
      title_zh?: string;
      why_en?: string;
      why_zh?: string;
      today_target_en?: string;
      today_target_zh?: string;
    };
    core_1x_track?: {
      mode?: string;
      badge_en?: string;
      badge_zh?: string;
      title_en?: string;
      title_zh?: string;
      why_en?: string;
      why_zh?: string;
      today_target_en?: string;
      today_target_zh?: string;
    };
  };
  execution_timeline_explainer?: TooBusyExecutionTimelineExplainer;
  action_verdict: {
    verdict_color?: 'GREEN' | 'AMBER' | 'SKY' | 'ROSE' | string;
    headline_en: string;
    headline_zh: string;
    why_plain_en: string;
    why_plain_zh: string;
    analogy_en: string;
    analogy_zh: string;
  };
  proposal_rationale?: TooBusyProposalRationale;
  key_signals_checklist: TooBusyKeySignalItem[];
}

export interface TooBusyEquivalentEtfFamily {
  family_id: string;
  index_name_en: string;
  index_name_zh: string;
  leverage: string;
  market: 'US' | 'CA' | string;
  currency: 'USD' | 'CAD' | string;
  long_etf: string;
  short_etf: string;
  cash_etf: string;
  best_for_en: string;
  best_for_zh: string;
}

export interface TooBusyStructuralDifferenceItem {
  id?: string;
  title_en: string;
  title_zh: string;
  detail_en: string;
  detail_zh: string;
}

export interface TooBusyEquivalentEtfMatrix {
  families: TooBusyEquivalentEtfFamily[];
  us_vs_canada_differences: TooBusyStructuralDifferenceItem[];
}

export interface TooBusyCrossBorderDuet {
  usd_account_equity?: number;
  cad_account_equity?: number;
  usd_pod?: {
    role_en: string;
    role_zh: string;
    strategy_mode: string;
    vehicles: string;
    target_long_pct: number;
    target_short_pct: number;
    target_cash_pct: number;
    allocation_summary_en: string;
    allocation_summary_zh: string;
    rationale_en?: string;
    rationale_zh?: string;
  };
  cad_pod?: {
    role_en: string;
    role_zh: string;
    strategy_mode: string;
    vehicles: string;
    target_long_pct: number;
    target_short_pct: number;
    target_cash_pct: number;
    allocation_summary_en: string;
    allocation_summary_zh: string;
    rationale_en?: string;
    rationale_zh?: string;
  };
  blended_summary?: {
    effective_bull_leverage?: string;
    effective_bear_leverage?: string;
    today_effective_leverage?: number | string;
    synergy_note_en?: string;
    synergy_note_zh?: string;
  };
  [key: string]: any;
}

export interface TooBusySubStrategyItem {
  id: string;
  code: string;
  term_key?: string;
  name_en: string;
  name_zh: string;
  category: string;
  status: string;
  tag_tone?: 'GREEN' | 'SKY' | 'AMBER' | 'ROSE' | 'MUTED' | string;
  tag_label_en?: string;
  tag_label_zh?: string;
  status_human_en?: string;
  status_human_zh?: string;
  weight_pct: number;
  potential_weight_pct?: number;
  target_vehicle?: string;
  mode_badge_en?: string;
  mode_badge_zh?: string;
  next_trigger_en?: string;
  next_trigger_zh?: string;
  effect_label: string;
  telemetry: string;
  rule_en: string;
  rule_zh: string;
  why_status_en?: string;
  why_status_zh?: string;
  analogy_en?: string;
  analogy_zh?: string;
  sequence_stage?: number;
  sequence_order?: number;
  sequence_badge_en?: string;
  sequence_badge_zh?: string;
}

export interface TooBusyGoldSleeveInfo {
  symbol: string;
  reference_symbol?: string;
  trend_on: boolean;
  target_gold_pct: number;
  idle_cap_pct: number;
  price?: number | null;
  sma_20?: number | null;
  sma_100?: number | null;
  source?: string;
  note_en: string;
  note_zh: string;
}

export interface TooBusyRegimeResponse {
  strategy_profile?: QuantStrategyProfile | null;
  strategy_profile_label_en?: string | null;
  strategy_profile_label_zh?: string | null;
  strategy_mode: TooBusyStrategyMode;
  market: 'US' | 'CA' | string;
  regime_code: string;
  regime_label: string;
  regime_label_en: string;
  regime_label_zh: string;
  target_long_pct: number;
  target_short_pct: number;
  target_gold_pct?: number;
  target_cash_pct: number;
  gold_sleeve?: TooBusyGoldSleeveInfo | null;
  would_allocate_short_pct?: number;
  risk_hardening?: TooBusyRiskHardeningInfo;
  event_guardrail?: TooBusyEventGuardrailInfo;
  vol_throttle?: TooBusyVolThrottleInfo;
  profit_lock?: TooBusyProfitLockInfo;
  daily_risk_warning?: TooBusyDailyRiskWarning;
  mental_reset?: TooBusyMentalResetGuard;
  vehicles: {
    long_etf: string;
    short_etf: string;
    gold_etf?: string;
    cash_etf: string;
    leverage: number;
    currency: string;
  };
  features: {
    current_close: number;
    previous_close?: number;
    day_change_pts?: number;
    ema_10?: number;
    sma_20: number;
    sma_50: number;
    sma_250: number;
    sma_50_slope_5d_pct?: number;
    high_250d?: number;
    drawdown_250d_pct?: number;
    is_fast_death_cross?: boolean;
    trend_cross_state?: 'GOLDEN_INTACT' | 'LATE_BULL_BREAKDOWN' | 'GOLDEN_SHAKEOUT' | 'EARLY_RECOVERY' | 'DEATH_CROSS' | string;
    trend_cross_label_en?: string;
    trend_cross_label_zh?: string;
    ext_50_pct: number;
    ext_250_pct: number;
    roc_1_pct: number;
    roc_5_pct: number;
    roc_10_pct: number;
    roc_20_pct: number;
    d_roc_5_pct: number;
    z_bb_20: number;
    rsi_5: number;
    rsi_10: number;
    rvol_10_pct?: number;
    vxn_level?: number | null;
    vix_level?: number | null;
    is_above_250d: boolean;
    is_above_50d: boolean;
    is_above_20d: boolean;
    is_above_ema_10?: boolean;
  };
  sub_strategies: TooBusySubStrategyItem[];
  live_etf_prices: Record<string, number>;
  as_of_date: string;
  execution_window_est: string;
  execution_clock: TooBusyExecutionClock;
  pdt_exemption_note_en: string;
  pdt_exemption_note_zh: string;
  data_freshness?: TooBusyDataFreshness;
  after_hours_futures?: {
    symbol: string;
    futures_price: number;
    reference_close: number;
    futures_change_pct: number;
    implied_ndx_open: number;
    implied_tqqq_gap_pct: number;
    implied_sqqq_gap_pct: number;
    tqqq_regular_close?: number | null;
    tqqq_extended_price?: number | null;
    tqqq_extended_change_pct?: number | null;
    vix_live?: number | null;
    vxn_live?: number | null;
    posture_code?: string;
    posture_badge_en?: string;
    posture_badge_zh?: string;
    rail_status_en?: string;
    rail_status_zh?: string;
    squeeze_warning_active: boolean;
    warning_en: string;
    warning_zh: string;
  };
  beginner_decision_guide?: TooBusyBeginnerDecisionGuide;
  equivalent_etf_matrix?: TooBusyEquivalentEtfMatrix;
  cross_border_duet?: TooBusyCrossBorderDuet;
}

export interface TooBusyOrderStep {
  step_number: number;
  action: 'BUY' | 'SELL';
  symbol: string;
  role: string;
  shares: number;
  estimated_price: number;
  estimated_amount: number;
  instruction_en: string;
  instruction_zh: string;
}

export interface TooBusyRebalancePayload {
  strategy_profile?: QuantStrategyProfile;
  strategy_mode: TooBusyStrategyMode;
  vol_throttle_mode?: TooBusyVolThrottleMode;
  profit_lock_mode?: TooBusyProfitLockMode;
  event_guardrail_enabled?: boolean;
  avg_long_entry_price?: number | null;
  market: 'US' | 'CA';
  account_type: 'ROTH_IRA' | 'TFSA' | 'RRSP' | 'TAXABLE';
  has_usd_subaccount: boolean;
  cash_balance: number;
  current_long_shares: number;
  current_short_shares: number;
  current_gold_shares?: number;
  current_cash_etf_shares: number;
  hysteresis_pct: number;
  opened_intraday_today: boolean;
  override_target_long_pct?: number | null;
  override_target_short_pct?: number | null;
  lang?: string;
  use_live?: boolean;
  force_refresh?: boolean;
}

export interface TooBusyRebalanceResponse {
  strategy_profile?: QuantStrategyProfile | null;
  strategy_mode: TooBusyStrategyMode;
  market: string;
  account_type: string;
  total_equity: number;
  is_small_account_under_10k: boolean;
  hysteresis_pct: number;
  rebalance_required: boolean;
  pdt_status: string;
  risk_hardening?: TooBusyRiskHardeningInfo;
  event_guardrail?: TooBusyEventGuardrailInfo;
  vol_throttle?: TooBusyVolThrottleInfo;
  profit_lock?: TooBusyProfitLockInfo;
  daily_risk_warning?: TooBusyDailyRiskWarning;
  mental_reset?: TooBusyMentalResetGuard;
  current_allocation: {
    long_etf: string;
    long_shares: number;
    long_value: number;
    long_pct: number;
    short_etf: string;
    short_shares: number;
    short_value: number;
    short_pct: number;
    gold_etf?: string;
    gold_shares?: number;
    gold_value?: number;
    gold_pct?: number;
    cash_etf: string;
    cash_etf_shares: number;
    uninvested_cash: number;
    cash_total_pct: number;
  };
  target_allocation: {
    target_long_pct: number;
    target_short_pct: number;
    target_gold_pct?: number;
    target_cash_pct: number;
    target_long_shares: number;
    target_short_shares: number;
    target_gold_shares?: number;
    target_cash_etf_shares: number;
  };
  gold_sleeve?: TooBusyGoldSleeveInfo | null;
  order_steps: TooBusyOrderStep[];
  friction_warnings: Array<{
    code: string;
    severity: string;
    message_en: string;
    message_zh: string;
  }>;
  action_summary_en: string;
  action_summary_zh: string;
}

export interface TooBusyDailyAdviceResponse {
  as_of_date: string;
  strategy_profile?: QuantStrategyProfile | null;
  strategy_mode: TooBusyStrategyMode;
  market: string;
  risk_hardening?: TooBusyRiskHardeningInfo;
  event_guardrail?: TooBusyEventGuardrailInfo;
  vol_throttle?: TooBusyVolThrottleInfo;
  profit_lock?: TooBusyProfitLockInfo;
  daily_risk_warning?: TooBusyDailyRiskWarning;
  mental_reset?: TooBusyMentalResetGuard;
  action_signal:
    | 'STRONG_BUY_RISK_ON'
    | 'ACCUMULATE_DIP_OR_PIVOT'
    | 'TRIM_TAKE_PROFIT'
    | 'ROTATE_TO_CASH_SHIELD'
    | 'HOLD_NO_ACTION'
    | string;
  signal_label_en: string;
  signal_label_zh: string;
  daily_advice_en: string;
  daily_advice_zh: string;
  regime_code: string;
  regime_label_en: string;
  regime_label_zh: string;
  target_long_pct: number;
  target_cash_pct: number;
  target_short_pct: number;
  long_etf: string;
  cash_etf: string;
  rebalance_required: boolean;
  order_steps: TooBusyOrderStep[];
  friction_warnings: Array<{
    code: string;
    severity: string;
    message_en: string;
    message_zh: string;
  }>;
  execution_clock: TooBusyExecutionClock;
  total_equity: number;
  pdt_status: string;
  data_freshness?: TooBusyDataFreshness;
  after_hours_futures?: {
    symbol: string;
    futures_price: number;
    reference_close: number;
    futures_change_pct: number;
    implied_ndx_open: number;
    implied_tqqq_gap_pct: number;
    implied_sqqq_gap_pct: number;
    tqqq_regular_close?: number | null;
    tqqq_extended_price?: number | null;
    tqqq_extended_change_pct?: number | null;
    vix_live?: number | null;
    vxn_live?: number | null;
    posture_code?: string;
    posture_badge_en?: string;
    posture_badge_zh?: string;
    rail_status_en?: string;
    rail_status_zh?: string;
    squeeze_warning_active: boolean;
    warning_en: string;
    warning_zh: string;
  };
  beginner_decision_guide?: TooBusyBeginnerDecisionGuide;
}

export interface TooBusyBacktestResponse {
  horizon: string;
  strategy_profile?: QuantStrategyProfile | null;
  cad_unhedged?: boolean;
  strategy_mode: TooBusyStrategyMode;
  vol_throttle_mode?: TooBusyVolThrottleMode;
  profit_lock_mode?: TooBusyProfitLockMode;
  days_throttled_pct?: number;
  swing_count?: number;
  win_rate_pct?: number;
  avg_win_pct?: number;
  avg_loss_pct?: number;
  payoff_ratio?: number;
  profit_factor?: number;
  worst_5d_return_pct?: number;
  start_year: string;
  end_year: string;
  years_tested: number;
  initial_capital: number;
  final_value_realistic: number;
  final_value_qqq: number;
  final_value_tqqq_bh: number;
  realistic_net_cagr_pct: number;
  naive_no_drag_cagr_pct: number;
  annual_financing_drag_pct: number;
  qqq_cagr_pct: number;
  tqqq_bh_cagr_pct: number;
  max_drawdown_pct: number;
  qqq_max_drawdown_pct: number;
  tqqq_bh_max_drawdown_pct: number;
  calmar_ratio: number;
  sharpe_ratio: number;
  deflated_sharpe_ratio: number;
  trades_per_year: number;
  strategy_comparison?: Array<{
    mode: TooBusyStrategyMode;
    label_en: string;
    label_zh: string;
    rule_scope_en: string;
    rule_scope_zh: string;
    realistic_net_cagr_pct: number;
    max_drawdown_pct: number;
    calmar_ratio: number;
    deflated_sharpe_ratio: number;
    trades_per_year: number;
    is_selected: boolean;
  }>;
  strategy_profile_comparison?: Array<{
    strategy_profile: QuantStrategyProfile;
    label_en: string;
    label_zh: string;
    leverage: number;
    gold_idle_cap_pct: number;
    min_hold_days: number;
    hysteresis_pct: number;
    realistic_net_cagr_pct: number;
    max_drawdown_pct: number;
    calmar_ratio: number;
    sharpe_ratio: number;
    deflated_sharpe_ratio: number;
    trades_per_year: number;
    is_selected: boolean;
  }>;
  vol_throttle_comparison?: TooBusyVolThrottleComparisonRow[];
  profit_lock_comparison?: TooBusyProfitLockComparisonRow[];
  equity_curve: Array<{
    year: string;
    strategy_value: number;
    qqq_value: number;
    tqqq_bh_value: number;
    strategy_return_pct: number;
    qqq_return_pct: number;
    tqqq_return_pct: number;
    drawdown_pct: number;
  }>;
  audit_disclosure_en: string;
  audit_disclosure_zh: string;
}


export interface GlobalMarketQuote {
  symbol: string;
  name_en: string;
  name_zh: string;
  category: string;
  weight: number;
  price: number;
  prev_close: number;
  change_pct: number;
  change_pts: number;
  is_live: boolean;
}

export interface PreMarketTemperatureFactor {
  key: string;
  weight_pct: number;
  score: number;
  label_en: string;
  label_zh: string;
  summary_en: string;
  summary_zh: string;
}

export interface PreMarketTemperature {
  score: number;
  state: 'FREEZE' | 'COOL' | 'NEUTRAL' | 'WARM' | 'HOT' | string;
  label_en: string;
  label_zh: string;
  factors: PreMarketTemperatureFactor[];
}

export interface PreMarketStandDown {
  level: 'NORMAL' | 'ELEVATED_CAUTION' | 'STAND_DOWN' | string;
  is_opex: boolean;
  is_triple_witching: boolean;
  reasons_en: string[];
  reasons_zh: string[];
}

export interface PreMarketThesis {
  bias_en: string;
  bias_zh: string;
  overnight_narrative_en: string;
  overnight_narrative_zh: string;
  confirming_levels_en: string;
  confirming_levels_zh: string;
  invalidation_rule_en: string;
  invalidation_rule_zh: string;
  clearing_range_note_en: string;
  clearing_range_note_zh: string;
}

export interface PreMarketAssetRange {
  symbol: string;
  company_name: string;
  is_leveraged_index: boolean;
  currency: string;
  prior_close: number;
  after_hours_price: number | null;
  after_hours_change_pct: number;
  overnight_23_5_price?: number | null;
  overnight_23_5_change_pct?: number;
  pre_market_price: number | null;
  pre_market_change_pct: number;
  ref_price: number;
  ref_price_session?: string;
  overnight_gap_pct: number;
  gap_sigma: number;
  em_1sigma_pct: number;
  stress_low: number;
  expected_low: number;
  expected_high: number;
  stretch_high: number;
  atr_14: number;
  rvol_20_pct: number;
  prior_day_high: number | null;
  prior_day_low: number | null;
  pre_market_high: number | null;
  pre_market_low: number | null;
  vah: number | null;
  poc: number | null;
  val: number | null;
  vwap_5d: number | null;
  sma_50: number | null;
  sma_200: number | null;
  buy_in_price: number | null;
  shares_held: number | null;
  unrealized_pnl_pct: number | null;
  falsification_floor: number | null;
  target_sell_price: number | null;
  next_earnings_date: string | null;
  days_to_earnings: number | null;
  status_flag:
    | 'FLOOR_THREAT'
    | 'EARNINGS_HOT_ZONE'
    | 'EARNINGS_APPROACHING'
    | 'CHASE_TRAP'
    | 'GAP_DOWN_SHOCK'
    | 'PROFIT_TARGET_TEST'
    | 'NORMAL_RANGE'
    | string;
  status_label_en: string;
  status_label_zh: string;
  is_live: boolean;
}

export interface SessionSliceBox {
  high: number | null;
  low: number | null;
  open: number | null;
  close: number | null;
  change_pct: number;
  bar_count: number;
}

export interface SessionSliceSummary {
  asia: SessionSliceBox;
  europe: SessionSliceBox;
  us_pre: SessionSliceBox;
  sweep_status: string;
  sweep_label_en: string;
  sweep_label_zh: string;
  volume_profile: {
    vah: number | null;
    poc: number | null;
    val: number | null;
    vwap_5d: number | null;
  };
  overnight_high: number | null;
  overnight_low: number | null;
  prior_cash_close: number | null;
}

export interface PreMarketCalendarEvent {
  title: string;
  country: string;
  impact: string;
  date_et: string;
  time_et: string;
  forecast: string;
  previous: string;
  is_today: boolean;
  is_high_risk_event: boolean;
}

export interface PreMarketBriefingResponse {
  market: 'US' | 'CA' | string;
  lang: string;
  strategy_profile?: QuantStrategyProfile | null;
  primary_etf: string;
  primary_leverage?: number;
  gold_trend_status?: TooBusyGoldSleeveInfo | null;
  data_source: string;
  calendar_source: string;
  calendar_verified?: boolean;
  failed_symbols: string[];
  generated_at_et: string;
  session_clock: {
    phase: string;
    current_time_et: string;
    date_et: string;
    trade_date_et?: string;
    is_holiday: boolean;
    is_limit_order_only?: boolean;
    label_en: string;
    label_zh: string;
  };
  temperature: PreMarketTemperature;
  stand_down: PreMarketStandDown;
  daily_thesis: PreMarketThesis;
  risks: Array<{
    severity: string;
    symbol: string;
    title_en: string;
    title_zh: string;
    detail_en: string;
    detail_zh: string;
  }>;
  opportunities: Array<{
    symbol: string;
    title_en: string;
    title_zh: string;
    detail_en: string;
    detail_zh: string;
  }>;
  asset_ranges: PreMarketAssetRange[];
  holdings_count: number;
  global_markets: {
    asia: GlobalMarketQuote[];
    europe: GlobalMarketQuote[];
    cross_assets: GlobalMarketQuote[];
  };
  nq_sessions: SessionSliceSummary;
  calendar_events: PreMarketCalendarEvent[];
  overnight_news: Array<{
    title: string;
    source: string;
    url: string;
    published_at: string;
    symbol: string;
    sentiment: string;
  }>;
  eod_regime_hint: {
    strategy_profile?: QuantStrategyProfile | null;
    primary_etf?: string;
    gold_etf?: string;
    cash_etf?: string;
    regime_code?: string;
    regime_label_en?: string;
    regime_label_zh?: string;
    target_long_pct?: number;
    target_gold_pct?: number;
    target_cash_pct?: number;
  } | null;
}

export interface PreMarketScorecardSummary {
  total_snapshots: number;
  scored_count: number;
  pending_count: number;
  close_hit_rate_1sigma_pct: number | null;
  close_hit_rate_stress_pct: number | null;
  intraday_containment_pct: number | null;
  avg_outside_error_pct: number | null;
  tqqq_hit_rate_1sigma_pct: number | null;
  holdings_hit_rate_1sigma_pct: number | null;
  target_1sigma_pct: number;
  target_stress_pct: number;
  calibration_verdict: 'INSUFFICIENT_DATA' | 'WELL_CALIBRATED' | 'TOO_NARROW' | 'TOO_WIDE' | string;
  calibration_label_en: string;
  calibration_label_zh: string;
  calibration_note_en: string;
  calibration_note_zh: string;
}

export interface PreMarketScorecardRow {
  id?: number;
  snapshot_date: string;
  market: 'US' | 'CA' | string;
  symbol: string;
  is_leveraged_index: boolean;
  captured_at_et: string;
  capture_source: string;
  temperature_score: number;
  temperature_state: string;
  stand_down_level: string;
  ref_price: number;
  expected_low: number;
  expected_high: number;
  stress_low: number;
  stretch_high: number;
  em_1sigma_pct: number;
  gap_sigma: number;
  status_flag: string;
  realized_open?: number | null;
  realized_high?: number | null;
  realized_low?: number | null;
  realized_close?: number | null;
  close_in_expected_range?: boolean | null;
  close_in_stress_range?: boolean | null;
  intraday_contained_1sigma?: boolean | null;
  range_error_pct?: number | null;
  realized_move_pct?: number | null;
  scored_at?: string | null;
  outcome: 'PENDING' | 'IN_1SIGMA' | 'IN_STRESS' | 'MISS' | string;
}

export interface PreMarketScorecardResponse {
  market: 'US' | 'CA' | string;
  days: number;
  symbol_filter?: string | null;
  summary: PreMarketScorecardSummary;
  snapshots: PreMarketScorecardRow[];
}

// PL-751: Closed-Loop TFSA Execution Ledger, CRA Counter & Family Risk Budget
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

export interface StockPickHorizonStats {
  horizon_days: number;
  scored_count: number;
  avg_return_pct: number | null;
  avg_alpha_vs_qqq_pct: number | null;
  avg_alpha_vs_spy_pct: number | null;
  win_rate_vs_qqq_pct: number | null;
  win_rate_vs_spy_pct: number | null;
}

export interface StockPickSnapshotItem {
  id: number;
  pick_date: string;
  symbol: string;
  company_name: string;
  country: 'US' | 'CA';
  category: string;
  action_status: string;
  batting_zone: string;
  entry_price: number;
  currency: string;
  ndx_correlation_1y?: number | null;
  diversifier_tag: string;
  return_30d_pct?: number | null;
  alpha_vs_qqq_30d_pct?: number | null;
  alpha_vs_spy_30d_pct?: number | null;
  return_90d_pct?: number | null;
  alpha_vs_qqq_90d_pct?: number | null;
  alpha_vs_spy_90d_pct?: number | null;
  return_180d_pct?: number | null;
  alpha_vs_qqq_180d_pct?: number | null;
  alpha_vs_spy_180d_pct?: number | null;
}

export interface StockPickScorecardResponse {
  country: string;
  lookback_days: number;
  summary: {
    total_picks: number;
    true_diversifier_count: number;
    high_ndx_overlap_count: number;
    true_diversifier_avg_alpha_30d_vs_qqq_pct: number | null;
    high_overlap_avg_alpha_30d_vs_qqq_pct: number | null;
    horizons: {
      '30d': StockPickHorizonStats;
      '90d': StockPickHorizonStats;
      '180d': StockPickHorizonStats;
    };
  };
  snapshots: StockPickSnapshotItem[];
}

export interface StockPickHorizonStats {
  horizon_days: number;
  scored_count: number;
  avg_return_pct: number | null;
  avg_alpha_vs_qqq_pct: number | null;
  avg_alpha_vs_spy_pct: number | null;
  win_rate_vs_qqq_pct: number | null;
  win_rate_vs_spy_pct: number | null;
}

export interface StockPickSnapshotItem {
  id: number;
  pick_date: string;
  symbol: string;
  company_name: string;
  country: 'US' | 'CA';
  category: string;
  action_status: string;
  batting_zone: string;
  entry_price: number;
  currency: string;
  ndx_correlation_1y?: number | null;
  diversifier_tag: string;
  return_30d_pct?: number | null;
  alpha_vs_qqq_30d_pct?: number | null;
  alpha_vs_spy_30d_pct?: number | null;
  return_90d_pct?: number | null;
  alpha_vs_qqq_90d_pct?: number | null;
  alpha_vs_spy_90d_pct?: number | null;
  return_180d_pct?: number | null;
  alpha_vs_qqq_180d_pct?: number | null;
  alpha_vs_spy_180d_pct?: number | null;
}

export interface StockPickScorecardResponse {
  country: string;
  lookback_days: number;
  summary: {
    total_picks: number;
    true_diversifier_count: number;
    high_ndx_overlap_count: number;
    true_diversifier_avg_alpha_30d_vs_qqq_pct: number | null;
    high_overlap_avg_alpha_30d_vs_qqq_pct: number | null;
    horizons: {
      '30d': StockPickHorizonStats;
      '90d': StockPickHorizonStats;
      '180d': StockPickHorizonStats;
    };
  };
  snapshots: StockPickSnapshotItem[];
}
