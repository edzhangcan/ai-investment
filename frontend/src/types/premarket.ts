import { QuantStrategyProfile, TooBusyGoldSleeveInfo } from './quant';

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
  earnings_iv_warning?: boolean;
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
    profit_lock_mode?: string;
    vol_throttle_mode?: string;
    primary_etf?: string;
    gold_etf?: string;
    bond_etf?: string;
    cash_etf?: string;
    rebalance_locked?: boolean;
    regime_code?: string;
    regime_label_en?: string;
    regime_label_zh?: string;
    target_long_pct?: number;
    target_gold_pct?: number;
    target_bond_pct?: number;
    target_cash_pct?: number;
  } | null;
}

export interface PreMarketScorecardInsight {
  code: string;
  tone: 'positive' | 'warning' | 'neutral' | string;
  title_en: string;
  title_zh: string;
  detail_en: string;
  detail_zh: string;
}

export interface PreMarketScorecardSummary {
  total_snapshots: number;
  scored_count: number;
  pending_count: number;
  close_hit_rate_half_sigma_pct?: number | null;
  target_half_sigma_pct?: number;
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
  insights?: PreMarketScorecardInsight[];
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
  half_sigma_low?: number | null;
  half_sigma_high?: number | null;
  close_in_half_sigma?: boolean | null;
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
