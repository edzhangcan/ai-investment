export type QuantStrategyProfile = 'PRISM_SHIELD_2X' | 'TOO_BUSY_3X_GROWTH' | 'CORE_1X_DEFENSIVE' | 'MULTI_ASSET_1X_CONSERVATIVE';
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
  buffer_50d_triggered?: boolean;
  high_vol_near_50d_triggered?: boolean;
  declining_50d_slope_triggered?: boolean;
  rvol_cap_triggered: boolean;
  vxn_stress_cap_triggered?: boolean;
  snapback_cap_triggered?: boolean;
  pre_snapback_long_pct?: number;
  post_snapback_long_pct?: number;
  rvol_10_pct?: number | null;
  rvol_cap_pct?: number | null;
  pre_hardening_long_pct: number;
  post_hardening_long_pct: number;
  note_en: string;
  note_zh: string;
}

export interface TooBusyRegimeConsensusInfo {
  state: 'ALIGNED_BULL' | 'SPLIT_CAUTION' | 'ALIGNED_DEFENSIVE' | 'TRANSITION_MIXED' | string;
  label_en: string;
  label_zh: string;
  active_equity_pct: number;
  multi_asset_equity_pct: number;
  multi_asset_cash_pct: number;
  is_above_200d: boolean;
  negative_medium_momentum: boolean;
  macro_headwind_active: boolean;
  source?: string;
  note_en: string;
  note_zh: string;
}

export interface TooBusyContinuousModelState {
  continuous_long_pct: number;
  raw_target_long_pct: number;
  hysteresis_pct: number;
  divergence_pct: number;
  is_divergent: boolean;
  last_trade_date?: string | null;
  note_en: string;
  note_zh: string;
}

export interface TooBusyKnifeEdgeZoneInfo {
  is_active: boolean;
  near_50d: boolean;
  near_250d: boolean;
  ext_50_pct: number;
  ext_250_pct: number;
  band_pct: number;
  hard_exit_line_50d?: number | null;
  taper_triggered: boolean;
  pre_taper_long_pct: number;
  post_taper_long_pct: number;
  note_en: string;
  note_zh: string;
}

export interface TooBusyColdStartPilotInfo {
  enabled: boolean;
  is_triggered: boolean;
  pre_pilot_long_pct: number;
  post_pilot_long_pct: number;
  reasons: string[];
  note_en: string;
  note_zh: string;
}

export interface TooBusyPortfolioBetaTelemetry {
  display_only: boolean;
  modifies_qqu_sizing: boolean;
  level: 'BALANCED' | 'ELEVATED_STACKING' | string;
  holdings_count: number;
  holdings_total_value: number;
  holdings_weighted_beta_ndx: number;
  tactical_sleeve_beta_ndx: number;
  combined_effective_beta_ndx: number;
  holdings: Array<{
    symbol: string;
    shares_held: number;
    price?: number | null;
    market_value: number;
    beta_60d_ndx?: number | null;
    corr_60d_ndx?: number | null;
  }>;
  note_en: string;
  note_zh: string;
}

export interface TooBusyMacroAdvisoryWarning {
  code: string;
  severity: 'HIGH' | 'MEDIUM' | string;
  badge_en: string;
  badge_zh: string;
  note_en: string;
  note_zh: string;
}

export interface TooBusyMacroAdvisoryInfo {
  display_only: boolean;
  has_warnings: boolean;
  tnx_level?: number | null;
  dxy_level?: number | null;
  vix_term_ratio?: number | null;
  macro_headwind_triggered: boolean;
  snapback_exhaustion_triggered: boolean;
  warnings: TooBusyMacroAdvisoryWarning[];
  summary_en: string;
  summary_zh: string;
}

export interface TooBusyVolScaleInfo {
  enabled: boolean;
  target_vol_pct?: number | null;
  effective_vol_pct?: number | null;
  scale_factor: number;
  is_triggered: boolean;
  pre_scale_long_pct: number;
  post_scale_long_pct: number;
  note_en: string;
  note_zh: string;
}

export interface TooBusyDecisionWaterfallStep {
  id: string;
  stage_number: number;
  title_en: string;
  title_zh: string;
  before_pct: number;
  after_pct: number;
  delta_pct: number;
  active: boolean;
  tone: 'POSITIVE' | 'WARNING' | 'BRAND' | 'NEUTRAL' | string;
  badge_en: string;
  badge_zh: string;
  detail_en: string;
  detail_zh: string;
}

export interface TooBusyCatalystEvent {
  title: string;
  event_code?: string;
  symbol?: string;
  category?: 'MACRO_USD' | 'MACRO_CAD' | 'CENTRAL_BANK_G7' | 'MARKET_STRUCTURE' | 'BELLWETHER_EARNINGS' | string;
  country?: string;
  impact?: string;
  date_et?: string;
  time_et?: string;
  window_scope?: string;
  forecast?: string;
  previous?: string;
}

export interface TooBusyOvernightReversalWatch {
  is_triggered: boolean;
  nq_change_pct: number;
  tqqq_ext_change_pct?: number | null;
  note_en: string;
  note_zh: string;
}

