import { StockData, TaxonomyResult, CompanyProfile, HistoricalPricePoint, DataProvenance } from './common';
import { MacroData } from './macro';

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

// PL-721: Three-Bucket Stock Lifecycle & Tiered Alert Types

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

export interface KellySizePayload {
  win_prob: number;
  upside_pct: number;
  stop_loss_pct: number;
  same_sector_count?: number;
  [key: string]: unknown;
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
  days_elapsed?: number;
  current_price_mtm?: number | null;
  mtm_return_pct?: number | null;
  mtm_alpha_vs_qqq_pct?: number | null;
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