export interface TooBusyEventGuardrailInfo {
  enabled: boolean;
  status: 'CLEAR' | 'UNVERIFIED_CALENDAR' | 'INTRADAY_EVENT_PENDING' | 'EVENT_WATCH_ADVISORY' | 'BINARY_EVENT_CAP_ACTIVE' | 'EVENT_BRIDGE_DEFERRED' | string;
  is_triggered: boolean;
  calendar_source?: string;
  calendar_verified?: boolean;
  target_date_et?: string | null;
  events: TooBusyCatalystEvent[];
  intraday_pending_events?: TooBusyCatalystEvent[];
  advisory_events?: TooBusyCatalystEvent[];
  catalyst_categories?: string[];
  overnight_reversal_watch?: TooBusyOvernightReversalWatch | null;
  cap_pct?: number | null;
  pre_event_long_pct: number;
  post_event_long_pct: number;
  recommended_entry_window: 'STANDARD_1550_ET' | 'POST_EVENT_0945_ET' | 'POST_EVENT_NEXT_SESSION' | string;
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
  signal_status?: string;
  rebalance_locked?: boolean;
  vol_provenance?: string;
  strategy_mode: TooBusyStrategyMode;
  market: 'US' | 'CA' | string;
  regime_code: string;
  regime_label: string;
  regime_label_en: string;
  regime_label_zh: string;
  target_long_pct: number;
  target_primary_long_pct?: number;
  target_secondary_pct?: number;
  target_short_pct: number;
  target_gold_pct?: number;
  target_bond_pct?: number;
  target_cash_pct: number;
  gold_sleeve?: TooBusyGoldSleeveInfo | null;
  multi_asset?: {
    allocations: Array<{
      symbol: string;
      native_symbol: string;
      role: string;
      weight_pct: number;
      score_pct: number | null;
      rvol_20_pct: number | null;
      trend_ok: boolean;
      eligible: boolean;
    }>;
    eq_backwardation_brake?: boolean;
    vix_term_ratio?: number;
    rf_ann_pct?: number;
  } | null;
  would_allocate_short_pct?: number;
  risk_hardening?: TooBusyRiskHardeningInfo;
  event_guardrail?: TooBusyEventGuardrailInfo;
  vol_throttle?: TooBusyVolThrottleInfo;
  vol_scale?: TooBusyVolScaleInfo;
  decision_waterfall?: TooBusyDecisionWaterfallStep[];
  profit_lock?: TooBusyProfitLockInfo;
  daily_risk_warning?: TooBusyDailyRiskWarning;
  mental_reset?: TooBusyMentalResetGuard;
  macro_advisory?: TooBusyMacroAdvisoryInfo;
  regime_consensus?: TooBusyRegimeConsensusInfo;
  knife_edge_zone?: TooBusyKnifeEdgeZoneInfo;
  continuous_model_state?: TooBusyContinuousModelState | null;
  vehicles: {
    long_etf: string;
    secondary_etf?: string;
    short_etf: string;
    gold_etf?: string;
    bond_etf?: string;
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
    sma_200?: number;
    sma_250: number;
    sma_50_slope_5d_pct?: number;
    high_250d?: number;
    drawdown_250d_pct?: number;
    is_fast_death_cross?: boolean;
    trend_cross_state?: 'GOLDEN_INTACT' | 'GOLDEN_CONVERGING' | 'LATE_BULL_BREAKDOWN' | 'GOLDEN_SHAKEOUT' | 'EARLY_RECOVERY' | 'DEATH_CROSS' | string;
    trend_cross_label_en?: string;
    trend_cross_label_zh?: string;
    ext_50_pct: number;
    ext_200_pct?: number;
    ext_250_pct: number;
    roc_1_pct: number;
    roc_5_pct: number;
    roc_10_pct: number;
    roc_20_pct: number;
    roc_63_pct?: number;
    roc_126_pct?: number;
    d_roc_5_pct: number;
    z_bb_20: number;
    rsi_5: number;
    rsi_10: number;
    rvol_10_pct?: number;
    vxn_level?: number | null;
    vix_level?: number | null;
    tnx_level?: number | null;
    dxy_level?: number | null;
    vix_term_ratio?: number | null;
    prev_above_50?: boolean;
    is_above_250d: boolean;
    is_above_200d?: boolean;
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
    nq_basis_unverified?: boolean;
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
  peak_long_price?: number | null;
  days_since_last_entry?: number | null;
  min_hold_days?: number;
  market: 'US' | 'CA';
  account_type: 'ROTH_IRA' | 'TFSA' | 'RRSP' | 'TAXABLE';
  has_usd_subaccount: boolean;
  cash_balance: number;
  current_long_shares: number;
  current_short_shares: number;
  current_gold_shares?: number;
  current_cash_etf_shares: number;
  hysteresis_pct: number;
  cold_start_pilot_enabled?: boolean;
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
  exit_override_applied?: boolean;
  rebalance_locked?: boolean;
  days_since_last_entry?: number | null;
  entry_hold_blocked?: boolean;
  min_hold_days?: number;
  pdt_status: string;
  risk_hardening?: TooBusyRiskHardeningInfo;
  event_guardrail?: TooBusyEventGuardrailInfo;
  vol_throttle?: TooBusyVolThrottleInfo;
  vol_scale?: TooBusyVolScaleInfo;
  decision_waterfall?: TooBusyDecisionWaterfallStep[];
  profit_lock?: TooBusyProfitLockInfo;
  daily_risk_warning?: TooBusyDailyRiskWarning;
  mental_reset?: TooBusyMentalResetGuard;
  cold_start_pilot?: TooBusyColdStartPilotInfo;
  portfolio_beta_telemetry?: TooBusyPortfolioBetaTelemetry | null;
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
  daily_hit_rate_pct?: number;
  sub_50_month_pct?: number;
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
    avg_equity_pct?: number;
    avg_gold_pct?: number;
    avg_bond_pct?: number;
    avg_cash_pct?: number;
    cash_reserve_rule_en?: string;
    cash_reserve_rule_zh?: string;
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


